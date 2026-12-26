"""Compact, movable desktop schedule. No always-on-top or input grabs."""
import math
import sys
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageDraw, ImageTk

DEFAULTS=dict(widget_enabled=False,widget_wide=False,widget_size=100,
              widget_position=None)

def screens(root):
    if sys.platform=="win32":
        import ctypes as c
        from ctypes import wintypes as w
        from taskbar import Monitor,user
        areas=[]
        @c.WINFUNCTYPE(w.BOOL,w.HANDLE,w.HDC,c.POINTER(w.RECT),w.LPARAM)
        def visit(h,dc,rect,param):
            m=Monitor()
            m.size=c.sizeof(m)
            if user.GetMonitorInfoW(h,c.byref(m)):
                r=m.work
                areas.insert(0 if m.flags & 1 else len(areas),
                             (r.left,r.top,r.right,r.bottom))
            return True
        user.EnumDisplayMonitors(None,None,visit,0)
        if areas:
            return areas
    elif sys.platform.startswith("linux"):
        try:
            from panel_unix import screen
            x=screen()
            primary=x.monitor()
            return [x.work()]+[(m.x,m.y,m.x+m.width_in_pixels,m.y+m.height_in_pixels)
                for m in x.root.xrandr_get_monitors().monitors if (m.x,m.y)!=primary[:2]]
        except Exception:
            pass
    return [(0,0,root.winfo_screenwidth(),root.winfo_screenheight())]

def fit(pos,w,h,areas):
    if not pos:
        l,t,r,b=areas[0]
        pos=(r-w-24,t+32)
    x,y=pos
    def overlap(area):
        l,t,r,b=area
        return max(0,min(x+w,r)-max(x,l))*max(0,min(y+h,b)-max(y,t))
    l,t,r,b=max(areas,key=overlap)
    return max(l,min(x,r-w)),max(t,min(y,b-h))

class Settings:
    def __init__(self,a,parent):
        self.a=a
        panel=a._settings_card(parent,"widget","بطاقة سطح المكتب","Desktop widget")
        colors=a.colors
        bg=colors["panel2"]
        self.labels=[]
        def label(parent,ar,en):
            obj=tk.Label(parent,bg=bg,fg=colors["text"],font=a._font(10))
            self.labels.append((obj,ar,en))
            return obj
        self.enabled=tk.BooleanVar(value=a.settings["widget_enabled"])
        check=tk.Checkbutton(panel,variable=self.enabled,bg=bg,fg=colors["text"],
            selectcolor=colors["panel"],activebackground=bg,activeforeground=colors["accent"],
            command=lambda:self.change(widget_enabled=self.enabled.get()),font=a._font(11,True),cursor="hand2")
        check.pack(fill="x",padx=16,pady=6)
        self.labels.append((check,"إظهار البطاقة على سطح المكتب","Show desktop widget"))
        row=tk.Frame(panel,bg=bg)
        row.pack(fill="x",padx=18,pady=5)
        label(row,"الاتجاه","Layout").pack(side="right",padx=6)
        self.layout=ttk.Combobox(row,state="readonly",style="Prayer.TCombobox",width=14)
        self.layout.pack(side="left",fill="x",expand=True)
        self.layout.bind("<<ComboboxSelected>>",lambda e:self.change(widget_wide=bool(self.layout.current())))
        self.layout.bind("<MouseWheel>",a._settings_wheel)
        self.sliders={}
        for key,ar,en,lo,hi in [('widget_size','الحجم','Size',80,150)]:
            row=tk.Frame(panel,bg=bg)
            row.pack(fill="x",padx=18,pady=6)
            label(row,ar,en).pack(side="right",padx=6)
            value=tk.Label(row,bg=bg,fg=colors["accent"],font=a._font(10,True),width=6)
            value.pack(side="left")
            slider=ttk.Scale(row,from_=lo,to=hi,value=a.settings[key],
                command=lambda n,k=key:self.slide(k,round(float(n))))
            slider.pack(fill="x",expand=True,padx=6)
            slider.bind("<MouseWheel>",a._settings_wheel)
            slider.bind("<ButtonRelease-1>",lambda e,k=key:self.commit(k))
            slider.bind("<KeyRelease>",lambda e,k=key:self.commit(k))
            self.sliders[key]=slider,value
            value.config(text=str(a.settings[key])+"%")
        reset=tk.Button(panel,bg=colors["panel"],fg=colors["accent"],relief="flat",cursor="hand2",
                        font=a._font(10,True),command=lambda:self.change(widget_position=None))
        reset.pack(fill="x",padx=18,pady=6,ipady=4)
        self.labels.append((reset,"إعادة البطاقة لمكانها الأصلي","Reset position"))
        label(panel,"تظهر على سطح المكتب فقط. اسحبها لتغيير مكانها.","Desktop only. Drag to move.").pack(fill="x",padx=18,pady=8)

    def translate(self,ar):
        for obj,right,left in self.labels:
            obj.config(text=right if ar else left,anchor="e" if ar else "w")
        self.layout.config(values=("بالطول","بالعرض") if ar else ("Vertical","Horizontal"))
        self.layout.current(int(self.a.settings["widget_wide"]))

    def slide(self,key,n):
        self.sliders[key][1].config(text=f"{n}%")
        self.a.settings[key]=n
        self.a.widget.refresh()

    def commit(self,key):
        self.change(**{key:round(self.sliders[key][0].get())})

    def change(self,**changes):
        try:
            self.a.persist_fields(**changes)
        except OSError as error:
            self.a.settings.update({k:self.a.committed[k] for k in changes})
            self.enabled.set(self.a.settings['widget_enabled'])
            self.translate(self.a.language.get()=="ar")
            for key,(slider,_) in self.sliders.items():
                slider.set(self.a.settings[key])
            messagebox.showerror(self.a.root.title(),str(error))
        self.a.widget.refresh(reposition=True)

def desktop_host():
    from taskbar import user
    for cls in ("Progman","WorkerW"):
        host=None
        while (host:=user.FindWindowExW(None,host,cls,None)):
            if user.FindWindowExW(host,None,"SHELLDLL_DefView",None):
                return host
    return None


def dock(win,host):
    import ctypes as c
    from ctypes import wintypes as wt
    from taskbar import user
    hwnd=wt.HWND(user.GetParent(win.winfo_id()))
    user.SetParent.argtypes=[wt.HWND,wt.HWND]
    user.SetParent.restype=wt.HWND
    style=user.GetWindowLongW(hwnd,-16)
    user.SetWindowLongW(hwnd,-16,(style & 0x7fffffff)|0x40000000)
    user.SetWindowLongW(hwnd,-20,user.GetWindowLongW(hwnd,-20)|0x08000000)
    user.SetParent(hwnd,host)
    if user.GetParent(hwnd)!=host:
        return False
    # Explorer uses WS_EX_NOREDIRECTIONBITMAP. Give this child its own
    # composited drawing surface, always fully opaque.
    user.SetWindowLongW(hwnd,-20,user.GetWindowLongW(hwnd,-20)|0x80000)
    return bool(user.SetLayeredWindowAttributes(hwnd,0,255,2))


class Widget:
    def __init__(self,a):
        self.a=a
        self.win=None
        self.drag=None
        self.key=None

    def stop(self):
        if self.win and self.win.winfo_exists():
            self.win.destroy()
        self.win=self.key=self.drag=None

    def move(self,x,y):
        self.xy=x,y
        if sys.platform=="win32":
            from taskbar import user
            from ctypes import byref,wintypes as wt
            # A mirrored Explorer desktop measures child positions from the right.
            point=wt.RECT(x,y,x+self.size[0],y+self.size[1])
            user.MapWindowPoints(None,wt.HWND(self.host),byref(point),2)
            user.SetWindowPos(user.GetParent(self.win.winfo_id()),0,point.left,point.top,*self.size,0x10)
        else:
            self.win.geometry(f"+{x}+{y}")

    def start(self,e):
        self.areas=screens(self.win)
        self.drag=e.x_root-self.xy[0],e.y_root-self.xy[1]

    def motion(self,e):
        if self.drag:
            # Follow the pointer across monitors, constraining the entire card
            # to the destination work area even before the mouse is released.
            x,y=e.x_root,e.y_root
            area=next((a for a in self.areas if a[0]<=x<a[2] and a[1]<=y<a[3]),None)
            if area is None:
                def distance(a):
                    return max(a[0]-x,0,x-a[2])**2+max(a[1]-y,0,y-a[3])**2
                area=min(self.areas,key=distance)
            self.move(*fit((x-self.drag[0],y-self.drag[1]),*self.size,[area]))

    def drop(self,e):
        if self.drag:
            self.motion(e)
            self.drag=None
            self.a.widget_controls.change(widget_position=list(fit(self.xy,*self.size,screens(self.win))))

    def refresh(self,reposition=False):
        a=self.a
        s=a.settings
        if not s["widget_enabled"]:
            self.stop()
            return
        if self.drag:
            return
        if sys.platform=="win32":
            host=desktop_host()
            if host!=getattr(self,"host",None):
                self.stop()
            self.host=host
            if not host:
                return
        item=a.next_prayer() if a.timings else None
        now=a.now_for_location()
        mins=max(0,math.ceil((item[2].timestamp()-now.timestamp())/60)) if item else 0
        rows=a.counter_rows() if item else []
        ar=a.language.get()=="ar"
        wide=s["widget_wide"]
        scale=s["widget_size"]/100
        key=(wide,scale,s["widget_position"],ar,rows,item,mins,a.loading)
        if self.win is None or not self.win.winfo_exists():
            self.key=None
            self.win=w=tk.Toplevel(a.root,bg="#102332")
            w.withdraw()
            if sys.platform.startswith("linux"):
                w.attributes("-type","desktop")
                w.focusmodel("passive")
            else:
                w.overrideredirect(True)
            if sys.platform=="win32":
                w.attributes("-toolwindow",True)
            self.cv=cv=tk.Canvas(w,highlightthickness=0,bd=0,bg="#102332",cursor="fleur")
            cv.pack(fill="both",expand=True)
            cv.bind("<ButtonPress-1>",self.start)
            cv.bind("<B1-Motion>",self.motion)
            cv.bind("<ButtonRelease-1>",self.drop)
        w=self.win
        if key!=self.key or reposition:
            width,height=(366,152) if wide else (212,262)
            W,H=self.size=round(width*scale),round(height*scale)
            x,y=fit(s["widget_position"],W,H,screens(w))
            layout_changed=self.key is None or key[:3]!=self.key[:3] or self.xy!=(x,y)
            if layout_changed:
                w.geometry(f"{W}x{H}+{x}+{y}")
            if key!=self.key:
                self.draw(width,height,scale,wide,ar,item,mins,rows)
            w.update_idletasks()
            if w.state()=="withdrawn":
                if sys.platform=="win32" and not dock(w,self.host):
                    self.stop()
                    return
                w.deiconify()
            w.update_idletasks()
            self.move(x,y)
            if sys.platform=="win32":
                from taskbar import user,rounded_window
                rounded_window(user.GetParent(w.winfo_id()),W,H,round(18*scale))
            else:
                from ui_compat import round_corners
                round_corners(w,W,H,round(18*scale))
            self.key=key
    def draw(self,width,height,scale,wide,ar,item,mins,rows):
        cv=self.cv
        cv.delete("all")
        image=Image.new("RGB",(width*2,height*2),"#102332")
        d=ImageDraw.Draw(image)
        d.rounded_rectangle((0,0,width*2-1,height*2-1),36,outline="#36505c",width=2)
        bottom=76 if wide else 82
        band=Image.new("RGB",((width-24)*2,(bottom-12)*2))
        paint=ImageDraw.Draw(band)
        for i in range(band.width):
            f=i/band.width
            paint.line((i,0,i,band.height),fill=(int(44-25*f),int(75+9*f),int(109-22*f)))
        mask=Image.new("L",band.size)
        ImageDraw.Draw(mask).rounded_rectangle((0,0,band.width-1,band.height-1),24,fill=255)
        image.paste(band,(24,24),mask)
        cx=width
        d.ellipse((cx-11,76,cx+11,100),fill="#b5f6ed")
        d.ellipse((cx-4,72,cx+14,96),fill="#204f61")
        def text(x,y,value,size,anchor="center",color="#f6fbff",bold=False):
            cv.create_text(round(x*scale),round(y*scale),text=value,anchor=anchor,
                font=("Segoe UI",-round(size*scale),"bold" if bold else "normal"),fill=color)
        mint="#91f5de"
        right=width-24
        x1,x2=(right,24) if ar else (24,right)
        a1,a2=("e","w") if ar else ("w","e")
        text(x1,30,"الصلاة القادمة" if ar else "Next prayer",12,a1,mint)
        text(x2,30,"الوقت المتبقي" if ar else "Time left",12,a2,mint)
        nums=lambda val:val.translate(str.maketrans("0123456789","٠١٢٣٤٥٦٧٨٩")) if ar else val
        text(x1,55,item[1] if item else "—",19,a1,bold=True)
        text(x2,55,nums(f"{mins//60:02}:{mins%60:02}") if item else "--:--",19,a2,bold=True)
        if not rows:
            from counter_view import pending_caption
            text(width/2,(height+bottom)/2,pending_caption(self.a),14)
        for i,(code,name,clock) in enumerate(rows):
            active=code==item[0]
            color=mint if active else "#f6fbff"
            if wide:
                x=12+(4-i if ar else i)*68.4
                box=x,84,x+68,140
                text(x+34,99,name,14,color=color,bold=True)
                text(x+34,123,nums(clock),12,color=color)
            else:
                top=90+i*32
                box=12,top,200,top+31
                text(x1,top+15,name,14,a1,color,True)
                text(x2,top+15,nums(clock),14,a2,color)
            if active:
                d.rounded_rectangle(tuple(round(v*2) for v in box),16,fill="#163c46")
        self.photo=ImageTk.PhotoImage(image.resize(self.size,Image.Resampling.LANCZOS),master=cv)
        cv.tag_lower(cv.create_image(0,0,anchor="nw",image=self.photo))
