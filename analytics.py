from collections import Counter
from statistics import median,mean
from math import ceil
from itertools import accumulate
import hashlib

BANDS=['0','1–2','3–5','6–10','11+']
AGES=['0–14','15–29','30–59','60–119','120–239','240+']
COLORS=['#ff997f','#ffcf79','#aa99ff','#79afff','#69dfc1']
HEAT=['#69dfae','#a6df86','#e0d976','#ffb66e','#f7886a','#f85f72']
SORT=['Lowest saturation','Lowest Gini','Highest median','Highest Pareto ratio','Lowest zero-viewer share']
NAMES=dict(zip("id ca da de es fr it hu nl no pl pt ro sk fi sv tl vi tr cs el bg ru uk ar ms hi th zh ja ko asl".split(),
    "Bahasa Indonesia|Català|Dansk|Deutsch|Español|Français|Italiano|Magyar|Nederlands|Norsk|Polski|Português|Română|Slovenčina|Suomi|Svenska|Tagalog|Tiếng Việt|Türkçe|Čeština|Ελληνικά|Български|Русский|Українська|العربية|بهاس ملايو|मानक हिन्दी|ภาษาไทย|中文|日本語|한국어|American Sign Language".split('|')))
NAMES={'en':'English',**NAMES}
LANG=['All Languages',*NAMES.values()]
def language_name(code):
    code=code.lower().replace('_','-').split('-')[0]
    return NAMES.get({'ase':'asl','fil':'tl','nb':'no','nn':'no','in':'id'}.get(code,code),code)
def saved_language(value):
    return value if value in LANG else 'English' if value=='English only' else LANG[0]
def pct(x,n):return f'{x/n:.1%}' if n else 'N/A'
def agebin(x):return sum(x>=b for b in (15,30,60,120,240))
def viewbin(x):return sum(x>=b for b in (1,3,6,11))
def cohort(d,minutes,top,language,small):
    rows=[r for r in d.get('rows',[]) if r['age']>=minutes and (not language or language==LANG[0] or language_name(r['lang'])==language)]
    rows.sort(key=lambda r:(-r['v'],hashlib.sha256(r['stream'].encode()).digest()))
    removed=len(rows)*top//100
    rows=rows[removed:]
    if small:rows=rows[-((3*len(rows)+9)//10):]
    return rows,removed

def metrics(d,minutes,top,language,small):
    rows,removed=cohort(d,minutes,top,language,small)
    activity=cohort(d,minutes,top,None,small)[0] if language and language!=LANG[0] else rows
    result=dict(d,all_rows=d.get("rows",[]),rows=rows,activity=activity,recent=[r for r in activity if r['age']<30],small=small,keys=[float('inf')]*len(SORT),raw=len(d.get('rows',[])),removed=removed)
    if not rows:return result
    v=[r['v'] for r in rows];n=len(rows);total=sum(v)
    gini=sum((n-1-2*i)*x for i,x in enumerate(v))/((n-1)*total) if total and n>1 else None
    pareto=next((i for i,x in enumerate(accumulate(v),1) if 5*x>=4*total),None) if total else None
    zeros=[r for r in rows if r['v']==0]
    established=[r for r in rows if r['age']>=60]
    ez=sum(r['v']==0 for r in established)
    new=[r for r in rows if r['age']<30]
    factors=[('Zero viewers',len(zeros),n,40),('1–2 viewers',sum(1<=x<=2 for x in v),n,20),
             ('Zero after 60+ min',ez,len(established),25),('Live under 30 min',len(new),n,15)]
    score=100*sum(a/b*w for _,a,b,w in factors if b)/sum(w for _,a,b,w in factors if b)
    med=median(v)
    result.update(n=n,total=total,gini=gini,pareto=pareto,zeros=zeros,est=established,ez=ez,new=new,
                  score=score,factors=factors,med=med,
                  keys=[score,gini if gini!=None else 2,-med,-pareto/n if pareto else 1,len(zeros)/n])
    return result

def distribution(d,kind):
    rows=d['activity'] if kind=='new' else d['rows']
    viewers=kind=='views'
    names,colors,field,idx=(BANDS,COLORS,'v',viewbin) if viewers else (AGES,HEAT[::-1],'age',agebin)
    vals=[r[field] for r in rows];counts=Counter(map(idx,vals))
    avg=mean(vals) if vals else None
    return [(k,counts[i],colors[i]) for i,k in enumerate(names)],avg,idx(avg) if vals else None

HOURS=['0–1 hours','1–2 hours','2–3 hours','3–4 hours','4–5+ hours']
def hourly_activity(rows):
    counts=[0]*5
    viewers=[0]*5
    for r in rows:
        i=min(4,max(0,int(r['age']//60)))
        counts[i]+=1
        viewers[i]+=r['v']
    total=sum(viewers)
    return [(name,c,v,v/total if total else None)
            for name,c,v in zip(HOURS,counts,viewers)]
