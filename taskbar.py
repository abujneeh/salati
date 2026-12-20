"""Non-activating Windows companion windows, driven by PrayerDesk's existing tick."""
import ctypes as c
from ctypes import wintypes as w
import math
import tkinter as tk
import winreg

user=c.WinDLL("user32")
user.FindWindowExW.restype=w.HWND
user.FindWindowExW.argtypes=[w.HWND,w.HWND,w.LPCWSTR,w.LPCWSTR]
user.MonitorFromWindow.restype=w.HANDLE
user.MonitorFromWindow.argtypes=[w.HWND,w.DWORD]
user.GetMonitorInfoW.argtypes=[w.HANDLE,c.c_void_p]
user.GetWindowRect.argtypes=[w.HWND,c.POINTER(w.RECT)]
user.GetForegroundWindow.restype=w.HWND
user.GetParent.restype=w.HWND
user.GetParent.argtypes=[w.HWND]
user.SetWindowPos.argtypes=[w.HWND,w.HWND,c.c_int,c.c_int,c.c_int,c.c_int,w.UINT]

class Monitor(c.Structure):
    _fields_=[("size",w.DWORD),("bounds",w.RECT),("work",w.RECT),("flags",w.DWORD)]

def rect(r):
    return r.left,r.top,r.right,r.bottom

def bounds(hwnd):
    r=w.RECT()
    if user.GetWindowRect(hwnd,c.byref(r)):
        return rect(r)

def covers(r,screen):
    l,t,x,y=screen
    return bool(r and r[0]<=l and r[1]<=t and r[2]>=x and r[3]>=y)

def foreground():
    h=user.GetForegroundWindow()
    name=c.create_unicode_buffer(128)
    user.GetClassNameW(w.HWND(h),name,128)
    if name.value not in ("WorkerW","Progman","Shell_TrayWnd","Shell_SecondaryTrayWnd"):
        return bounds(h)

def bars():
    for cls in ("Shell_TrayWnd","Shell_SecondaryTrayWnd"):
        h=None
        while (h:=user.FindWindowExW(None,h,cls,None)):
            m=Monitor()
            m.size=c.sizeof(m)
            bar=bounds(h)
            if bar and user.GetMonitorInfoW(user.MonitorFromWindow(h,2),c.byref(m)):
                tray=user.FindWindowExW(h,None,"TrayNotifyWnd",None)
                area=bounds(tray) if tray else None
                left=(area[0]+area[2]<bar[0]+bar[2] if area else
                      user.GetWindowLongW(w.HWND(h),-20) & 0x00400000)
                yield h,rect(m.bounds),rect(m.work),bar,bool(left)

def position(work,bar,left,width,height):
    l,t,r,b=work
    x,y,u,v=bar
    if u-x>v-y:
        px=l+5 if left else r-width-5
        py=max(t,v)+4 if y+v<t+b else min(b,y)-height-4
    else:
        px=max(l,u)+4 if x+u<l+r else min(r,x)-width-4
        py=b-height-5
    return max(l,min(px,r-width)),max(t,min(py,b-height))

def palette():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            if winreg.QueryValueEx(k,"SystemUsesLightTheme")[0]:
                return "#f4f6fa","#172231","#097467"
    except OSError:
        pass
    return "#202429","#f5f7fa","#72dfc1"

def caption(name,minutes,ar,remaining):
    if not remaining:
        return name
    h,m=divmod(minutes,60)
    if ar:
        span=f"{h}:{m:02d}" if h else f"{m} د"
        return f"{name}  |  باقي {span}"
    return f"{name}  |  {h}h {m:02d}m left" if h else f"{name}  |  {m} min left"

class Counter:
    def __init__(self,app):
        self.app=app
        self.windows={}
        self.popup=None
        self.key=None

    def dismiss(self):
        if self.popup:
            self.popup.destroy()
            self.popup=None

    def stop(self):
        self.dismiss()
        for win in self.windows.values():
            win.destroy()
        self.windows.clear()
        self.key=None

    def refresh(self):
        self.key=None
        self.tick()

    def tick(self):
        try:
            self.sync()
        except (tk.TclError,OSError,ValueError,KeyError):
            self.stop()

    def sync(self):
        a=self.app
        prefs=a.committed
        if not prefs["counter"] or not a.timings:
            if self.windows:
                self.stop()
            return
        now=a.now_for_location()
        ar=a.language.get()=="ar"
        key=(now.date(),now.hour,now.minute,now.fold,ar,tuple(a.timings.items()),id(a.tomorrow),prefs["remaining"])
        if key!=self.key:
            if self.popup and (not self.key or key[0]!=self.key[0] or key[4:6]!=self.key[4:6]):
                self.dismiss()
            item=a.next_prayer()
            if not item:
                self.stop()
                return
            code,name,target=item
            mins=max(1,math.ceil((target.timestamp()-now.timestamp())/60))
            self.text=caption(name,mins,ar,prefs["remaining"])
            self.key=key
        front=foreground() if prefs["hide_full"] else None
        colors=palette()
        active=set()
        for info in bars():
            h,screen,work,bar,left=info
            if covers(front,screen):
                continue
            active.add(h)
            if h not in self.windows:
                win=tk.Toplevel(a.root)
                win.withdraw()
                win.overrideredirect(True)
                win.attributes("-toolwindow",True)
                win.attributes("-topmost",True)
                win.label=tk.Label(win,font=("Segoe UI",10,"bold"),padx=11,pady=4,cursor="hand2")
                win.label.pack(fill="both",expand=True)
                win.label.bind("<Button-1>",lambda e,k=h:self.show(k))
                win.last=None
                self.windows[h]=win
            win=self.windows[h]
            state=(info,colors,self.text)
            if win.last!=state:
                if win.last and win.last[:2]!=state[:2]:
                    self.dismiss()
                win.label.configure(text="☾  "+self.text,bg=colors[0],fg=colors[1],
                                    highlightthickness=1,highlightbackground=colors[2])
                self.place(win,info)
                win.last=state
        for h in set(self.windows)-active:
            self.dismiss()
            self.windows.pop(h).destroy()

    def place(self,win,info):
        win.update_idletasks()
        width,height=win.winfo_reqwidth(),win.winfo_reqheight()
        x,y=position(*info[2:],width,height)
        win.geometry(f"{width}x{height}+{x}+{y}")
        if win.state()=="withdrawn":
            if hasattr(win,"label"):
                handle=w.HWND(user.GetParent(win.winfo_id()))
                style=user.GetWindowLongW(handle,-20)
                user.SetWindowLongW(handle,-20,style | 0x08000000)
            win.deiconify()
        win.update_idletasks()
        hwnd=user.GetParent(win.winfo_id())
        user.SetWindowPos(hwnd,-1,x,y,width,height,0x10)

    def show(self,h):
        if self.popup:
            self.dismiss()
            return
        if h not in self.windows:
            return
        a=self.app
        info,(bg,fg,accent),_=self.windows[h].last
        p=self.popup=tk.Toplevel(a.root,bg=bg,highlightthickness=1,highlightbackground=accent)
        p.withdraw()
        p.overrideredirect(True)
        p.attributes("-topmost",True)
        ar=a.language.get()=="ar"
        tk.Label(p,text="مواقيت اليوم" if ar else "Today's prayers",bg=bg,fg=accent,
                 font=("Segoe UI",11,"bold"),pady=8).grid(row=0,column=0,columnspan=2)
        for i,(name,clock) in enumerate(a.counter_rows(),1):
            for col,value in enumerate((clock,name) if ar else (name,clock)):
                tk.Label(p,text=value,bg=bg,fg=fg,font=("Segoe UI",10),padx=16,pady=5).grid(row=i,column=col,sticky="e" if col else "w")
        p.bind("<Escape>",lambda e:self.dismiss())
        p.bind("<Button-1>",lambda e:self.dismiss())
        self.place(p,info)
        p.focus_force()
        p.bind("<FocusOut>",lambda e:self.dismiss() if self.popup is p else None)

