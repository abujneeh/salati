import ctypes as c, subprocess, sys, time, tkinter as tk, platform
from ctypes import wintypes as w
from PIL import ImageGrab
u=c.WinDLL("user32",use_last_error=True); u.SetProcessDPIAware()
for f in ("FindWindowW","GetParent","GetForegroundWindow","SetParent","GetAncestor"): getattr(u,f).restype=w.HWND
u.GetParent.argtypes=[w.HWND]; u.SetParent.argtypes=[w.HWND,w.HWND]
u.SetWindowPos.argtypes=[w.HWND,w.HWND]+[c.c_int]*4+[w.UINT]
u.SetWindowLongPtrW.argtypes=[w.HWND,c.c_int,c.c_ssize_t]; u.SetWindowLongPtrW.restype=c.c_ssize_t
u.GetWindowLongPtrW.argtypes=[w.HWND,c.c_int]; u.GetWindowLongPtrW.restype=c.c_ssize_t
u.GetWindowBand.argtypes=[w.HWND,c.POINTER(w.DWORD)]
u.SetLayeredWindowAttributes.argtypes=[w.HWND,w.DWORD,w.BYTE,w.DWORD]
def band(h):
    d=w.DWORD(); return d.value if u.GetWindowBand(h,c.byref(d)) else None
print(platform.platform(),flush=True)
GAME='''
import ctypes,tkinter as tk
ctypes.windll.user32.SetProcessDPIAware()
r=tk.Tk();r.configure(bg="#203040");r.overrideredirect(True)
r.geometry(f"{r.winfo_screenwidth()}x{r.winfo_screenheight()}+0+0");r.update()
u=ctypes.windll.user32;u.keybd_event(18,0,0,0);u.keybd_event(18,0,2,0)
u.SetForegroundWindow(u.GetParent(r.winfo_id()));r.after(60000,r.destroy);r.mainloop()
'''
root=tk.Tk(); root.withdraw()
tray=u.FindWindowW("Shell_TrayWnd",None); R=w.RECT(); u.GetWindowRect(w.HWND(tray),c.byref(R)); bar=(R.left,R.top,R.right,R.bottom); print("bar",bar)
wins={}
def make(name,color,i):
    t=tk.Toplevel(root,bg=color); t.withdraw(); t.overrideredirect(True); t.attributes("-topmost",True)
    x,y=bar[2]-330+i*45 if 0 else bar[0]+20+i*45,bar[1]+10
    t.geometry(f"40x24+{x}+{y}"); t.update_idletasks()
    wins[name]=(t,color,(x,y),u.GetParent(t.winfo_id())); return t,wins[name][3],x,y
def pump(s):
    e=time.monotonic()+s
    while time.monotonic()<e: root.update(); time.sleep(.02)
t,h,x,y=make("plain","#ff0000",0); t.deiconify()
t,h,x,y=make("owner","#00ff00",1); u.SetWindowLongPtrW(h,-8,tray); t.deiconify(); u.SetWindowPos(h,-1,0,0,0,0,0x13)
for i,(name,color,layer) in enumerate([("child","#0000ff",0),("child-layered","#ff00ff",1)],2):
    t,h,x,y=make(name,color,i); t.deiconify(); root.update()
    s=u.GetWindowLongPtrW(h,-16); u.SetWindowLongPtrW(h,-16,(s&~0x80000000)|0x40000000)
    if layer:
        u.SetWindowLongPtrW(h,-20,u.GetWindowLongPtrW(h,-20)|0x80000); u.SetLayeredWindowAttributes(h,0,255,2)
    print(name,"SetParent",u.SetParent(h,tray),c.get_last_error()); u.SetWindowPos(h,0,x-bar[0],y-bar[1],40,24,0x50)
t,h,x,y=make("tool-owner","#ffff00",4); t.attributes("-toolwindow",True); root.update_idletasks(); h=u.GetParent(t.winfo_id()); u.SetWindowLongPtrW(h,-8,tray); t.deiconify()
def state(step):
    im=ImageGrab.grab(all_screens=True); im2=ImageGrab.grab(include_layered_windows=True)
    n=c.create_unicode_buffer(99); u.GetClassNameW(w.HWND(u.GetForegroundWindow()),n,99)
    print("==",step,"front",n.value,"tray band",band(tray),"topmost",bool(u.GetWindowLongPtrW(tray,-20)&8))
    for name,(t,color,(x,y),h) in wins.items():
        want=tuple(int(color[i:i+2],16) for i in (1,3,5)); p=(x+20,y+12)
        print("  ",name,"SEEN" if im2.getpixel(p)[:3]==want else "hidden",im.getpixel(p)[:3],"band",band(h),flush=True)
def key(k): u.keybd_event(k,0,0,0); u.keybd_event(k,0,2,0)
def up():
    for n,(t,_,_,h) in wins.items(): u.SetWindowPos(h,0 if "child" in n else -1,0,0,0,0,0x13)
pump(2); state("desktop"); key(0x5B); pump(2); state("start"); up(); pump(.5); state("start, raised again"); key(0x1B); pump(1.5)
g=subprocess.Popen([sys.executable,"-c",GAME]); pump(4); state("game"); key(0x5B); pump(2); state("game+start"); up(); pump(.5); state("game+start raised"); key(0x1B); pump(2); state("game again"); g.terminate(); pump(1.5); state("end")
