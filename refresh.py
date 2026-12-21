#!/usr/bin/env python3
"""Shared refresh only. No Niblet submissions, no per-device upstream calls.
Default dry-run mode uses provided recorded files and creates private fixtures.
Use --live only in an authorized feed repository. Secrets remain server-side.
"""
from pathlib import Path
from datetime import date,datetime,timedelta,timezone
import argparse,json,os,subprocess,sys,tempfile,urllib.request,urllib.parse,hashlib,shutil,time
R=Path(__file__).resolve().parent
def download(url,output,headers=None,max_bytes=90_000_000):
 request=urllib.request.Request(url,headers={'User-Agent':'Niblet Sports Research Cache/1.0 (noncommercial hobby; contact repository owner)',**(headers or {})})
 with urllib.request.urlopen(request,timeout=60) as response:
  if response.status!=200:raise ValueError(f'HTTP {response.status}')
  body=response.read(max_bytes+1)
  if not body or len(body)>max_bytes:raise ValueError('source response size rejected')
  output.write_bytes(body)
  return {'source':url.split('?')[0],'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),'last_modified':response.headers.get('Last-Modified'),'etag':response.headers.get('ETag')}
def collect(family,today,inputs):
 evidence=[]
 def get(url,name,headers=None,max_bytes=90_000_000):
  evidence.append(download(url,inputs/name,headers,max_bytes))
 if family=='nba':
  y=today.year if today.month>=10 else today.year-1
  season=f'{y}-{str(y+1)[-2:]}'
  get(f'https://huggingface.co/datasets/cbratkovics/nba-game-logs/resolve/main/game_logs/game_logs_{season}.parquet','nba-current.parquet',max_bytes=8_000_000)
 elif family=='soccer':
  y=today.year if today.month>=8 else today.year-1
  # A single cache job, one request per supported competition each day.
  # Per OpenLigaDB Terms, confirm larger-project access before public activation.
  for lid,file in [('pl','ol-pl.json'),('bl1','bl1.json'),('bl2','ol-bl2.json'),('ERE','ol-ERE.json'),('ffb1','ol-ffb1.json')]:
   get(f'https://api.openligadb.de/getmatchdata/{lid}/{y}',file,max_bytes=8_000_000)
   time.sleep(1)
 elif family=='cricket':
  # Exactly two year bundles per weekly refresh; rolling 365-day coverage.
  for y in sorted({today.year,(today-timedelta(days=365)).year}):
   get(f'https://cricsheet.org/downloads/{y}_json.zip',f'cricket-{y}.zip')
 elif family in ('college','football'):
  key=os.environ.get('CFBD_API_KEY')
  if not key:raise RuntimeError('CFBD_API_KEY absent; free account key required; no live college data generated')
  headers={'Authorization':'Bearer '+key,'Accept':'application/json'}
  if family=='football':
   y=today.year if today.month>=8 else today.year-1
   url='https://api.collegefootballdata.com/games?'+urllib.parse.urlencode({'year':y,'seasonType':'regular'})
   get(url,'college-football.json',headers,max_bytes=30_000_000)
  else:
   y=today.year+1 if today.month>=8 else today.year
   start=date(y-1,10,1); end=min(today,date(y,5,1)); rows=[]
   # CBBD documents a 3000 game ceiling. Split into 14-day windows and reject any cap.
   while start<=end:
    stop=min(start+timedelta(days=13),end)
    args={'season':y,'seasonType':'regular','startDateRange':start.isoformat()+'T00:00:00Z','endDateRange':stop.isoformat()+'T23:59:59Z'}
    url='https://api.collegebasketballdata.com/games?'+urllib.parse.urlencode(args)
    file=inputs/'part.json';evidence.append(download(url,file,headers,20_000_000));part=json.loads(file.read_bytes())
    if not isinstance(part,list) or len(part)>=3000:raise ValueError('CBBD window hit result cap or invalid response')
    rows.extend(part);start=stop+timedelta(days=1)
    time.sleep(.5)
   # Worst case 16 windows/day + one CFBD call < 527 in 31 days, shared free 1000 quota.
   # No API key included in filenames, URLs, logs or output.
   (inputs/'college-basketball.json').write_text(json.dumps(rows))
 else:raise ValueError(family)
 return evidence

def refresh(family,today,live,source,out):
 with tempfile.TemporaryDirectory(prefix='sports-refresh-') as td:
  root=Path(td);inputs=root/'inputs';inputs.mkdir();stage=root/'output';stage.mkdir()
  if live: evidence=collect(family,today,inputs)
  else:
   for p in source.iterdir():
    if p.is_file(): (inputs/p.name).symlink_to(p.resolve())
   evidence=[]
  env={**os.environ,'SPORTS_FAMILY':family,'SPORTS_AS_OF':today.isoformat(),'SPORTS_DATA_DIR':str(inputs),'SPORTS_OUTPUT_DIR':str(stage),'SPORTS_SPEC_PATH':str(root/'spec.json'),'PUBLISH_MODE':'live' if live else 'fixture','COLLEGE_MODE':'api' if live else 'fixture'}
  p=subprocess.run([sys.executable,str(R/'metrics.py')],env=env,check=True,timeout=300)
  want=5 if family in ('college','football') else 10
  files=sorted(stage.glob('*.json'))
  if len(files)!=want:raise ValueError('incomplete family: preserve previous feed')
  # No source records exposed: only per-app aggregate card display data.
  for f in files:
   d=json.loads(f.read_bytes())
   assert d['version']==1 and d['app']==f.stem and d['generated']==today.isoformat()
   assert d['fixture']==(not live) and d['scopes'] and f.stat().st_size<=1_200_000
   for sid,row in d['scopes'].items():
    assert len(row)==3 and isinstance(row[1],dict) and len(row[2])<=15
    if 'favorite' in row[1]:assert row[1]['base'] in d['scopes']
  out.mkdir(parents=True,exist_ok=True)
  # All metrics validated before fresh family files replace the cache. A failed family never overwrites.
  for f in files:
   tmp=out/(f.name+'.tmp');shutil.copyfile(f,tmp);tmp.replace(out/f.name)
  if live and family in ('college', 'football'):
   from college_metrics import merge_one
   merge_one(inputs, out, today, family)
  # Data provenance contains no key or raw source records.
  proof={'family':family,'checked_date':today.isoformat(),'fixture':not live,'files':len(files),'input_evidence':evidence}
  e=out.parent/'refresh-evidence';e.mkdir(exist_ok=True)
  (e/(family+'.json')).write_text(json.dumps(proof,indent=2)+'\n')
  print(f'{family}: {len(files)} validated output feeds; ' + ('live source read' if live else 'private fixture'))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--family',choices=['nba','soccer','college','football','cricket','all'],default='all');p.add_argument('--live',action='store_true');p.add_argument('--as-of',default=None);p.add_argument('--source',type=Path,default=R/'data');p.add_argument('--output',type=Path,default=None);a=p.parse_args()
 today=date.fromisoformat(a.as_of) if a.as_of else datetime.now(timezone.utc).date()
 if a.live and a.as_of:raise SystemExit('Do not override the current date for live refresh')
 out=a.output or R/('feed' if a.live else 'test-refresh')
 failures=[]
 for family in (['nba','soccer','college','football','cricket'] if a.family=='all' else [a.family]):
  try:refresh(family,today,a.live,a.source,out)
  except Exception as e:
   # Do not include authentication URLs or token material if a provider unexpectedly echoes it.
   msg=str(e).replace(os.environ.get('CFBD_API_KEY','__NO_KEY__'),'[REDACTED]')
   failures.append((family,msg[:300])); print('HOLD',family,msg[:300],file=sys.stderr)
 if failures:raise SystemExit(1)
