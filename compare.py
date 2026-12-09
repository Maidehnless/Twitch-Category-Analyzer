import tkinter as tk
from tkinter import ttk,messagebox,filedialog
import datetime as dt, queue, threading, json, csv, time, colorsys, statistics, webbrowser
import storage as store, twitch

BG='#101219'; PANEL='#1b1e29'; INPUT='#282e3d'; WHITE='#eef1fb'; GREY='#b6bed1'; GREEN='#75e4ca'
from analytics import *
import urllib.parse,re,unicodedata
AWST=dt.timezone(dt.timedelta(hours=8))
profiles={};modes={};generation=0
def colour(x):
    if x is None:return GREY
    return '#%02x%02x%02x'%tuple(round(y*255) for y in colorsys.hls_to_rgb((1-x)*145/360,.69,.8))
def link(name):
    slug=re.sub('-+','-',re.sub(r'[^a-z0-9_-]','',unicodedata.normalize('NFKD',name.lower().replace(' ','-')))).strip('-')
    webbrowser.open('https://www.twitch.tv/directory/category/'+slug if slug else 'https://www.twitch.tv/search?term='+urllib.parse.quote(name))
def light(ok):
    connect.configure(bg=GREEN if ok else '#ff858a',fg=BG,text='Connections  •  '+('Online' if ok else 'Offline'))
def verify():
    global generation
    generation+=1;version=generation
    light(False)
    if not all(login):return
    status.set('Testing Twitch credentials…')
    args=auth()
    def done(out):
        if version!=generation:return
        light(out is True)
        status.set('Twitch connection verified.' if out is True else str(out))
    job(lambda:twitch.scan(args,'verify'),done)
def frame(parent,bg=None,**kw):return tk.Frame(parent,bg=bg or parent['bg'],**kw)
def label(p,text,color=WHITE,size=10,bold=False,**kw):
    return tk.Label(p,text=text,bg=p['bg'],fg=color,font=('Segoe UI',size,'bold' if bold else 'normal'),**kw)
def button(p,text,fn,accent=False):
    return tk.Button(p,text=text,command=fn,bg=GREEN if accent else INPUT,fg=BG if accent else WHITE,activebackground=GREY,relief='flat',padx=12,pady=6,cursor='hand2')
def check(p,text,var,fn=None):
    return tk.Checkbutton(p,text=text,variable=var,command=fn,bg=p['bg'],fg=WHITE,selectcolor=INPUT,activebackground=INPUT,activeforeground=WHITE,anchor='w')
def left(widget,pad=4):
    widget.pack(side='left',padx=pad);return widget
def popup(title,size):
    w=tk.Toplevel(root,bg=BG);w.withdraw();w.title(title);w.transient(root)
    width,height=map(int,size.split('x'))
    scale=max(1,root.winfo_fpixels('1i')/96)
    width=min(round(width*scale),root.winfo_screenwidth()-36)
    height=min(round(height*scale),root.winfo_screenheight()-90)
    x=max(0,min(root.winfo_screenwidth()-width-14,root.winfo_rootx()+(root.winfo_width()-width)//2))
    y=max(32,min(root.winfo_screenheight()-height-64,root.winfo_rooty()+(root.winfo_height()-height)//2))
    w.geometry(f'{width}x{height}+{x}+{y}');w.resizable(False,False)
    w.bind('<Escape>',lambda e:w.destroy())
    def present():
        w.deiconify();w.grab_set()
    w.after_idle(present)
    return w
def scroll(p):
    cv=tk.Canvas(p,bg=p['bg'],highlightthickness=0)
    bar=ttk.Scrollbar(p,command=cv.yview);bar.pack(side='right',fill='y')
    cv.configure(yscrollcommand=bar.set);cv.pack(fill='both',expand=True)
    inner=frame(cv);win=cv.create_window(0,0,anchor='nw',window=inner)
    def fit(e=None):
        height=max(cv.winfo_height(),inner.winfo_reqheight())
        cv.configure(scrollregion=(0,0,cv.winfo_width(),height))
        if height<=cv.winfo_height():
            cv.yview_moveto(0)
            if p!=root and bar.winfo_manager():bar.pack_forget()
        elif not bar.winfo_manager():bar.pack(side='right',fill='y',before=cv)
    inner.bind('<Configure>',fit)
    cv.bind('<Configure>',fit)
    cv.bind('<Configure>',lambda e:cv.itemconfigure(win,width=e.width),add='+')
    def wheel(e):
        if e.widget.winfo_toplevel()==p.winfo_toplevel() and not isinstance(e.widget,(tk.Text,ttk.Treeview,ttk.Combobox)):
            if inner.winfo_reqheight()<=cv.winfo_height():return
            cv.yview_scroll(-1 if e.delta>0 else 1,'units')
    p.winfo_toplevel().bind('<MouseWheel>',wheel)
    return inner,cv
def clear(p):
    for child in p.winfo_children():child.destroy()
def job(fn,done):
    def run():
        try: result=fn()
        except ValueError as e:result=str(e)
        except Exception:result='Cannot reach Twitch. Check your connection and retry.'
        events.put((done,result))
    threading.Thread(target=run,daemon=True).start()
def pump():
    try:
        while not events.empty():
            fn,value=events.get();fn(value)
    finally:root.timer=root.after(80,pump)
def params():
    unique={x.strip().casefold():x.strip() for x in names.get('1.0','end').splitlines() if x.strip()}
    return dict(names=list(unique.values()),language=language.get(),top=top.get() or '0',minutes=minutes.get() or '0',sort=order.get())
def persist():
    try:store.write(store.settings,json.dumps(dict(last=params(),history=history)).encode())
    except OSError:messagebox.showerror('Preferences','Could not save search settings.')
def restore(p):
    names.delete('1.0','end');names.insert('1.0','\n'.join(p.get('names',[])))
    language.set(p.get('language',LANG[0]))
    minutes.set(p.get('minutes','0') if p.get('enabled',True) else '0')
    top.set(p.get('top','0'));order.set(p['sort'] if p.get('sort') in SORT else SORT[0])
    draw()
def recent():
    w=popup('Recent searches','670x530')
    label(w,'Select a search to restore its settings',GREEN,12,True).pack(pady=12)
    def select(p):restore(p);w.destroy();status.set('Search restored. Click Scan Twitch to update results.')
    def erase():history.clear();persist();w.destroy()
    button(w,'Clear history',erase).pack(side='bottom',pady=8)
    body,_=scroll(w)
    if not history:label(body,'Your last 10 scans will appear here.',GREY).pack()
    for item in history:
        info=item['language']+'  ·  '+(item['minutes'] if item.get('enabled',True) else '0')+' min+  ·  Top '+item.get('top','0')+'%  ·  '+item['sort']
        b=button(body,', '.join(item['names'])+'\n'+info,lambda x=item:select(x));b.configure(anchor='w',justify='left',wraplength=540);b.pack(fill='x',padx=14,pady=4)
def connection():
    global login,generation
    generation+=1
    w=popup('Twitch connection','590x370')
    client,secret=login
    inputs=[]
    for title,value,mask in [('Client ID',client,''),('Client secret',secret,'•')]:
        label(w,title).pack(anchor='w',padx=20,pady=(12,4))
        e=tk.Entry(w,bg=INPUT,fg=WHITE,insertbackground=WHITE,show=mask);e.insert(0,value);e.pack(fill='x',padx=20,ipady=6);inputs.append(e)
    remember=tk.BooleanVar(value=store.vault.exists())
    check(w,'Remember on this Windows account',remember).pack(anchor='w',padx=18,pady=10)
    label(w,'Uncheck and apply to keep credentials for this session only.',GREY).pack()
    def apply(forget=False):
        global login
        pair=tuple(x.get().strip() for x in inputs)
        if not forget and not all(pair):messagebox.showwarning('Connection','Enter both fields.',parent=w);return
        def finish(out):
            global login
            if not w.winfo_exists():return
            apply_button.configure(state='normal')
            if out is not True:
                light(False);status.set(str(out))
                messagebox.showerror('Connection',str(out),parent=w);return
            try:store.save_login(pair if remember.get() and not forget else None)
            except OSError:
                messagebox.showerror('Connection','Could not update protected credentials. Check Windows access or use session only.',parent=w);return
            login=('','') if forget else pair
            light(not forget)
            if forget:twitch.cache.clear()
            status.set('Credentials removed.' if forget else 'Twitch connection verified.')
            w.destroy()
        if forget:finish(True);return
        apply_button.configure(state='disabled')
        light(False);status.set('Testing Twitch credentials…')
        job(lambda:twitch.scan(dict(client=pair[0],secret=pair[1]),'verify'),finish)
    foot=frame(w);foot.pack(pady=16)
    left(button(foot,'Forget credentials',lambda:apply(True)));left(button(foot,'Cancel',w.destroy))
    apply_button=left(button(foot,'Test & apply',apply,True))
def auth():return dict(client=login[0],secret=login[1])
def browse():
    if not all(login):connection();return
    w=popup('Browse Twitch categories','620x640')
    selected={x.casefold():x for x in params()['names']}
    q=tk.StringVar();info=tk.StringVar();count=tk.StringVar()
    label(w,'Search categories',GREEN,12,True).pack(anchor='w',padx=16,pady=8)
    entry=tk.Entry(w,textvariable=q,bg=INPUT,fg=WHITE,insertbackground=WHITE);entry.pack(fill='x',padx=16,ipady=6);entry.focus_set()
    label(w,'',GREY,textvariable=info,wraplength=510).pack(pady=7)
    foot=frame(w);foot.pack(side='bottom',fill='x',padx=12,pady=10)
    def commit():
        names.delete('1.0','end');names.insert('1.0','\n'.join(selected.values()));w.destroy()
    button(foot,'OK',commit,True).pack(side='right')
    button(foot,'Close',w.destroy).pack(side='right',padx=6)
    left(label(foot,'',textvariable=count))
    body,cv=scroll(w)
    def toggle(n,v):
        if v.get() and len(selected)>=20:v.set(False);info.set('Maximum 20 categories.');return
        if v.get():selected[n.casefold()]=n
        else:selected.pop(n.casefold(),None)
        count.set(f'{len(selected)} / 20 selected')
    count.set(f'{len(selected)} / 20 selected')
    def fetch(cursor=None):
        term=q.get().strip();args=dict(auth(),query=term,cursor=cursor)
        version=w.version
        info.set('Loading categories…')
        def display(out):
            if not w.winfo_exists() or w.version!=version:return
            if isinstance(out,str):light(False);info.set(out);return
            light(True)
            info.set(('Search results' if out['names'] else 'No matches') if term else 'Top 20 worldwide by current viewers')
            for i,n in enumerate(out['names'],1):
                v=tk.BooleanVar(value=n.casefold() in selected)
                check(body,n if term else f'{i:02}    {n}',v,lambda a=n,b=v:toggle(a,b)).pack(fill='x',padx=12,pady=2)
            if out['cursor']:
                more=button(body,'More results',lambda:(more.destroy(),fetch(out['cursor'])));more.pack()
        job(lambda:twitch.scan(args,'/categories'),display)
    w.version=0;w.timer=None
    def changed(*_):
        w.version+=1;clear(body);cv.yview_moveto(0)
        if w.timer:w.after_cancel(w.timer)
        w.timer=w.after(350,fetch)
    q.trace_add('write',changed);fetch()
TITLES={'views':'Viewer distribution','zero':'Established zero-viewer rate','new':'New streamer competition','score':'Saturation rating'}
def table(body,head,rows):
    grid=frame(body,PANEL,padx=10,pady=8);grid.pack(fill='x',pady=8)
    for i,row in enumerate([head]+rows):
        for j,x in enumerate(row):
            grid.columnconfigure(j,weight=1)
            label(grid,str(x),GREEN if i==0 else WHITE,10,i==0).grid(row=i,column=j,sticky='w' if not j else 'e',pady=4)
def note(p,t):
    label(p,t,GREY,wraplength=615,justify='left').pack(anchor='w',pady=5)
def detail(d,kind):
    w=popup(TITLES[kind],{'views':'780x510','zero':'780x520','new':'780x590','score':'780x545'}[kind])
    title=frame(w,padx=18,pady=12);title.pack(fill='x')
    label(title,d['name'],WHITE,14,True,wraplength=650).pack(anchor='w')
    label(title,('Smaller Communities' if d['small'] else 'General')+f"   ·   {d['n']:,} channels   /   {d['total']:,} viewers",GREEN).pack(anchor='w')
    button(w,'Close',w.destroy).pack(side='bottom',pady=8)
    wrapper=frame(w,padx=18);wrapper.pack(fill='both',expand=True)
    body,cv=scroll(wrapper)
    cv.yview_moveto(0)
    rows=d['rows'];n=len(rows)
    if kind=='score':
        label(body,f"{d['score']:.1f} / 100",colour(d['score']/100),21,True).pack(anchor='w')
        denom=sum(wt for _,a,b,wt in d['factors'] if b)
        table(body,['Indicator','Count','Rate','Weight','Points'],[(k,f'{a:,} / {b:,}',pct(a,b),pct(wt,denom) if b else 'N/A',f'{100*wt*a/b/denom:.2f}' if b else '—') for k,a,b,wt in d['factors']])
        note(body,'Higher scores indicate more saturation in this snapshot. Each contribution equals the rate multiplied by its weight and 100. The four base weights are 40%, 20%, 25% and 15%. Missing groups are skipped and weights rescaled.')
        note(body,'This is a heuristic, not a probability of being discovered. The 60+ minute group counts broadcasts currently at zero. A single scan cannot tell how long they have been at zero. A small sample or an uptime exclusion can skew the score.')
    elif kind=='views':
        parts,avg,_=distribution(d,kind)
        note(body,f'Mean {avg:,.2f} viewers per channel. Pareto is the smallest share of channels accounting for at least 80% of viewers. Normalised Gini ranges from 0 for equal audiences to 1 for complete concentration.')
        tab=[]
        for i,(name,c,_) in enumerate(parts):
            total=sum(r['v'] for r in rows if viewbin(r['v'])==i)
            tab.append((name,f'{c:,}',pct(c,n),f'{total:,}',pct(total,d['total'])))
        table(body,['Bracket','Channels','Channel share','Viewers','Audience share'],tab)
    elif kind=='zero':
        note(body,'Uptime in minutes. The coloured bar groups only zero-viewer channels. The rate below divides those channels by all channels in each uptime bracket.')
        tab=[]
        for i,b in enumerate(AGES):
            group=[r for r in rows if agebin(r['age'])==i];z=sum(r['v']==0 for r in group)
            tab.append((b,len(group),z,pct(z,len(group))))
        table(body,['Uptime','Channels','Zero viewers','Zero rate'],tab)
        note(body,f"Established (60+ min)   {d['ez']} of {len(d['est'])}   ·   {pct(d['ez'],len(d['est']))}")
    else:
        new=d['new']
        note(body,f'{len(new):,} channels live under 30 minutes. The card bar shows all uptime brackets. Language and broadcaster breakdowns below use only recent starts.')
        if not new:return
        controls=frame(body);controls.pack(fill='x')
        content=frame(body);content.pack(fill='x')
        def show(mode):
            clear(content);cv.yview_moveto(0)
            if mode=='Status':
                ids=[r['uid'] for r in new if r['uid'] not in profiles]
                if ids:
                    if not all(login):note(content,'Connect to Twitch first.');return
                    note(content,'Checking affiliate and partner status…')
                    args=dict(auth(),ids=ids)
                    def complete(out):
                        if not w.winfo_exists():return
                        if isinstance(out,str):light(False);clear(content);note(content,out);return
                        profiles.update({uid:out.get(uid,'unknown') for uid in ids})
                        if current.get()=='Status':show('Status')
                    job(lambda:twitch.scan(args,'profiles'),complete);return
            def bucket(r):
                if mode=='Languages':return r['lang']
                if mode=='Views':return BANDS[viewbin(r['v'])]
                return profiles[r['uid']].title()
            cnt=Counter(bucket(r) for r in new)
            tab=[(k,c,pct(c,len(new)),sum(r['v'] for r in new if bucket(r)==k)) for k,c in cnt.most_common()]
            table(content,[mode,'Channels','Share','Viewers'],tab)
        current=tk.StringVar(value='Languages')
        for m in ('Languages','Views','Status'):
            left(button(controls,'Affiliate status' if m=='Status' else m,lambda x=m:(current.set(x),show(x))))
        show('Languages')
class Chart:
    def __init__(self,parent,kind,owner):
        self.kind=kind
        self.parts=[]
        group=frame(parent);group.pack(fill='x',pady=(6,0))
        head=frame(group);head.pack(fill='x')
        title=left(label(head,TITLES[kind]+' ›',WHITE,9,True,cursor='hand2'),0)
        self.subtitle=label(head,'',GREEN,9);self.subtitle.pack(side='right')
        self.bar=tk.Canvas(group,bg=PANEL,width=1,height=22,highlightthickness=0,cursor='hand2')
        self.bar.pack(fill='x')
        self.hint=label(group,'',GREY,9,anchor='w',width=1);self.hint.pack(fill='x')
        self.unit=' viewers' if kind=='views' else ' min'
        for widget in (title,self.bar,self.subtitle):
            widget.bind('<Button-1>',lambda e:detail(owner.current,kind))
        self.rects=[self.bar.create_rectangle(0,0,0,0,outline='') for _ in range(6)]
        self.arrow=self.bar.create_polygon(0,0,0,0,0,0,fill=WHITE)
        self.bar.bind('<Configure>',self.paint)
        self.bar.bind('<Motion>',self.hover)
        self.bar.bind('<Leave>',lambda e:self.hint.configure(text=self.summary))
    def update(self,d):
        parts,avg,marker=distribution(d,self.kind)
        sub={'views':'Brackets','zero':pct(d['ez'],len(d['est']))+' 60m+','new':pct(len(d['new']),d['n'])+' <30m'}[self.kind]
        self.subtitle.configure(text=sub)
        self.summary=f'Mean  {avg:,.1f}'+self.unit if avg is not None else 'No zero-viewer channels'
        self.hint.configure(text=self.summary)
        if parts==self.parts and marker==self.marker:return
        self.parts=parts;self.marker=marker;self.total=sum(c for _,c,_ in parts)
        self.paint()
    def paint(self,event=None):
        if not self.parts:return
        width=self.bar.winfo_width();pos=0;point=None
        for i,(_,c,col) in enumerate(self.parts):
            x=pos;pos+=width*c/self.total if self.total else (width if i==0 else 0)
            self.bar.coords(self.rects[i],x,9,pos,22)
            self.bar.itemconfigure(self.rects[i],fill=col if self.total else INPUT,state='normal' if pos>x else 'hidden')
            if i==self.marker:point=(x+pos)/2
        if point is None:self.bar.itemconfigure(self.arrow,state='hidden')
        else:
            x=min(width-5,max(5,point))
            self.bar.coords(self.arrow,x-4,1,x+4,1,x,8)
            self.bar.itemconfigure(self.arrow,state='normal')
    def hover(self,e):
        x=e.x*self.total/max(self.bar.winfo_width(),1)
        for k,c,_ in self.parts:
            if x<c:
                self.hint.configure(text=f'{k}{self.unit}  ·  {c:,} channels ({pct(c,self.total)})')
                break
            x-=c

class CategoryCard:
    def __init__(self,name):
        self.name=name;self.position=None
        self.frame=f=frame(cards,PANEL,padx=13,pady=10)
        title=label(f,name+' ↗',WHITE,13,True,wraplength=290,justify='left',cursor='hand2')
        title.pack(anchor='w');title.bind('<Button-1>',lambda e:link(name))
        tabs=frame(f);tabs.pack(fill='x',pady=5)
        self.buttons=[]
        for i,t in enumerate(('General','Smaller Communities')):
            b=button(tabs,t,lambda s=bool(i):self.switch(s))
            b.configure(padx=4,pady=3,font=('Segoe UI',9))
            b.pack(side='left',expand=True,fill='x');self.buttons.append(b)
        self.stats=label(f,'',GREY,wraplength=290,justify='left');self.stats.pack(anchor='w')
        self.body=body=frame(f)
        gbox=frame(body);gbox.pack(fill='x')
        self.gini=left(label(gbox,'',GREY,19,True),0);left(label(gbox,'Gini coefficient',GREY,9))
        self.charts=[Chart(body,'views',self)]
        self.fields=[]
        for field in ('Median viewers','Pareto ratio (80%)'):
            row=frame(body);row.pack(fill='x')
            label(row,field,GREY,9).pack(side='left')
            value=label(row,'',WHITE,9,True);value.pack(side='right');self.fields.append(value)
        self.score=button(body,'',lambda:detail(self.current,'score'))
        self.score.configure(pady=4);self.score.pack(fill='x',pady=4)
        self.charts.extend(Chart(body,k,self) for k in ('zero','new'))
        self.stamp=label(body,'',GREY,8);self.stamp.pack(anchor='w',pady=(6,0))
    def switch(self,small):
        if self.current['small']==small:return
        modes[self.name]=small
        self.refresh()
        visible[self.index]=self.current
    def refresh(self):
        small=modes.get(self.name,False)
        if small and self.small is None:
            self.small=metrics(self.raw,minimum,excluded,english,True)
        self.current=d=self.small if small else self.general
        for i,b in enumerate(self.buttons):
            active=bool(i)==small
            b.configure(bg=GREEN if active else INPUT,fg=BG if active else WHITE)
        if not d['rows']:
            self.body.pack_forget()
            self.stats.configure(text=d.get('error',f"{d['raw']:,} scanned. No channels match these filters."))
            return
        if not self.body.winfo_manager():self.body.pack(fill='x')
        n=d['n'];g=d['gini']
        self.stats.configure(text=f"{n:,} channels  ·  {d['total']:,} viewers")
        self.gini.configure(text='N/A' if g is None else f'{g:.3f}',fg=colour(g))
        self.fields[0].configure(text=format(d['med'],','))
        self.fields[1].configure(text=pct(d['pareto'],n) if d['pareto'] else 'N/A')
        self.score.configure(text=f"Saturation rating     {d['score']:.1f} / 100    ›",fg=colour(d['score']/100))
        for chart in self.charts:chart.update(d)
        self.stamp.configure(text=dt.datetime.fromtimestamp(d['at'],AWST).strftime('%H:%M:%S AWST')+f"  ·  {d['raw']:,} scanned")

pool={};pending=None
def schedule(*_):
    global pending
    if pending:root.after_cancel(pending)
    pending=root.after(220,draw)
def draw(*_):
    global visible,cols,minimum,excluded,english,pending
    if pending:root.after_cancel(pending);pending=None
    minimum=int(minutes.get() or 0);excluded=int(top.get() or 0);english=language.get()=='English only'
    filters=(minimum,excluded,english)
    live={d['name'] for d in data}
    for key in set(pool)-live:pool.pop(key).frame.destroy()
    ordered=[]
    for raw in data:
        name=raw['name']
        if name not in pool:pool[name]=CategoryCard(name)
        card=pool[name]
        if getattr(card,'raw',None) is not raw or card.filters!=filters:
            card.raw=raw;card.filters=filters;card.small=None
            card.general=metrics(raw,*filters,False)
            card.refresh()
        ordered.append(card)
    rank=SORT.index(order.get())
    ordered.sort(key=lambda card:card.general['keys'][rank])
    visible=[c.current for c in ordered]
    export.configure(state='normal' if any(d['rows'] for d in visible) else 'disabled')
    cols=max(1,min(4,canvas.winfo_width()//340))
    for i in range(4):cards.columnconfigure(i,weight=int(i<cols),uniform='card' if i<cols else '')
    for i,card in enumerate(ordered):
        card.index=i
        pos=divmod(i,cols)
        if card.position!=pos:
            card.frame.grid(row=pos[0],column=pos[1],sticky='new',padx=5,pady=6)
            card.position=pos
    if ordered:empty.grid_remove()
    else:empty.grid(columnspan=cols,pady=55)
    caption.set(source+'  ·  '+language.get())
def run():
    global source,generation
    generation+=1
    if not all(login):connection();return
    p=params()
    if not 1<=len(p['names'])<=20:status.set('Choose 1–20 categories.');return
    if p in history:history.remove(p)
    history.insert(0,p);del history[10:];persist()
    args=dict(auth(),names=p['names'],english=p['language']==LANG[0])
    for b in busy:b.configure(state='disabled')
    status.set('Connecting to Twitch…')
    def done(out):
        global source,data
        for b in busy:b.configure(state='normal')
        if isinstance(out,str):light(False);status.set(out);return
        data=out;source='Snapshot';profiles.clear();light(any('rows' in d for d in out))
        status.set('Some categories failed. See their cards.' if any('error' in d for d in out) else 'Scan complete.')
        draw()
    job(lambda:twitch.scan(args,progress=lambda name:events.put((status.set,'Scanning '+name+'…'))),done)
def save_csv():
    if pending:draw()
    path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile='TwitchCompare.csv')
    if not path:return
    try:
        with open(path,'w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(['category','view','scan_utc','stream_id','channel','viewers','started_utc','language','minimum_minutes','excluded_top_percent','gini','saturation'])
            for d in visible:
                for r in d['rows']:
                    fields=[d['name'],'Smaller Communities' if d['small'] else 'General',dt.datetime.fromtimestamp(d['at'],dt.timezone.utc).isoformat(),r['stream'],r['login'],r['v'],r['started'],r['lang'],minimum,top.get() or 0,d['gini'],d['score']]
                    w.writerow(["'"+x if isinstance(x,str) and x.startswith(('=','+','-','@',' ','\t','\r','\n')) else x for x in fields])
        status.set('CSV saved for the displayed selections.')
    except OSError:messagebox.showerror('Export','Cannot write CSV. Check the destination.')
def close():persist();root.after_cancel(root.timer);root.destroy()

if __name__=='__main__':
    root=tk.Tk();root.title('Twitch Compare  •  Desktop 4.1');root.configure(bg=BG,padx=16,pady=12)
    root.geometry(f'{min(1240,root.winfo_screenwidth()-60)}x{min(980,root.winfo_screenheight()-90)}')
    root.minsize(920,600);root.option_add('*Font',('Segoe UI',10))
    events=queue.Queue();data=[];visible=[];source='Results';cols=0
    status=tk.StringVar(value='Ready.');caption=tk.StringVar()
    try:login=store.load_login()
    except Exception:login=('','');status.set('Could not unlock saved credentials. Enter them again in Connection.')
    try:prefs=json.loads(store.settings.read_text(encoding='utf8'))
    except (OSError,ValueError):prefs={}
    history=prefs.get('history',[])
    for item in history:
        if item.get('sort') not in SORT:item['sort']=SORT[0]
    heading=frame(root);heading.pack(fill='x',pady=(0,10))
    left(label(heading,'Twitch Compare',GREEN,18,True))
    connect=button(heading,'Connection',connection);connect.pack(side='right')
    button(heading,'Recent searches',recent).pack(side='right')
    panel=frame(root,PANEL,padx=10,pady=12);panel.pack(fill='x')
    browse_btn=left(button(panel,'＋ Browse',browse))
    scan_btn=button(panel,'Scan Twitch',run,True);scan_btn.pack(side='right',padx=6)
    busy=[scan_btn,browse_btn,connect]
    uptime=frame(panel);uptime.pack(side='right',padx=10)
    minutes=tk.StringVar();top=tk.StringVar()
    label(uptime,'EXCLUDED CHANNELS',GREEN,9,True).pack(anchor='w')
    for title,var,unit,limit in [('Sub',minutes,'min live',9999999),('Top',top,'% channels',100)]:
        group=frame(uptime);group.pack(fill='x',pady=1)
        left(label(group,title,width=3),1)
        valid=root.register(lambda s,m=limit:not s or (s.isascii() and s.isdigit() and len(s)<=7 and int(s)<=m))
        left(tk.Entry(group,width=6,textvariable=var,validate='key',validatecommand=(valid,'%P')),2)
        left(label(group,unit,GREY),1)
    lang=frame(panel);lang.pack(side='right',padx=8)
    label(lang,'Language',GREY).pack(anchor='w')
    language=ttk.Combobox(lang,state='readonly',values=LANG,width=15);language.pack()
    box=frame(panel);box.pack(fill='x',expand=True,padx=10)
    label(box,'Categories · one per line, up to 20',GREY).pack(anchor='w')
    names=tk.Text(box,height=3,width=16,wrap='none',bg=INPUT,fg=WHITE,insertbackground=WHITE,relief='flat',padx=6,pady=4,undo=True)
    scrollbar=ttk.Scrollbar(box,command=names.yview);scrollbar.pack(side='right',fill='y')
    names.configure(yscrollcommand=scrollbar.set);names.pack(fill='x')
    tools=frame(root);tools.pack(fill='x',pady=10)
    left(label(tools,'',WHITE,11,True,textvariable=caption))
    export=button(tools,'Export CSV',save_csv);export.pack(side='right')
    order=ttk.Combobox(tools,state='readonly',values=SORT,width=29);order.pack(side='right',padx=10);order.bind('<<ComboboxSelected>>',draw)
    label(tools,'Sort by (General)',GREY).pack(side='right')
    language.bind('<<ComboboxSelected>>',draw)
    label(root,'',GREY,textvariable=status,anchor='w').pack(side='bottom',fill='x')
    cards,canvas=scroll(root)
    empty=label(cards,'Choose categories and scan Twitch.',GREY,12)
    canvas.bind('<Configure>',lambda e:draw() if cols!=max(1,min(4,e.width//340)) else None,add='+')
    restore(prefs.get('last',{}));minutes.trace_add('write',schedule);top.trace_add('write',schedule)
    verify()
    root.protocol('WM_DELETE_WINDOW',close);pump();root.mainloop()
