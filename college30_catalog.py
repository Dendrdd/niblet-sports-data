"""College derived-cache metadata and schema. No credentials."""
from collections import OrderedDict
import re,unicodedata,datetime as dt,statistics as st
BLUE="#6BC2FF";GREEN="#50E89B";GOLD="#FFD34F";RED="#FF8A86";WHITE="#F4F8FF";GRAY="#A9BED1"
STATES="AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
CITIES={"dallas":("Dallas Love","USW00013960"),"nyc":("New York C Park","USW00094728"),"chicago":("Chicago O Hare","USW00094846"),"denver":("Denver Intl","USW00003017"),"miami":("Miami Intl","USW00012839"),"seattle":("Seattle Tacoma","USW00024233"),"boston":("Boston Logan","USW00014739"),"phoenix":("Phoenix Sky Hbr","USW00023183"),"minneapolis":("Minneapolis","USW00014922"),"los-angeles":("Los Angeles","USW00023174")}
PARKS={"acad":"Acadia","grca":"Grand Canyon","yell":"Yellowstone","yose":"Yosemite","zion":"Zion","grsm":"Great Smoky Mts","glac":"Glacier","romo":"Rocky Mountain","olym":"Olympic","ever":"Everglades"}
REGIONS={"NUS":"United States","R10":"East Coast","R20":"Midwest","R30":"Gulf Coast","R40":"Rocky Mountain","R50":"West Coast"}
GRID={"CAL":"California","CAR":"Carolinas","CENT":"Central","FLA":"Florida","MIDA":"Mid Atlantic","MIDW":"Midwest","NE":"New England","NY":"New York","NW":"Northwest","SE":"Southeast","SW":"Southwest","TEN":"Tennessee","TEX":"Texas"}
RETAIL={"441":"Autos & parts","4423X":"Furniture & elec","444":"Building supply","445":"Food & beverage","446":"Health & beauty","447":"Gas stations","448":"Clothing","451":"Sport & hobby","452":"General merch","453":"Misc retailers","454":"Nonstore"}
WHOLE={"423":"Durable goods","424":"Nondurable"}
FUEL={"BD":"Biodiesel","CNG":"CNG","E85":"E85","HY":"Hydrogen","LNG":"LNG","LPG":"Propane","RD":"Renew diesel"}
def options(d):return {"all":"Overview",**d}
cityopt=options({k:v[0] for k,v in CITIES.items()})
stateopt=options({x.lower():x for x in STATES})
parkopt=options(PARKS)
sportopt={"football":"FBS football","hoops":"Men's D1 hoops"}
CAT=[]
def app(slug,name,title,family,opts,desc,age=4,fav=False,default="all"):
 CAT.append(dict(slug=slug,name=name,title=title,family=family,options=opts,desc=desc,age=age,favorite=fav,default=default))
app("road-warriors","Road Warriors",["ROAD","WARRIORS"],"college",sportopt,"Season-to-date away win percentage from completed regular-season games, excludes neutral-site games; minimum three away games.",4,True,"football")
app("home-advantage","Home Advantage",["HOME","ADVANTAGE"],"college",sportopt,"Home win rate less away win rate in percentage points; minimum three games in each split; excludes neutral venues.",4,True,"football")
app("nail-biters","Nail Biters",["NAIL","BITERS"],"college",sportopt,"Win percentage in completed regular-season games decided by seven points or fewer (football) or five or fewer (basketball); minimum three close games.",4,True,"football")
app("winning-streaks","Winning Streaks",["WINNING","STREAKS"],"college",sportopt,"Current consecutive wins over completed regular-season games; zero for a team whose last game was not a win.",4,True,"football")
app("toughest-schedules","Toughest Schedules",["TOUGHEST","SCHEDULES"],"college",sportopt,"Mean current win percentage of eligible opponents, excluding games lacking opponent data; descriptive not official schedule strength.",4,True,"football")
app("conference-showdown","Conference Showdown",["CONFERENCE","SHOWDOWN"],"college",sportopt,"Conference nonconference win percentage for covered teams against other known conferences; same-division games only. Select conference name as favorite.",4,True,"football")
APPS={a["slug"]:a for a in CAT}
COLORS={x for x in (BLUE,GREEN,GOLD,RED,WHITE,GRAY)}
def clean(x,n=15):
 s=unicodedata.normalize("NFKD",str(x)).encode("ascii","ignore").decode().upper()
 s=" ".join(re.sub(r"[^A-Z0-9 .,+%$:/&'()#?^-]"," ",s).split())
 return (s or "N/A")[:n].rstrip()
def card(label,name,val,stamp="",color=WHITE):
 return [clean(label),clean(name),clean(val),clean(stamp),color]
def num(n,unit="",digits=1):
 n=float(n)
 if abs(n)>=1e9:return f"{n/1e9:.{digits}f}B"+unit
 if abs(n)>=1e6:return f"{n/1e6:.{digits}f}M"+unit
 if abs(n)>=1e4:return f"{n/1e3:.{digits}f}K"+unit
 return f"{n:.{digits}f}"+unit
def scope(name,cards,period,top=None,bottom=None):
 assert cards
 return [name,{"summary":cards[:5],"top":(top or cards)[:5],"bottom":(bottom or cards)[:5]},clean(period)]
def rank(rows,fmt,stamp,metric,lower=False):
 # Deterministic alphabetical handling of equal values; ties share ranks.
 rows=sorted(rows,key=lambda p:((p[1] if lower else -p[1]),p[0]))
 if not rows:raise ValueError("rank has no valid observations")
 hi,lo=rows[0],rows[-1];avg=st.mean(x[1] for x in rows)
 def count(v):return sum(x==v for _,x in rows)
 def rn(v):return 1+sum((x<v if lower else x>v) for _,x in rows)
 top=[card("RANK #"+str(rn(x))+(" T" if count(x)>1 else ""),v,fmt(x),stamp,GREEN) for v,x in rows[:5]]
 bottom=[card("RANK #"+str(rn(x))+(" T" if count(x)>1 else ""),v,fmt(x),stamp,RED) for v,x in reversed(rows[-3:])]
 return [card(("LOWEST" if lower else "HIGHEST")+(" TIE" if count(hi[1])>1 else ""),hi[0],fmt(hi[1]),stamp,GREEN),card("AVERAGE",metric,fmt(avg),stamp,BLUE),card(("HIGHEST" if lower else "LOWEST")+(" TIE" if count(lo[1])>1 else ""),lo[0],fmt(lo[1]),stamp,RED)],top,bottom
def ranked_scope(name,rows,fmt,stamp,metric,lower=False,extra=()):
 a,b,c=rank(rows,fmt,stamp,metric,lower)
 return scope(name,a+list(extra),stamp,b,c)
def feed(slug,scopes,source,today):
 assert slug in APPS and APPS[slug]['default'] in scopes
 return {"version":1,"app":slug,"generated":today.isoformat(),"fixture":False,"source_label":clean(source),"scopes":scopes}
def write_feed(path,payload):
 import json
 path.mkdir(parents=True,exist_ok=True)
 target=path/(payload["app"]+".json")
 tmp=target.with_suffix(".tmp")
 # All visible fields validated for native font bounds and no arbitrary objects.
 for sid,row in payload["scopes"].items():
  assert isinstance(row[0],str) and len(row[2])<=15
  v=row[1]
  for key in ("summary","top","bottom"):
   if key not in v:continue
   assert 1<=len(v[key])<=5
   for c in v[key]:assert len(c)==5 and c[4] in COLORS and max(map(len,c[:4]))<=15
 tmp.write_text(json.dumps(payload,separators=(",",":"),ensure_ascii=True)+"\n");tmp.replace(target)
