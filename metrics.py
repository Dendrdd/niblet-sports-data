from pathlib import Path
from collections import defaultdict,Counter
from PIL import Image,ImageDraw
import pandas as pd, numpy as np, json, re, math, hashlib, unicodedata, base64, io, os
from datetime import date as Date,datetime,timezone,timedelta
R=Path(__file__).resolve().parent; D=Path(os.environ.get('SPORTS_DATA_DIR',str(R/'data'))); AP=R/'apps'; AP.mkdir(exist_ok=True)
TODAY=Date.fromisoformat(os.environ.get('SPORTS_AS_OF',datetime.now(timezone.utc).date().isoformat()))
FAMILY=os.environ.get('SPORTS_FAMILY','all')
COLLEGE_MODE=os.environ.get('COLLEGE_MODE','fixture')
PUBLISH_MODE=os.environ.get('PUBLISH_MODE','fixture')
GEN=TODAY.isoformat()
NBA_URL='https://huggingface.co/datasets/cbratkovics/nba-game-logs'
OL_URL='https://www.openligadb.de/en/license'
SD='https://huggingface.co/datasets/sportsdatahq/'
SOURCES={
'nba':('cbratkovics NBA Game Logs (CC0 1.0); upstream historical and daily source: Eoin Moore, Historical NBA Data and Player Box Scores (Kaggle, CC0 as declared).',NBA_URL,'NBA GAME LOGS'),
'soccer':('Data from OpenLigaDB (www.openligadb.de), licensed under ODbL 1.0.',OL_URL,'OPENLIGADB'),
'college':('Data provided by CollegeBasketballData.com.','https://collegefootballdata.com/terms','CBBD'),
'football':('Data provided by CollegeFootballData.com.','https://collegefootballdata.com/terms','CFBD'),
'nhl':('Data: PuckAPI (puckapi.com).',SD+'hockey-nhl-ahl-junior-2025-26','PUCKAPI'),
'mlb':('Data: FastballAPI (fastballapi.com).',SD+'baseball-mlb-ncaa-2026','FASTBALLAPI'),
'tennis':('Data: AcesAPI (acesapi.com).',SD+'tennis-atp-wta-2025','ACESAPI'),
'cricket':('Data: Cricsheet (cricsheet.org), Open Data Commons Attribution License. Derived, calculated statistics.','https://cricsheet.org/article/licensing-and-venues-registry/','CRICSHEET'),
}
NBA_TEAMS=dict(zip("ATL BOS BKN CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK OKC ORL PHI PHX POR SAC SAN TOR UTA WAS".split(),["Atlanta Hawks","Boston Celtics","Brooklyn Nets","Charlotte Hornets","Chicago Bulls","Cleveland Cavaliers","Dallas Mavericks","Denver Nuggets","Detroit Pistons","Golden State Warriors","Houston Rockets","Indiana Pacers","LA Clippers","Los Angeles Lakers","Memphis Grizzlies","Miami Heat","Milwaukee Bucks","Minnesota Timberwolves","New Orleans Pelicans","New York Knicks","Oklahoma City Thunder","Orlando Magic","Philadelphia 76ers","Phoenix Suns","Portland Trail Blazers","Sacramento Kings","San Antonio Spurs","Toronto Raptors","Utah Jazz","Washington Wizards"]))
def clean(s):
 s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().upper()
 s=re.sub(r'[^A-Z0-9 .&+/%:#-]',' ',s);return ' '.join(s.split())
def fit(s,n=15):
 s=clean(s)
 if len(s)<=n:return s
 return s[:n-1].rstrip()+'.'
def player_short(s):
 s=clean(s);p=s.split()
 if len(s)<=15:return s
 if len(p)>1:return fit(p[0][0]+'. '+' '.join(p[1:]))
 return fit(s)
def fmt(v,p=1,unit=''):
 assert math.isfinite(v),v
 val=(int(abs(v)*10**p+0.5))/10**p
 if v<0: val=-val
 if val==0:val=0
 return f'{val:.{p}f}'+unit
def rows(raw):
 return [(str(name),float(v),str(label) if label else '',float(w)) for name,v,label,w in raw if math.isfinite(float(v)) and float(w)>0]
def icon(kind,idx):
 im=Image.new('RGBA',(24,12)); d=ImageDraw.Draw(im); c='#FCE072'; blue='#67C4FF';white='#F7FBFF'; green='#5BE5A0'
 if kind in ('nba','college'):
  x=4+idx*2;d.ellipse((x,1,x+9,10),fill='#E0923E',outline=white);d.line((x+4,1,x+4,10),fill='#513420');d.line((x,5,x+9,5),fill='#513420');d.arc((x-1,2,x+6,9),270,90,fill='#513420');d.line((17,2,23,2),fill=blue);d.line((19,2,19,9),fill=white);d.line((14,6,19,6),fill=c)
 elif kind=='soccer':
  x=3+idx*2;d.ellipse((x,0,x+10,10),fill=white);d.polygon([(x+4,2),(x+7,4),(x+6,7),(x+3,7),(x+2,4)],fill='#182533');d.line((x+4,2,x+3,0),fill='#182533');d.line((x+7,4,x+10,3),fill='#182533');d.line((14,2,22,2,22,10,14,10,14,2),fill=green);d.line((17,2,17,10),fill=green)
 elif kind=='football':
  d.ellipse((3+idx,2,18+idx,9),fill='#A56842',outline=white);d.line((7+idx,5,15+idx,5),fill=white);d.line((10+idx,3,10+idx,7),fill=white);d.line((13+idx,3,13+idx,7),fill=white)
 elif kind=='nhl':
  d.line((6,1,10,9,19,9),fill=white,width=2);d.ellipse((2+idx,8,7+idx,11),outline=blue,fill='#31455E');d.line((16,4,21,4),fill=c)
 elif kind=='mlb':
  d.ellipse((3+idx,1,12+idx,10),fill=white);d.arc((3+idx,1,10+idx,10),270,90,fill='#EE7777');d.line((18,1,12,10),fill='#BE925D',width=3)
 elif kind=='tennis':
  d.ellipse((13,0,22,8),outline=white);d.line((16,2,20,6),fill=blue);d.line((17,6,20,3),fill=blue);d.line((14,8,10,11),fill='#BE925D',width=2);d.ellipse((2+idx*2,4,7+idx*2,9),fill=green)
 else:
  d.line((16,1,14,9),fill='#E4B66E',width=3);d.line((19,2,19,10),fill=white);d.line((22,2,22,10),fill=white);d.line((19,2,22,2),fill=white);d.ellipse((3+idx*2,5,7+idx*2,9),fill='#FF7878')
 f=io.BytesIO();im.save(f,format='PNG');return base64.b64encode(f.getvalue()).decode()
spec={}
def scope_cards(data,code,stamp,p,unit,reverse=False,favorite=None,player=False):
 # Rows contain independent exact values and weights; average is denominator-weighted for rates.
 r=rows(data); assert r and len({(a,c) for a,b,c,w in r})==len(r),(code,r[:2])
 order=sorted(r,key=lambda q:((q[1] if reverse else -q[1]),q[0],q[2]))
 def make(label,q,color):
  name,value,tag,w=q
  disp=player_short(name) if player else fit(name)
  return [fit((fit(code,5)+' ' if not label.startswith('MY TEAM') else '')+label),disp,fmt(value,p,unit),fit((fit(tag,4)+' '+stamp.replace('DEC ','D') if tag else stamp)),color]
 def rank(q):
  return 1+sum(1 for z in order if z[1]<q[1]) if reverse else 1+sum(1 for z in order if z[1]>q[1])
 hi,lo=order[0],order[-1]; avg=sum(v*w for _,v,_,w in r)/sum(w for _,v,_,w in r)
 highlab='BEST TIE' if sum(x[1]==hi[1] for x in r)>1 else 'BEST'
 lowlab='LOWEST TIE' if sum(x[1]==lo[1] for x in r)>1 else ('WORST' if reverse else 'LOWEST')
 # "BEST" for low-is-better; bottom really is worst, not mathematical lowest.
 if reverse: lowlab='WORST TIE' if lowlab=='LOWEST TIE' else 'WORST'
 f=[]
 if favorite is not None:
  q=next(x for x in r if x[0]==favorite)
  f=[make('MY TEAM #'+str(rank(q)),q,'#FFD34F')]
 summary=f+[make(highlab,hi,'#50E89B'),['AVERAGE',fit(code),fmt(avg,p,unit),fit(stamp),'#6BC2FF'],make(lowlab,lo,'#FF8A86')]
 top=f+[make('#'+str(rank(q))+(' T' if sum(z[1]==q[1] for z in r)>1 else ''),q,'#FFD34F' if i==0 else '#50E89B') for i,q in enumerate(order[:min(5-len(f),len(order))])]
 bottom=f+[make('#'+str(rank(q))+(' T' if sum(z[1]==q[1] for z in r)>1 else ''),q,'#FF8A86') for q in order[::-1][:3]]
 return {'summary':summary,'top':top,'bottom':bottom}, {'entities':len(r),'best':hi[0],'best_value':hi[1],'average':avg,'worst':lo[0],'worst_value':lo[1]}

def create(slug,name,title,group,metric,explain,sets,p=1,unit='',reverse=False,player=False,source=None):
 source=source or group; credit,url,short=SOURCES[source]
 scopes={}; verification={}
 for sid,option,code,stamp,data,favorite in sets:
  cards,check=scope_cards(data,code,stamp,p,unit,reverse,favorite,player)
  scopes[sid]=[option,cards,stamp];verification[sid]=check
 assert scopes
 actual_credit, actual_short=credit, short
 if source in ('college','football') and COLLEGE_MODE=='fixture':
  actual_credit='Data: SportsDataverse (sportsdataverse.org), CC BY 4.0; ESPN upstream terms apply. Private QA only.'
  actual_short='SDV QA ONLY'
 # Only application display summaries, not source dataset or bulk raw records.
 compact={}
 for sid,option,code,stamp,data,favorite in sets:
  if favorite is None:compact[sid]=scopes[sid]
  else:
   base='all' if group in ('nba','college','football') else sid.rsplit('-',1)[0]
   compact[sid]=[option,{'favorite':scopes[sid][1]['summary'][0],'base':base},stamp]
 payload={'version':1,'app':slug,'generated':GEN,'fixture':PUBLISH_MODE=='fixture','source_credit':actual_credit,'source_label':actual_short,'scopes':compact}
 # App fetches the published feed at runtime. The QA copy is never a silent fallback.
 feed_dir=Path(os.environ.get('SPORTS_OUTPUT_DIR',str(R/('test-feeds' if PUBLISH_MODE=='fixture' else 'feed'))));feed_dir.mkdir(parents=True,exist_ok=True)
 tmp=feed_dir/(slug+'.json.tmp');tmp.write_text(json.dumps(payload,separators=(',',':'),ensure_ascii=True)+'\n');tmp.replace(feed_dir/(slug+'.json'))
 desc=f'{explain} Default sequence: best, denominator-weighted average and {"worst (highest)" if reverse else "lowest"}; top-five and bottom-three options, ties share rank. Data updates automatically from a centrally refreshed derived-statistics feed after deployment. Last recorded source period visible on all data cards, with a stale-cache notice if publisher has not refreshed. {credit} Source: {url}. No league logos or official affiliation; no betting, odds or predictions. No paid data service. PRIVATE DRAFT: no submission or public cache deployment authorized.'
 spec[slug]={'name':name,'group':group,'source':source,'metric':metric,'description':desc,'scopes':scopes,'verification':verification,'default':sets[0][0],'source_url':url,'source_credit':credit,'source_label':short,'title':title,'icons':[icon(group,0),icon(group,1)],'favorite_text':group=='soccer'}
def base_set(sid,label,code,stamp,v,f=None):return (sid,label,code,stamp,v,f)
def team_sets(values,stamp,code='NBA',teams=NBA_TEAMS):
 v=[(k,val,'',w) for k,val,w in values];return [base_set('all','League overview',code,stamp,v)]+[base_set('t-'+k,teams[k],code,stamp,v,k) for k in sorted(teams) if any(x[0]==k for x in v)]
if FAMILY in ("all","nba"):
 # NBA: current regular season, game-level scores reconciled using player points (all 30 clubs).
 nba=pd.read_parquet(D/'nba-current.parquet');assert nba.season.nunique()==1 and re.fullmatch(r'20[0-9]{2}-[0-9]{2}',str(nba.season.iloc[0]))
 assert len(nba)==len(nba.drop_duplicates(['game_id','player_id'])) and set(nba.team)==set(NBA_TEAMS)
 assert (nba.groupby('game_id').team.nunique()==2).all()
 assert (nba.groupby('game_id').home.nunique()==2).all()
 assert (nba[['pts','reb','ast','fg3m','stl','blk','minutes']]>=0).all().all()
 agg=nba.groupby(['game_id','team'],as_index=False)[['pts','fg3m']].sum()
 lookup={(x.game_id,x.team):x.pts for x in agg.itertuples()}
 agg['opp_pts']=[sum(v for (gid,t),v in lookup.items() if gid==g and t!=k) for g,k in zip(agg.game_id,agg.team)]
 assert (agg.pts!=agg.opp_pts).all() and (agg.pts>50).all()
 agg['won']=(agg.pts>agg.opp_pts).astype(int);assert agg.won.sum()*2==len(agg)
 agg['margin']=agg.pts-agg.opp_pts
 stamp=str(nba.season.iloc[0])[2:].replace('-', '/')+' '+nba.game_date.max().strftime('%b %d').upper()
 nbateam=[
 ('nba-winning-percent','NBA Winning Percent',['NBA WIN','PERCENT'],'Win percentage','Completed regular-season games won divided by team games played.','won',100,'%',False),
 ('nba-scoring-power','NBA Scoring Power',['NBA SCORING','POWER'],'Points per game','Team points per completed regular-season game, from summed player points.','pts',1,'',False),
 ('nba-defensive-wall','NBA Defensive Wall',['NBA DEFENSE','POINTS ALLOW'],'Opponent points per game','Opponent points per game; lower is better. Regular-season results.','opp_pts',1,'',True),
 ('nba-point-differential','NBA Point Differential',['NBA POINT','DIFFERENCE'],'Point margin per game','Average score minus opponent score in completed regular-season games.','margin',1,'',False),
 ('nba-three-point-rain','NBA Three Point Rain',['NBA THREE','POINT RAIN'],'Made threes per game','Team three-pointers made per completed regular-season game.','fg3m',1,'',False)]
 for slug,name,t,met,desc,col,mul,unit,reverse in nbateam:
  vals=[(k,g[col].mean()*mul,len(g)) for k,g in agg.groupby('team')]
  create(slug,name,t,'nba',met,desc,team_sets(vals,stamp),unit=unit,reverse=reverse)
 for slug,name,t,met,col in [
 ('nba-points-leaders','NBA Points Leaders',['NBA POINTS','LEADERS'],'Player points per game','pts'),
 ('nba-rebound-leaders','NBA Rebound Leaders',['NBA REBOUND','LEADERS'],'Player rebounds per game','reb'),
 ('nba-assist-leaders','NBA Assist Leaders',['NBA ASSISTS','LEADERS'],'Player assists per game','ast'),
 ('nba-steal-leaders','NBA Steal Leaders',['NBA STEALS','LEADERS'],'Player steals per game','stl'),
 ('nba-block-leaders','NBA Block Leaders',['NBA BLOCKS','LEADERS'],'Player blocks per game','blk')]:
  sets=[]
  for tm in ['all']+sorted(NBA_TEAMS):
   df=nba if tm=='all' else nba[nba.team==tm]
   df=df[df.minutes>0];limit=10 if tm=='all' else 5
   vals=[]
   for pid,g in df.groupby('player_id'):
    if len(g)<limit:continue
    latest=g.sort_values('game_date').iloc[-1]; vals.append((latest.player_name,g[col].mean(),latest.team,len(g)))
   if vals:sets.append(base_set(tm,'League leaders (10 games minimum)' if tm=='all' else NBA_TEAMS[tm]+' (5 team games minimum)', 'NBA' if tm=='all' else tm,stamp,vals))
  create(slug,name,t,'nba',met,'Player averages for the current season, using played games (minutes > 0). League requires 10 appearances; team filter is actual games with that club and requires 5. Player club label is latest in selected slice.',sets,player=True)
if FAMILY in ("all","soccer"):
 # OpenLigaDB current data, recorded match results only, all five supported competitions.
 LEAGUES=[('pl','English Premier League','EPL','ol-pl.json'),('bl1','German Bundesliga','BUND','bl1.json'),('bl2','German 2. Bundesliga','BUND2','ol-bl2.json'),('ere','Dutch Eredivisie','EREDIV','ol-ERE.json'),('ffb1','Women German Bundesliga','W BUND','ol-ffb1.json')]
 soccer={}
 for lid,fullname,code,f in LEAGUES:
  path=D/f
  matches=json.load(open(path)); seen=set(); clubs={}; records=defaultdict(list); dates=[]
  for g in matches:
   assert g['matchID'] not in seen;seen.add(g['matchID'])
   t1,t2=g['team1'],g['team2']; a,b=t1['teamId'],t2['teamId'];assert a!=b
   for t in [t1,t2]:clubs[t['teamId']]=t['teamName']
   if not g['matchIsFinished']:continue
   ft=[x for x in g['matchResults'] if x['resultTypeID']==2];assert len(ft)==1,(lid,g['matchID'],ft)
   x,y=ft[0]['pointsTeam1'],ft[0]['pointsTeam2'];assert 0<=x<=30 and 0<=y<=30
   date=g['matchDateTime'][:10];assert date<=TODAY.isoformat()
   dates.append(date)
   records[a].append((date,x,y,True));records[b].append((date,y,x,False))
  assert set(records)==set(clubs) and len(dates)*2==sum(map(len,records.values()))
  assert len(set(clubs.values()))==len(clubs)
  season=int(matches[0]['leagueSeason']); soccer[lid]=(fullname,code,clubs,records,str(season)[2:]+'/'+str(season+1)[2:]+' '+datetime.strptime(max(dates),'%Y-%m-%d').strftime('%b %d').upper())
 def socmetric(gs,k):
  gs=sorted(gs,key=lambda x:x[0])
  if k=='form':gs=gs[-5:]
  if k=='home':gs=[x for x in gs if x[3]]
  if k=='away':gs=[x for x in gs if not x[3]]
  if not gs:return None
  v={'gf':lambda x:x[1],'ga':lambda x:x[2],'gd':lambda x:x[1]-x[2],'points':lambda x:3 if x[1]>x[2] else 1 if x[1]==x[2] else 0,'clean':lambda x:100*(x[2]==0),'form':lambda x:100*(x[1]>x[2]),'home':lambda x:100*(x[1]>x[2]),'away':lambda x:100*(x[1]>x[2]),'draw':lambda x:100*(x[1]==x[2]),'btts':lambda x:100*(x[1]>0 and x[2]>0)}[k]
  return sum(map(v,gs))/len(gs),len(gs)
 soc_specs=[
 ('soccer-goal-power','Soccer Goal Power',['SOCCER GOAL','POWER'],'Goals scored per match','Standard league goals scored per finished match.','gf','',False),
 ('soccer-defensive-wall','Soccer Defensive Wall',['SOCCER','DEFENSE'],'Goals conceded per match','Standard league goals conceded per finished match; lower is better.','ga','',True),
 ('soccer-goal-difference','Soccer Goal Difference',['SOCCER GOAL','DIFFERENCE'],'Goal margin per match','Goals scored minus goals conceded per finished match.','gd','',False),
 ('soccer-points-pace','Soccer Points Pace',['SOCCER PTS','PACE'],'Points per match','Calculated 3 for win, 1 for draw, 0 for loss; not official standings and excludes penalties.','points','',False),
 ('soccer-clean-sheets','Soccer Clean Sheets',['SOCCER CLEAN','SHEETS'],'Clean sheet percentage','Share of finished matches with no opponent goals.','clean','%',False),
 ('soccer-form-five','Soccer Form Five',['SOCCER FORM','LAST FIVE'],'Last five win percentage','Most recent five finished matches per club; wins divided by matches.','form','%',False),
 ('soccer-home-fortress','Soccer Home Fortress',['SOCCER HOME','FORTRESS'],'Home win percentage','Wins in home matches divided by completed home matches.','home','%',False),
 ('soccer-away-warriors','Soccer Away Warriors',['SOCCER AWAY','WARRIORS'],'Away win percentage','Wins in away matches divided by completed away matches.','away','%',False),
 ('soccer-draw-watch','Soccer Draw Watch',['SOCCER DRAW','WATCH'],'Draw percentage','Share of completed matches ending in a draw; best means highest percentage, not sporting merit.','draw','%',False),
 ('soccer-both-teams-score','Soccer Both Teams Score',['SOCCER BOTH','TEAMS SCORE'],'Both clubs scored percentage','Share of finished matches with each club scoring at least once; descriptive only.','btts','%',False)]
 for slug,name,t,met,desc,k,unit,rev in soc_specs:
  sets=[]
  for lid,(full,code,clubs,rec,st) in soccer.items():
   # compact full names preserve country/competition in dropdown; arbitrary abbreviations shown with truncation marker.
   data=[(clubs[i],v[0],'',v[1]) for i,gs in rec.items() if (v:=socmetric(gs,k)) is not None]
   sets.append(base_set(lid,full+' overview',code,st,data))
   for i in sorted(clubs,key=lambda i:clubs[i]):
    if clubs[i] in [x[0] for x in data]:sets.append(base_set(lid+'-'+str(i),full+' - '+clubs[i],code,st,data,clubs[i]))
  create(slug,name,t,'soccer',met,desc+' Five selectable European competitions, including the women’s Bundesliga. Last recorded finished match date, not an official live feed.',sets,unit=unit,reverse=rev)
# College: current-season derived results; deployment uses the expressly permitted CFBD/CBBD
# free-tier endpoints. The collected SDV parquet is only a private actual-data preview.
if FAMILY in ('all','college','football'):
 for grp in ['college','football']:
  if FAMILY not in ('all',grp):continue
  basket=grp=='college'; eligible=set()
  if COLLEGE_MODE=='fixture':
   df=pd.read_parquet(D/('college-basketball.parquet' if basket else 'college-football.parquet'))
   recs=[]
   if basket:
    for x in df.itertuples():
     if pd.notna(x.home_conference_id) and x.home_conference_id>0:eligible.add(str(x.home_display_name))
     if pd.notna(x.away_conference_id) and x.away_conference_id>0:eligible.add(str(x.away_display_name))
   else:
    cl=pd.read_csv(D/'college-football-classifications.csv')
    ids=set(cl.loc[cl.home_division=='fbs','home_id'])|set(cl.loc[cl.away_division=='fbs','away_id'])
    for x in df.itertuples():
     if x.home_id in ids:eligible.add(str(x.home_team))
     if x.away_id in ids:eligible.add(str(x.away_team))
   for x in df.itertuples():
    if int(x.season_type)!=2:continue
    if basket and not x.status_type_completed:continue
    if not basket and x.status!='STATUS_FINAL':continue
    if pd.isna(x.home_score) or pd.isna(x.away_score):continue
    dt=str(x.game_date)[:10]
    recs.append((str(x.game_id),dt,str(x.home_display_name if basket else x.home_team),str(x.away_display_name if basket else x.away_team),int(x.home_score),int(x.away_score)))
   season=int(df.season.max())
  else:
   # Provider SDK documents camelCase names on the wire. Require explicit finished state.
   data=json.load(open(D/('college-basketball.json' if basket else 'college-football.json')))
   recs=[]
   for x in data:
    if basket:
     for side in ('home','away'):
      conf=x.get(side+'ConferenceId')
      if isinstance(conf,int) and conf>0:eligible.add(str(x[side+'Team']))
    else:
     for side in ('home','away'):
      if x.get(side+'Classification')=='fbs':eligible.add(str(x[side+'Team']))
    if basket:
     if str(x.get('status','')).lower() not in ('final','completed'):continue
    elif x.get('completed')!=True:continue
    if str(x.get('seasonType','')).lower() not in ('regular','regularseason','regular season'):continue
    if x.get('homePoints') is None or x.get('awayPoints') is None:continue
    recs.append((str(x['id']),str(x['startDate'])[:10],str(x['homeTeam']),str(x['awayTeam']),int(x['homePoints']),int(x['awayPoints'])))
   season=max(int(x['season']) for x in data)
  team=defaultdict(list); seen={}
  for gid,dt,h,a,hp,ap in recs:
   if dt>TODAY.isoformat() or h==a or not h or not a or 'TBD' in (h,a):continue
   if not (0<=hp<=250 and 0<=ap<=250) or hp==ap:continue
   row=(dt,h,a,hp,ap)
   if gid in seen:
    assert seen[gid]==row
    continue
   seen[gid]=row;team[h].append((dt,hp,ap));team[a].append((dt,ap,hp))
  assert len(seen)>200 and len(team)>100,(grp,len(seen),len(team))
  latest=max(g[0] for g in seen.values())
  ss=((str(season-1)[2:]+'/'+str(season)[2:]) if basket else str(season))+' '+datetime.strptime(latest,'%Y-%m-%d').strftime('%b %d').upper()
  league_code='D1 M' if basket else 'FBS'; prefix='college-hoops' if basket else 'college-football'; label='College Hoops' if basket else 'College Football'
  for suffix,title,t,metric,unit,rev,kind in [
   ('winning','Winning',['COLLEGE WIN','PERCENT'],'Regular season win percentage','%',False,'wins'),
   ('scoring','Scoring',['COLLEGE PTS','PER GAME'],'Points per game','',False,'scored'),
   ('defense','Defense',['COLLEGE','DEFENSE'],'Opponent points per game','',True,'allowed'),
   ('margin','Margin',['COLLEGE PTS','MARGIN'],'Point differential per game','',False,'margin'),
   ('form-five','Form Five',['COLLEGE FORM','LAST FIVE'],'Last five game win percentage','%',False,'form')]:
   vals=[]
   for name,gs in team.items():
    if len(gs)<5 or name not in eligible:continue
    gs=sorted(gs)
    if kind=='form':gs=gs[-5:]
    scores=[(100*(p>q) if kind in ('wins','form') else p if kind=='scored' else q if kind=='allowed' else p-q) for _,p,q in gs]
    vals.append((name,sum(scores)/len(scores),'',len(scores)))
   assert len(vals)>=100,(grp,len(vals))
   sets=[base_set('all','Men D1 covered teams' if basket else 'FBS covered teams',league_code,ss,vals)]
   # Text favorite is looked up from updated feed, not hard-coded school IDs.
   for i,name in enumerate(sorted(x[0] for x in vals)):
    sets.append(base_set('all-'+str(i),name,league_code,ss,vals,name))
   create(prefix+'-'+suffix,label+' '+title,t,grp,metric,('Mens Division I college basketball' if basket else 'FBS college football')+' regular-season completed-game results, at least five recorded games per eligible team. Lower-division opponents may be included in game results, but not ranked. Coverage as supplied, not official conference standings.',sets,unit=unit,reverse=rev)
   spec[prefix+'-'+suffix]['favorite_text']=True
# Current rolling 365-day cricket, divided by gender and format. No super-over data in
# batting/bowling totals; no outcome without a declared winner in win percentage.
if FAMILY in ('all','cricket'):
 import zipfile
 cutoff=TODAY-timedelta(days=365)
 cr=defaultdict(lambda:{'players':defaultdict(lambda:dict(runs=0,fours=0,sixes=0,balls=0,dismissals=0,wickets=0,bowl_balls=0,bowl_runs=0,innings=0,bowl_innings=0)),'teams':defaultdict(lambda:dict(wins=0,games=0)),'dates':[]})
 seen=set()
 def identify(info,kind):
  if info['team_type']!='international':return None
  if info['match_type'] not in ('T20','ODI'):return None
  return ('m' if info['gender']=='male' else 'w')+'-'+info['match_type'].lower()
 for path in sorted(D.glob('cricket-*.zip')):
  with zipfile.ZipFile(path) as z:
   for n in z.namelist():
    if not n.endswith('.json') or n in seen:continue
    data=json.loads(z.read(n));info=data['info']; dd=max(Date.fromisoformat(x) for x in info['dates']);k=identify(info,'')
    if k is None or dd<cutoff or dd>TODAY:continue
    seen.add(n); c=cr[k]; c['dates'].append(dd)
    reg=info.get('registry',{}).get('people',{})
    assert len(info['teams'])==2
    # player ID is Cricsheet registry UUID where present. Name retained for the cards only.
    def find(name):
     pid=reg.get(name,name);v=c['players'][pid];v['name']=name;return v
    winner=info.get('outcome',{}).get('winner')
    if winner in info['teams']:
     for t in info['teams']:
      c['teams'][t]['games']+=1;c['teams'][t]['wins']+=int(t==winner)
    for inn in data.get('innings',[]):
     if inn.get('super_over'):continue
     faced=set(); bowled=set()
     for ov in inn.get('overs',[]):
      for de in ov.get('deliveries',[]):
       b=de['batter'];w=de['bowler'];bat=find(b);bowl=find(w);faced.add(reg.get(b,b));bowled.add(reg.get(w,w))
       runs=de['runs'];extras=de.get('extras',{});score=int(runs['batter']); legal='wides' not in extras and 'noballs' not in extras
       bat['runs']+=score; bat['fours']+=int(score==4 and not runs.get('non_boundary',False));bat['sixes']+=int(score==6 and not runs.get('non_boundary',False))
       bat['balls']+=int(legal);bowl['bowl_balls']+=int(legal)
       bowl['bowl_runs']+=int(runs['total'])-int(extras.get('byes',0))-int(extras.get('legbyes',0))-int(extras.get('penalty',0))
       for wi in de.get('wickets',[]):
        typ=wi['kind']
        if typ not in ('retired hurt','retired not out'):find(wi['player_out'])['dismissals']+=1
        if typ in ('bowled','caught','caught and bowled','lbw','stumped','hit wicket'):bowl['wickets']+=1
     for pid in faced:c['players'][pid]['innings']+=1
     for pid in bowled:c['players'][pid]['bowl_innings']+=1
 assert set(cr)=={'m-t20','w-t20','m-odi','w-odi'}
 scopes_order=['m-t20','w-t20','m-odi','w-odi']
 labels={'m-t20':"Men T20I",'w-t20':"Women T20I",'m-odi':"Men ODI",'w-odi':"Women ODI"}
 for slug,name,t,met,desc,field,unit,p,rev in [
  ('cricket-run-leaders','Cricket Run Leaders',['CRICKET RUN','LEADERS'],'Batting runs','Runs credited to batter in recorded non-super-over innings. Minimum five batting innings.','runs','',0,False),
  ('cricket-wicket-leaders','Cricket Wicket Leaders',['CRICKET','WICKET LEAD'],'Bowler wickets','Count bowler-credited dismissals only, excluding run-outs and other non-bowler dismissals. Minimum five bowling innings.','wickets','',0,False),
  ('cricket-four-leaders','Cricket Four Leaders',['CRICKET FOUR','LEADERS'],'Boundary fours','Batting boundaries of four runs only, not non-boundary fours; minimum five batting innings.','fours','',0,False),
  ('cricket-six-leaders','Cricket Six Leaders',['CRICKET SIX','LEADERS'],'Boundary sixes','Batting boundaries of six runs only, not non-boundary sixes; minimum five batting innings.','sixes','',0,False),
  ('cricket-batting-rate','Cricket Batting Rate',['CRICKET BAT','RUN RATE'],'Runs per 100 legal deliveries','Runs per 100 recorded legal deliveries faced; excludes wides and no-balls from denominator. Minimum 100 legal deliveries. App metric, not official strike rate.','strike','',1,False),
  ('cricket-batting-average','Cricket Batting Average',['CRICKET BAT','AVERAGE'],'Runs per dismissal','Runs divided by counted dismissals; minimum five counted dismissals.','batavg','',1,False),
  ('cricket-bowling-economy','Cricket Bowling Economy',['CRICKET BOWL','ECONOMY'],'Runs per six legal balls','Runs conceded by the bowler per six legal deliveries excluding byes, leg byes and penalty runs. Minimum 120 legal balls; lower is better.','economy','',1,True),
  ('cricket-bowling-strike','Cricket Bowling Strike',['CRICKET BOWL','BALLS/WKT'],'Legal balls per wicket','Legal bowling deliveries per bowler-credited wicket, minimum ten wickets; lower is better.','bowlstrike','',1,True),
  ('cricket-bowling-average','Cricket Bowling Average',['CRICKET BOWL','AVERAGE'],'Runs conceded per wicket','Runs conceded by the bowler divided by wickets credited to bowler; minimum ten wickets; lower is better.','bowlavg','',1,True),
  ('cricket-team-win-pct','Cricket Team Win Percent',['CRICKET WIN','PERCENT'],'Win percentage in decisive games','Wins divided by recorded matches with a declared winner. Ties, no results and abandoned matches excluded; minimum five decisive matches.','win','%',1,False)]:
  sets=[]
  for key in scopes_order:
   c=cr[key];data=[]
   if field=='win':
    data=[(n,x['wins']/x['games']*100,'',x['games']) for n,x in c['teams'].items() if x['games']>=5]
   else:
    for pid,x in c['players'].items():
     if field in ('runs','fours','sixes'):
      if x['innings']<5:continue
      v,w=x[field],1
     elif field=='wickets':
      if x['bowl_innings']<5:continue
      v,w=x[field],1
     elif field=='strike':
      if x['balls']<100:continue
      v,w=x['runs']/x['balls']*100,x['balls']
     elif field=='batavg':
      if x['dismissals']<5:continue
      v,w=x['runs']/x['dismissals'],x['dismissals']
     elif field=='economy':
      if x['bowl_balls']<120:continue
      v,w=x['bowl_runs']/x['bowl_balls']*6,x['bowl_balls']
     elif field=='bowlstrike':
      if x['wickets']<10:continue
      v,w=x['bowl_balls']/x['wickets'],x['wickets']
     else:
      if x['wickets']<10:continue
      v,w=x['bowl_runs']/x['wickets'],x['wickets']
     data.append((x['name'],v,'',w))
    # Two people with same display name: omit ambiguous identical names instead of merging them.
    counts=Counter(x[0] for x in data);data=[x for x in data if counts[x[0]]==1]
   if data:
    stamp='365D '+max(c['dates']).strftime('%b %d %y').upper()
    sets.append(base_set(key,labels[key],labels[key].upper(),stamp,data))
  create(slug,name,t,'cricket',met,desc+' Rolling 365 days of published Cricsheet international records, refreshed weekly; coverage as supplied, not official ICC rank. Some records involving Afghanistan are withheld by source.',sets,p=p,unit=unit,reverse=rev,player=field!='win')
# Per-family spec output avoids replacing unrelated apps in independent refresh runs.
sf=Path(os.environ.get('SPORTS_SPEC_PATH',str(R/('spec.json' if FAMILY=='all' else 'spec-'+FAMILY+'.json'))))
sf.write_text(json.dumps(spec,indent=2)+'\n')
if FAMILY=='all':assert len(spec)==40,len(spec)
else:assert len(spec)==(10 if FAMILY in ('nba','soccer','cricket') else 5),(FAMILY,len(spec))
print('Built dynamic feed data:',len(spec),'apps,',sum(len(x['scopes']) for x in spec.values()),'scope options')
