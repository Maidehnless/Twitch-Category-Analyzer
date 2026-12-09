"""Preserve signed virtual desktop coordinates, including monitors left of primary."""
import os,re
if os.name=='nt':
    import ctypes as c
    from ctypes import wintypes as wt
    user=c.WinDLL('user32',use_last_error=True)
    class Info(c.Structure):
        _fields_=[('size',wt.DWORD),('bounds',wt.RECT),('work',wt.RECT),('flags',wt.DWORD),('name',wt.WCHAR*32)]
    Callback=c.WINFUNCTYPE(wt.BOOL,wt.HANDLE,wt.HDC,c.POINTER(wt.RECT),wt.LPARAM)
    user.GetAncestor.argtypes=[wt.HWND,wt.UINT];user.GetAncestor.restype=wt.HWND
    user.GetWindowRect.argtypes=[wt.HWND,c.POINTER(wt.RECT)]
    user.GetMonitorInfoW.argtypes=[wt.HANDLE,c.POINTER(Info)]
    user.EnumDisplayMonitors.argtypes=[wt.HDC,c.POINTER(wt.RECT),Callback,wt.LPARAM]
    user.SetWindowPos.argtypes=[wt.HWND,wt.HWND,c.c_int,c.c_int,c.c_int,c.c_int,wt.UINT]
    def handle(w):return user.GetAncestor(w.winfo_id(),2) or w.winfo_id()

def screens(w):
    result=[]
    if os.name=='nt':
        @Callback
        def visit(m,dc,rect,param):
            info=Info();info.size=c.sizeof(info)
            if user.GetMonitorInfoW(m,c.byref(info)):
                a=info.work
                result.append((info.name,a.left,a.top,a.right,a.bottom,bool(info.flags&1)))
            return True
        user.EnumDisplayMonitors(None,None,visit,0)
    return result or [('primary',0,0,w.winfo_screenwidth(),w.winfo_screenheight(),True)]

def rect(w):
    if os.name=='nt':
        r=wt.RECT()
        if user.GetWindowRect(handle(w),c.byref(r)):return (r.left,r.top,r.right-r.left,r.bottom-r.top)
    return w.winfo_x(),w.winfo_y(),w.winfo_width(),w.winfo_height()

def monitor(displays,box):
    x,y,width,height=box
    def area(s):
        _,l,t,r,b,primary=s
        return (max(0,min(x+width,r)-max(x,l))*max(0,min(y+height,b)-max(y,t)),primary)
    return max(displays,key=area)

def fit(s,x,y,width,height):
    _,l,t,r,b,_=s
    width=min(width,r-l);height=min(height,b-t)
    return max(l,min(x,r-width)),max(t,min(y,b-height)),width,height

def place(w,box):
    x,y,width,height=box
    if os.name=='nt':
        user.SetWindowPos(handle(w),None,x,y,width,height,0x14)
    else:w.geometry(f'{width}x{height}+{x}+{y}')

def popup_box(parent,width,height):
    x,y,pw,ph=rect(parent)
    s=monitor(screens(parent),(x,y,pw,ph))
    return fit(s,x+(pw-width)//2,y+(ph-height)//2,width,height)

def save(w):
    if w.state()=='iconic':return w.saved
    zoom=w.state()=='zoomed'
    box=rect(w);s=monitor(screens(w),box)
    x,y,width,height=w.normal_box if zoom else box
    if zoom and monitor(screens(w),w.normal_box)[0]!=s[0]:
        x=s[1]+40;y=s[2]+40
    return dict(device=s[0],offset=[x-s[1],y-s[2],width,height],maximized=zoom)

def target(state,displays):
    if 'offset' in state:
        s=next((m for m in displays if m[0]==state.get('device')),None)
        if not s:s=next((m for m in displays if m[-1]),displays[0])
        x,y,width,height=state['offset'];x+=s[1];y+=s[2]
    else:
        match=re.fullmatch(r'(\d+)x(\d+)\+?(-?\d+)\+?(-?\d+)',state.get('position',''))
        if not match:return None
        width,height,x,y=map(int,match.groups())
        s=monitor(displays,(x,y,width,height))
    return fit(s,x,y,max(600,width),max(450,height))

def restore(w,state):
    w.saved=state
    w.update_idletasks()
    try:box=target(state,screens(w))
    except (TypeError,ValueError,KeyError):box=None
    if box:place(w,box)
    w.update_idletasks()
    w.normal_box=box or rect(w)
    if state.get('maximized') and os.name=='nt':w.state('zoomed')
    def track(e):
        if e.widget!=w or w.state()=='iconic':return
        if w.state()=='normal' and w.winfo_width()>200:w.normal_box=rect(w)
        if w.state()=='zoomed':w.saved=dict(w.saved,maximized=True)
        else:w.saved=dict(w.saved,maximized=False)
    w.bind('<Configure>',track,add='+')
    def minimise(e):
        if e.widget==w and w.state()=='iconic':
            x,y,width,height=w.normal_box
            s=monitor(screens(w),w.normal_box)
            w.saved.update(device=s[0],offset=[x-s[1],y-s[2],width,height])
    w.bind('<Unmap>',minimise,add='+')
