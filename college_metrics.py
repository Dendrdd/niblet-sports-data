"""Derived college summaries; raw game records never leave temporary refresh inputs."""
from collections import defaultdict,Counter
from pathlib import Path
import json,statistics as st,datetime as dt
from college30_catalog import *
SPORTS_SLUGS=[a["slug"] for a in CAT if a["family"]=="college"]
def compute(raw,sport,today):
 basket=sport=="hoops"; eligible=set()
 for x in raw:
  for s in ("home","away"):
   if basket and isinstance(x.get(s+"ConferenceId"),int) and x[s+"ConferenceId"]>0 or not basket and x.get(s+"Classification")=="fbs":
    eligible.add(x.get(s+"Team"))
 games={};by=defaultdict(list); conf_games=defaultdict(list)
 for x in raw:
  if (str(x.get("status","")).lower() not in ("final","completed") if basket else x.get("completed") is not True):continue
  if str(x.get("seasonType","")).lower() not in ("regular","regularseason","regular season"):continue
  h,a=x.get("homeTeam"),x.get("awayTeam"); hp,ap=x.get("homePoints"),x.get("awayPoints"); day=str(x.get("startDate",""))[:10]
  if not h or not a or h==a or not day or day>today.isoformat() or not isinstance(hp,int) or not isinstance(ap,int) or hp==ap or min(hp,ap)<0 or max(hp,ap)>250:continue
  gid=str(x["id"]);hc,ac=x.get("homeConference"),x.get("awayConference");neutral=x.get("neutralSite")
  game=(day,h,a,hp,ap,neutral,hc,ac)
  if gid in games:
   if games[gid]!=game:raise ValueError("Conflicting duplicate game IDs")
   continue
  games[gid]=game
  by[h].append((day, hp>ap, hp-ap, "neutral" if neutral is True else "home" if neutral is False else "unknown", a,gid))
  by[a].append((day, ap>hp, ap-hp, "neutral" if neutral is True else "away" if neutral is False else "unknown", h,gid))
  if h in eligible and a in eligible and hc and ac and hc!=ac and x.get("conferenceGame") is False and hc.lower() not in ("independent","independents") and ac.lower() not in ("independent","independents"):
   conf_games[hc].append(hp>ap);conf_games[ac].append(ap>hp)
 if len(games)<200:raise ValueError("too few completed games")
 stamp=max(g[0] for g in games.values()); rows=defaultdict(list); eligible={x for x in eligible if x and len(by[x])>=5}
 winrates={n:sum(g[1] for g in gs)/len(gs)*100 for n,gs in by.items() if n in eligible}
 for n in sorted(eligible):
  gs=by[n]
  home=[g for g in gs if g[3]=="home"];away=[g for g in gs if g[3]=="away"]
  close=[g for g in gs if abs(g[2])<=(5 if basket else 7)]
  if len(away)>=3:rows["road-warriors"].append((n,sum(g[1] for g in away)/len(away)*100))
  if min(len(home),len(away))>=3:rows["home-advantage"].append((n,100*(sum(g[1] for g in home)/len(home)-sum(g[1] for g in away)/len(away))))
  if len(close)>=3:rows["nail-biters"].append((n,100*sum(g[1] for g in close)/len(close)))
  streak=0
  for g in sorted(gs,key=lambda x:(x[0],x[5]),reverse=True):
   if not g[1]:break
   streak+=1
  rows["winning-streaks"].append((n,streak))
  opp=[winrates[g[4]] for g in gs if g[4] in winrates]
  if len(opp)>=3:rows["toughest-schedules"].append((n,st.mean(opp)))
 rows["conference-showdown"]=[(k,100*sum(v)/len(v)) for k,v in sorted(conf_games.items()) if len(v)>=3]
 result={}
 for slug,rr in rows.items():
  if len(rr)<4:raise ValueError("insufficient ranked teams")
  fmt=(lambda x:str(int(x))) if slug=="winning-streaks" else (lambda x:f"{x:+.1f}PP") if slug=="home-advantage" else (lambda x:f"{x:.1f}%")
  sets={sport:ranked_scope("FBS" if sport=="football" else "MEN D1",rr,fmt,stamp,"CONFERENCES" if slug=="conference-showdown" else "TEAMS")}
  for i,(n,v) in enumerate(rr):
   sets[sport+"-"+str(i)]=[n,{"base":sport,"favorite":card("MY CONFERENCE" if slug=="conference-showdown" else "MY TEAM",n,fmt(v),stamp,GOLD)},stamp]
  result[slug]=sets
 assert set(result)==set(SPORTS_SLUGS)
 return result
def refresh_both(inputs,out,today):
 a=compute(json.loads((inputs/"college-football.json").read_bytes()),"football",today)
 b=compute(json.loads((inputs/"college-basketball.json").read_bytes()),"hoops",today)
 for slug in SPORTS_SLUGS:write_feed(out,feed(slug,{**a[slug],**b[slug]},"CFBD / CBBD",today))
def merge_one(inputs,out,today,family):
 # Called by existing authorized job while its raw data tempdir still exists.
 sport="football" if family=="football" else "hoops"
 fn="college-football.json" if sport=="football" else "college-basketball.json"
 sets=compute(json.loads((inputs/fn).read_bytes()),sport,today)
 for slug,scopes in sets.items():
  path=out/(slug+".json"); old={}
  if path.exists():old=json.loads(path.read_bytes()).get("scopes",{})
  old={k:v for k,v in old.items() if k!=sport and not k.startswith(sport+"-")}
  merged={**old,**scopes}
  # First publication is only made once both sources have produced valid data.
  if "football" not in merged or "hoops" not in merged:continue
  write_feed(out,feed(slug,merged,"CFBD / CBBD",today))
if __name__=="__main__":
 import sys
 refresh_both(Path(sys.argv[1]),Path(sys.argv[2]),dt.datetime.now(dt.timezone.utc).date())
