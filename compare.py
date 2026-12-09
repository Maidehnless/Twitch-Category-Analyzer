import tkinter as tk
from tkinter import ttk,messagebox,filedialog
import datetime as dt, queue, threading, json, csv, time, colorsys, statistics, webbrowser
import storage as store, twitch, placement, updater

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
    connect.configure(bg=GREEN if ok else '#ff858a',fg=BG,text='Settings',activebackground='#a1f3de' if ok else '#ffabb0')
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
    box=placement.popup_box(root,round(width*scale),round(height*scale))
    w.geometry(f'{box[2]}x{box[3]}+{box[0]}+{box[1]}')
    w.resizable(False,False)
    w.bind('<Escape>',lambda e:w.destroy())
    def present():
        w.deiconify();w.update_idletasks()
        if store.os.name=='nt':
            actual=placement.rect(w)
            placement.place(w,placement.popup_box(root,actual[2],actual[3]))
        w.grab_set()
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
    try:store.write(store.settings,json.dumps(dict(last=params(),history=history,window=window_state())).encode())
    except OSError:messagebox.showerror('Preferences','Could not save search settings.')
def restore(p):
    names.delete('1.0','end');names.insert('1.0','\n'.join(p.get('names',[])))
    language.set(saved_language(p.get('language')))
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
    w=popup('Settings','590x400')
    version_link=label(w,'',GREEN,10,True,textvariable=update_text,cursor='hand2')
    version_link.pack(side='bottom',pady=15)
    version_link.bind('<Button-1>',lambda e:webbrowser.open(updater.URL))
    client,secret=login
    inputs=[]
    for title,value,mask in [('Client ID',client,''),('Client secret',secret,'•')]:
        label(w,title).pack(anchor='w',padx=20,pady=(12,4))
        e=tk.Entry(w,bg=INPUT,fg=WHITE,insertbackground=WHITE,show=mask);e.insert(0,value);e.pack(fill='x',padx=20,ipady=6);inputs.append(e)
    remember=tk.BooleanVar(value=store.vault.exists())
    check(w,'Encrypt and save credentials',remember).pack(anchor='w',padx=18,pady=10)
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
def browse_items(selected,toplist,matches,term):
    if not term.strip():
        return (sorted(selected.values(),key=str.casefold)+[n for n in toplist if n.casefold() not in selected])[:20]
    def clean(t):
        return ' '.join(re.findall(r'[^\W_]+',''.join(c for c in unicodedata.normalize('NFKD',t.casefold()) if not unicodedata.combining(c))))
    needle=clean(term)
    if not needle:return []
    def rank(n):
        title=clean(n)
        return (title!=needle,not title.startswith(needle),len(title),title)
    return sorted([n for n in matches if ' '+needle in ' '+clean(n)],key=rank)
def browse():
    if not all(login):connection();return
    w=popup('Browse Twitch categories','650x650')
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
    w.toplist=None;w.matches={};w.cursor=None;w.version=0;w.timer=None
    def toggle(n,v):
        if v.get() and len(selected)>=20:v.set(False);info.set('Maximum 20 categories.');return
        if v.get():selected[n.casefold()]=n
        else:selected.pop(n.casefold(),None)
        count.set(f'{len(selected)} / 20 selected')
        if not q.get().strip():render();cv.yview_moveto(0)
    def reset():
        selected.clear();render();cv.yview_moveto(0)
    left(button(foot,'Deselect all',reset))
    def render():
        clear(body);term=q.get().strip()
        count.set(f'{len(selected)} / 20 selected')
        items=browse_items(selected,w.toplist or [],w.matches.values(),term)
        info.set(('Matching titles' if items else 'No close matches') if term else 'Selected A–Z, then most watched worldwide')
        for i,n in enumerate(items,1):
            v=tk.BooleanVar(value=n.casefold() in selected)
            check(body,n if term else f'{i:02}    {n}',v,lambda a=n,b=v:toggle(a,b)).pack(fill='x',padx=12,pady=2)
        if term and w.cursor:
            more=button(body,'More results',lambda:(more.destroy(),fetch(w.cursor)));more.pack()
    def fetch(cursor=None):
        term=q.get().strip();args=dict(auth(),query=term,cursor=cursor)
        version=w.version
        info.set('Loading categories…')
        def display(out):
            if not w.winfo_exists() or w.version!=version:return
            if isinstance(out,str):light(False);info.set(out);return
            light(True)
            if term:
                w.matches.update({n.casefold():n for n in out['names']})
                w.cursor=out['cursor']
            else:w.toplist=out['names']
            render()
        job(lambda:twitch.scan(args,'/categories'),display)
    def changed(*_):
        w.version+=1;w.matches.clear();w.cursor=None;cv.yview_moveto(0)
        if w.timer:w.after_cancel(w.timer)
        if not q.get().strip() and w.toplist is not None:render();return
        clear(body);info.set('Searching…');w.timer=w.after(300,fetch)
    count.set(f'{len(selected)} / 20 selected')
    q.trace_add('write',changed);fetch()
TITLES={'views':'Viewer distribution','new':'Activity Influx','score':'Saturation rating'}
def table(body,head,rows):
    grid=frame(body,PANEL,padx=10,pady=8);grid.pack(fill='x',pady=8)
    for i,row in enumerate([head]+rows):
        for j,x in enumerate(row):
            grid.columnconfigure(j,weight=1)
            label(grid,str(x),GREEN if i==0 else WHITE,10,i==0).grid(row=i,column=j,sticky='w' if not j else 'e',pady=4)
def note(p,t):
    label(p,t,GREY,wraplength=615,justify='left').pack(anchor='w',pady=5)
def detail(d,kind):
    w=popup(TITLES[kind],{'views':'780x510','new':'780x590','score':'780x545'}[kind])
    if kind=='new':
        d=dict(d,rows=d['activity'],n=len(d['activity']),total=sum(r['v'] for r in d['activity']))
    title=frame(w,padx=18,pady=12);title.pack(fill='x')
    label(title,d['name'],WHITE,14,True,wraplength=650).pack(anchor='w')
    base_title=('Smaller Communities' if d['small'] else 'General')+f"   ·   {d['n']:,} channels   /   {d['total']:,} viewers"
    summary=label(title,base_title,GREEN);summary.pack(anchor='w')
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
    else:
        new=d['recent']
        context=label(body,"",GREY,wraplength=650,justify="left");context.pack(anchor="w",pady=6)
        controls=frame(body);controls.pack(fill='x')
        content=frame(body);content.pack(fill='x')
        active=None
        buttons={}
        pending_profiles=False
        def show(mode):
            nonlocal active,pending_profiles
            active=mode
            for key,b in buttons.items():b.configure(bg=GREEN if key==mode else INPUT,fg=BG if key==mode else WHITE)
            clear(content);cv.yview_moveto(0)
            activity=mode=='Activity'
            full=mode=='Affiliate Status'
            group=d['all_rows'] if full else new
            summary.configure(text=f"Full category   ·   {len(group):,} channels   /   {sum(r['v'] for r in group):,} viewers" if full else base_title)
            context.configure(text='All languages and live times. Share is the percentage of all scanned channels in this category.' if full else 'All Languages  ·  All eligible broadcasts. Views are concurrent viewers. The last group includes every stream live for four hours or longer.' if activity else f'All Languages  ·  {len(new):,} of {n:,} channels live under 30 minutes.')
            if full and not group:note(content,d.get('error','No live channels returned in this scan.'));return
            if mode=='Language' and not new:note(content,'No recent starts. Check your minimum live time.');return
            if mode=='Affiliate Status':
                ids=[r['uid'] for r in group if r['uid'] not in profiles]
                if ids:
                    if not all(login):note(content,'Connect to Twitch first.');return
                    note(content,'Checking affiliate and partner status…')
                    if pending_profiles:return
                    pending_profiles=True
                    args=dict(auth(),ids=ids)
                    def complete(out):
                        nonlocal pending_profiles
                        pending_profiles=False
                        if not w.winfo_exists():return
                        if isinstance(out,str):
                            light(False)
                            if active==mode:clear(content);note(content,out)
                            return
                        profiles.update({uid:out.get(uid,'unknown') for uid in ids})
                        if active==mode:show(mode)
                    job(lambda:twitch.scan(args,'profiles'),complete);return
            if activity:
                records=hourly_activity(rows)
                headings=['Live time','Channels','Views','Audience share']
            else:
                counts=Counter();totals=Counter()
                if full:counts.update({'Affiliate':0,'Non-Affiliate':0,'Partner':0})
                for r in group:
                    key=language_name(r['lang']) if mode=='Language' else profiles[r['uid']].title()
                    counts[key]+=1;totals[key]+=r['v']
                records=[(k,c,c/len(group),totals[k]) for k,c in counts.most_common()]
                headings=[mode,'Channels','Share','Viewers']
            grid=frame(content,PANEL,padx=5,pady=6);grid.pack(fill='x',pady=10)
            last=None;descending=False
            def reorder(col=None):
                nonlocal last,descending
                if col is not None:
                    descending=not descending if last==col else True
                    last=col
                    records.sort(key=lambda r:HOURS.index(r[0]) if col==0 and activity else r[col],reverse=descending)
                clear(grid)
                for j,h in enumerate(headings):
                    grid.columnconfigure(j,weight=1)
                    initial=0 if activity else 1
                    arrow=(' ▼' if (descending if last!=None else initial==1) else ' ▲') if j==(last if last!=None else initial) else ''
                    b=button(grid,h+arrow,lambda c=j:reorder(c));b.configure(fg=GREEN,padx=4)
                    b.grid(row=0,column=j,sticky='ew',padx=2)
                for i,(k,c,a,b) in enumerate(records,1):
                    values=[k,f'{c:,}',f'{a:,}',f'{b:.1%}' if b is not None else 'N/A'] if activity else [k,f'{c:,}',f'{a:.1%}',f'{b:,}']
                    for j,value in enumerate(values):
                        label(grid,value,WHITE,10).grid(row=i,column=j,sticky='w' if not j else 'e',padx=8,pady=4)
            reorder()
            if full and counts['Unknown']:
                note(content,'Unknown includes channels for which Twitch returned no account classification. They remain in the totals.')
            if activity:
                note(content,'Audience share = viewers in the time bracket ÷ viewers across all eligible broadcasts. N/A means there are no viewers.')
        for mode in ('Activity','Affiliate Status','Language'):
            buttons[mode]=left(button(controls,mode,lambda key=mode:show(key)))
        show('Activity')

class Chart:
    def __init__(self,parent,kind,owner):
        self.kind=kind
        self.parts=[]
        self.group=group=frame(parent);group.pack(fill='x',pady=(6,0))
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
        sub='Brackets' if self.kind=='views' else pct(len(d['recent']),len(d['activity']))+' <30m'
        self.subtitle.configure(text=sub)
        self.summary=f'Mean  {avg:,.1f}'+self.unit if avg is not None else 'No eligible channels'
        if self.kind=='new':self.summary+='  ·  All Languages'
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

CARD_COLOURS=[(44,75,91),(62,56,100),(36,79,78),(78,54,83),(45,62,100),(81,64,54)]
def shade_card(card):
    f=card.frame
    if not f.winfo_exists() or not f.winfo_ismapped():return
    h=max(1,f.winfo_height())
    start=CARD_COLOURS[card.index%len(CARD_COLOURS)]
    def tint(y):
        fraction=min(1,max(0,y/h))**.85
        return '#%02x%02x%02x'%tuple(round(a+(b-a)*fraction) for a,b in zip(start,(24,27,38)))
    backdrop=card.backdrop
    w=f.winfo_width()
    for i,band in enumerate(card.stripes):
        backdrop.coords(band,0,h*i/64,w,h*(i+1)/64+1)
        backdrop.itemconfigure(band,fill=tint(h*i/64))
    def visit(parent):
        for widget in parent.winfo_children():
            if widget is backdrop or isinstance(widget,tk.Button):continue
            if isinstance(widget,(tk.Label,tk.Frame,tk.Canvas)):
                y=widget.winfo_rooty()-f.winfo_rooty()+widget.winfo_height()/2
                widget.configure(bg=tint(y))
                visit(widget)
    visit(f)
def schedule_shade(card):
    if card.repaint:card.frame.after_cancel(card.repaint)
    def paint():
        card.repaint=None
        shade_card(card)
    card.repaint=card.frame.after_idle(paint)

class CategoryCard:
    def __init__(self,name):
        self.name=name;self.position=None
        self.frame=f=frame(cards,PANEL,padx=13,pady=10)
        self.repaint=None
        self.backdrop=tk.Canvas(f,bg=PANEL,highlightthickness=0,borderwidth=0)
        self.backdrop.place(x=0,y=0,relwidth=1,relheight=1,bordermode='outside')
        self.stripes=[self.backdrop.create_rectangle(0,0,0,0,outline='') for _ in range(64)]
        f.bind('<Configure>',lambda e:schedule_shade(self))
        f.bind('<Map>',lambda e:schedule_shade(self))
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
        for field in ('Median Viewers','Pareto Ratio (80%)'):
            row=frame(body);row.pack(fill='x')
            label(row,field,WHITE,9,True).pack(side='left')
            value=label(row,'',WHITE,9,True);value.pack(side='right');self.fields.append(value)
        self.score=button(body,'',lambda:detail(self.current,'score'))
        self.score.configure(pady=4);self.score.pack(fill='x',pady=4)
        self.activity=Chart(f,'new',self)
        self.stamp=label(f,'',GREY,8);self.stamp.pack(anchor='w',pady=(6,0))
    def switch(self,small):
        if self.current['small']==small:return
        modes[self.name]=small
        self.refresh()
        visible[self.index]=self.current
    def refresh(self):
        small=modes.get(self.name,False)
        if small and self.small is None:
            self.small=metrics(self.raw,minimum,excluded,selected_language,True)
        self.current=d=self.small if small else self.general
        for i,b in enumerate(self.buttons):
            active=bool(i)==small
            b.configure(bg=GREEN if active else INPUT,fg=BG if active else WHITE)
        self.activity.update(d)
        self.stamp.configure(text=dt.datetime.fromtimestamp(d['at'],AWST).strftime('%H:%M:%S AWST')+f"  ·  {d['raw']:,} scanned" if 'at' in d else '')
        if not d['rows']:
            self.body.pack_forget()
            self.stats.configure(text=d.get('error',f"{d['raw']:,} scanned. No channels match these filters."))
            return
        if not self.body.winfo_manager():self.body.pack(fill='x',before=self.activity.group)
        n=d['n'];g=d['gini']
        self.stats.configure(text=f"{n:,} channels  ·  {d['total']:,} viewers")
        self.gini.configure(text='N/A' if g is None else f'{g:.3f}',fg=colour(g))
        self.fields[0].configure(text=format(d['med'],','))
        self.fields[1].configure(text=pct(d['pareto'],n) if d['pareto'] else 'N/A')
        self.score.configure(text=f"Saturation rating     {d['score']:.1f} / 100    ›",fg=colour(d['score']/100))
        for chart in self.charts:chart.update(d)

pool={};pending=None
def schedule(*_):
    global pending
    if pending:root.after_cancel(pending)
    pending=root.after(220,draw)
def draw(*_):
    global visible,cols,minimum,excluded,selected_language,pending
    if pending:root.after_cancel(pending);pending=None
    minimum=int(minutes.get() or 0);excluded=int(top.get() or 0);selected_language=language.get()
    filters=(minimum,excluded,selected_language)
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
        if getattr(card,'index',None)!=i:schedule_shade(card)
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
    args=dict(auth(),names=p['names'])
    for b in busy:b.configure(state='disabled')
    status.set('Connecting to Twitch…')
    def done(out):
        global source,data
        for b in busy:b.configure(state='normal')
        if isinstance(out,str):light(False);status.set(out);return
        data=out;source='Snapshot';profiles.clear();light(any('rows' in d for d in out))
        status.set(f"{len(p['names'])}/{len(p['names'])}  100%  "+('Some categories failed. See their cards.' if any('error' in d for d in out) else 'Scan complete.'))
        draw()
    def progress(index,total,name,fraction):
        percent=int(100*(index-1+fraction)/total)
        mark='~' if 0<fraction<1 else ''
        events.put((status.set,f'{index}/{total} Scanning {name}  {mark}{percent}%'))
    job(lambda:twitch.scan(args,progress=progress),done)
def save_csv():
    if pending:draw()
    path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile='Twitch-Category-Analyzer.csv')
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
def window_state():return placement.save(root)

TOPICS=[
('Reading a scan','Each scan collects public live broadcasts across all languages. Channels are counted once per category. Twitch can miss streams as pages change. Scan times use Perth time (AWST). The scanned count is before filters. Viewer counts are concurrent viewers. They cannot identify organic visits.'),
('Browse & search','Browse pins selected titles alphabetically above the most watched unselected categories, up to 20 rows. Search for consecutive words in title order. The last word can be a prefix. Clear the search to return to the pinned list. Deselect all resets the draft. OK applies changes and Close discards them.'),
('Scan progress','Each category has equal weight. Overall progress = 100 × (finished categories + estimated current fraction) ÷ requested categories. Twitch supplies no total page count. A tilde (~) marks estimates during a category. Completion includes categories that returned errors.'),
('Languages & exclusions','The main language selector filters the current snapshot without rescanning. Sub excludes broadcasts younger than the minutes entered. Top excludes floor(eligible channels × percent ÷ 100) highest-viewed streams. Ties use a stable stream-ID hash. Zero disables either exclusion. Activity Influx always starts with all languages.'),
('General & Smaller Communities','General includes every eligible channel. Smaller Communities selects the lowest-viewed 30% by channel count, rounded up. Sorting always uses General. Each card switches independently. All-language Activity Influx applies the same exclusions and community selection to its own pool.'),
('Channels & viewers','Channels = number of eligible broadcasts. Viewers = sum of their current viewer counts. A channel with zero viewers still counts. All zeroes produce no meaningful Gini or Pareto ratio.'),
('Gini coefficient','Measures audience inequality. Sort viewer counts from largest to smallest. For each rank i starting at 1, multiply its viewers by N + 1 − 2i. Add the products and divide by (N − 1) × total viewers. N is the channel count. Equal positive counts score 0. One channel holding all viewers scores 1. Fewer than two channels or zero total viewers gives N/A.'),
('Viewer distribution','Each segment shows the share of channels with 0, 1–2, 3–5, 6–10 or 11+ viewers. Hover for counts. Click the bar to compare channel share (bracket channels ÷ all channels) and audience share (bracket viewers ÷ all viewers).'),
('Means & arrows','Mean viewers = total viewers ÷ channels. Mean uptime = sum of minutes live ÷ channels in Activity Influx. The arrow marks the bracket containing the mean, or the boundary if that bracket is empty. Segment widths represent channel shares.'),
('Median Viewers','Sort all viewer counts, including zeroes. The middle count is the median. For even samples, average the two middle counts. For 0, 1, 3 and 40 viewers the median is 2.'),
('Pareto Ratio','Add viewer counts from highest to lowest until the sum reaches 80% of the audience. Divide the number of channels needed by the total channel count. If 2 of 10 channels hold 80%, the ratio is 20%. Higher values indicate a broader audience distribution.'),
('Saturation rating','The score is 100 × the weighted mean of four rates. Weights are 40% for zero viewers, 20% for 1–2 viewers, 25% for zero viewers among broadcasts live at least 60 minutes and 15% for starts within 30 minutes. Missing denominators drop out and weights rescale. Each input uses the card language. Click the score for exact contributions. Higher means more saturation under these assumptions, not a probability of discovery.'),
('Activity Influx','All languages are included regardless of the main language. The bar groups broadcast ages in minutes using cutoffs of 15, 30, 60, 120 and 240. The percentage = channels under 30 minutes ÷ all eligible channels. The Activity tab includes all eligible broadcasts. Affiliate Status uses the full category. Language covers recent starts. Broadcast age can include time in other games. Sub of 30 or more excludes all recent starts.'),
('Activity, status & language','Activity groups channels by time live. Exact hour boundaries begin the next group. The final group includes four hours and above. Views sums concurrent viewers. Audience share = bracket viewers ÷ all eligible viewers. N/A means zero total viewers. Affiliate Status uses all channels in the category scan regardless of live time, language, exclusions or community selection. Its share equals channels in the group divided by all scanned channels. Language uses only recent starts. Click a heading for descending order, then again for ascending. Affiliate Status requests Twitch account classifications on demand. Language uses the broadcaster language. Unrecognised codes remain visible.'),
('Zero-viewer sorting','Lowest zero-viewer share sorts by channels currently at zero ÷ eligible channels in General. This snapshot cannot tell how long a stream has had zero viewers.'),
('Export & preferences','CSV exports the active card views using the selected language, with UTC timestamps. Activity Influx is a separate all-language calculation. Recent searches restores up to 10 configurations. Window position, size and settings are saved on exit. Remembered credentials are encrypted for your Windows account.')]
def help_window():
    w=popup('Twitch Category Analyzer • Help','980x690')
    topbar=frame(w,padx=16,pady=14);topbar.pack(fill='x')
    left(label(topbar,'Metric guide',GREEN,15,True))
    query=tk.StringVar()
    button(topbar,'Close',w.destroy).pack(side='right')
    button(topbar,'Clear',lambda:query.set('')).pack(side='right',padx=6)
    left(label(topbar,'Search',GREY))
    field=tk.Entry(topbar,textvariable=query,bg=INPUT,fg=WHITE,insertbackground=WHITE,relief='flat')
    field.pack(fill='x',expand=True,padx=6,ipady=7)
    side=frame(w,PANEL,padx=10,pady=8);side.pack(side='right',fill='y',padx=(8,14),pady=(0,14))
    label(side,'INDEX',GREEN,10,True).pack(anchor='w')
    index=tk.Listbox(side,bg=PANEL,fg=WHITE,width=30,relief='flat',highlightthickness=0,selectbackground=GREEN,selectforeground=BG,activestyle='none',exportselection=False)
    index.pack(fill='both',expand=True)
    area=frame(w);area.pack(fill='both',expand=True,padx=(14,0),pady=(0,14))
    body,cv=scroll(area)
    expanded={0};hits=[];sections={}
    def toggle(i,force=False):
        btn,txt=sections[i]
        if txt.winfo_manager() and not force:
            txt.pack_forget();btn.configure(text='+   '+TOPICS[i][0]);expanded.discard(i)
        else:
            txt.pack(fill='x',padx=12,pady=(6,12));btn.configure(text='-   '+TOPICS[i][0]);expanded.add(i)
    def render(*args):
        words=query.get().casefold().split()
        clear(body);index.delete(0,'end');hits.clear();sections.clear()
        for i,(title,text) in enumerate(TOPICS):
            if not all(word in (title+' '+text).casefold() for word in words):continue
            hits.append(i);index.insert('end',title)
            box=frame(body,PANEL);box.pack(fill='x',pady=3)
            btn=button(box,'+   '+title,lambda j=i:toggle(j));btn.configure(anchor='w',fg=GREEN);btn.pack(fill='x')
            txt=label(box,text,WHITE,10,wraplength=490,justify='left',anchor='w')
            box.bind('<Configure>',lambda e,t=txt:t.configure(wraplength=max(100,e.width-28)))
            sections[i]=(btn,txt)
            if words:
                txt.pack(fill='x',padx=12,pady=(6,12));btn.configure(text='-   '+title)
            elif i in expanded:toggle(i,True)
        if not hits:label(body,'No matches. Try another keyword.',GREY).pack(pady=20)
        cv.yview_moveto(0)
    def jump(e):
        if not index.curselection():return
        i=hits[index.curselection()[0]];toggle(i,True);w.update_idletasks()
        cv.yview_moveto(sections[i][0].master.winfo_y()/max(body.winfo_height(),1))
    index.bind('<<ListboxSelect>>',jump)
    query.trace_add('write',render);render();w.after(100,field.focus_set)

def close():persist();root.after_cancel(root.timer);root.destroy()

if __name__=='__main__':
    root=tk.Tk();root.title('Twitch Category Analyzer  •  '+updater.VERSION);root.configure(bg=BG,padx=16,pady=12)
    root.geometry(f'{min(1240,root.winfo_screenwidth()-60)}x{min(980,root.winfo_screenheight()-90)}')
    root.minsize(min(1040,root.winfo_screenwidth()-36),600);root.option_add('*Font',('Segoe UI',10))
    events=queue.Queue();data=[];visible=[];source='Results';cols=0
    status=tk.StringVar(value='Ready.');caption=tk.StringVar()
    try:login=store.load_login()
    except Exception:login=('','');status.set('Could not unlock saved credentials. Enter them again in Connection.')
    try:prefs=json.loads(store.settings.read_text(encoding='utf8'))
    except (OSError,ValueError):prefs={}
    update_text=tk.StringVar(value='Checking for updates…  '+updater.VERSION)
    history=prefs.get('history',[])
    for item in history:
        item['language']=saved_language(item.get('language'))
        if item.get('sort') not in SORT:item['sort']=SORT[0]
    heading=frame(root);heading.pack(fill='x',pady=(0,10))
    left(label(heading,'Twitch Category Analyzer',GREEN,18,True))
    def header_button(text,callback):
        b=button(heading,text,callback)
        b.configure(width=15,font=('Segoe UI',10,'bold'),padx=5,pady=8,borderwidth=0,highlightthickness=0,activeforeground=BG)
        b.pack(side='right',padx=(7,0))
        return b
    export=header_button('Export CSV',save_csv)
    connect=header_button('Settings',connection)
    header_button('Recent searches',recent)
    panel=frame(root,PANEL,padx=6,pady=6);panel.pack(fill='x')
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
    lang=frame(panel);lang.pack(side='right',padx=5) 
    label(lang,'Language',GREY).pack(anchor='w')
    language=ttk.Combobox(lang,state='readonly',values=LANG,width=24,height=18);language.pack()
    sortbox=frame(panel);sortbox.pack(side='right',padx=5)
    label(sortbox,'Sort by (General)',GREY).pack(anchor='w')
    order=ttk.Combobox(sortbox,state='readonly',values=SORT,width=24);order.pack();order.bind('<<ComboboxSelected>>',draw)
    box=frame(panel);box.pack(side='left',fill='x',expand=True,padx=5)
    label(box,'Categories (max 20)',GREY).pack(anchor='w')
    names=tk.Text(box,height=2,width=18,wrap='none',bg=INPUT,fg=WHITE,insertbackground=WHITE,relief='flat',padx=6,pady=4,undo=True)
    scrollbar=ttk.Scrollbar(box,command=names.yview);scrollbar.pack(side='right',fill='y')
    names.configure(yscrollcommand=scrollbar.set);names.pack(fill='x')
    language.bind('<<ComboboxSelected>>',draw)
    footer=frame(root);footer.pack(side='bottom',fill='x')
    button(footer,'?',help_window).pack(side='right')
    label(footer,'',GREY,textvariable=status,anchor='w').pack(side='left',fill='x',expand=True)
    root.bind('<F1>',lambda e:help_window() if not root.grab_current() else None)
    cards,canvas=scroll(root)
    empty=label(cards,'Choose categories and scan Twitch.',GREY,12)
    canvas.bind('<Configure>',lambda e:draw() if cols!=max(1,min(4,e.width//340)) else None,add='+')
    restore(prefs.get('last',{}));minutes.trace_add('write',schedule);top.trace_add('write',schedule)
    placement.restore(root,prefs.get('window',{}))
    verify()
    def check_updates():
        events.put((update_text.set,updater.status()))
    threading.Thread(target=check_updates,daemon=False).start()
    root.protocol('WM_DELETE_WINDOW',close);pump();root.mainloop()
