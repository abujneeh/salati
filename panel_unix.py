"""Prayer counter: a desktop pill on Linux and menu bar text on macOS."""
import sys
import tkinter as tk
from functools import lru_cache

from counter_view import draw_list, upcoming

COLORS=("#202429","#f5f7fa","#72dfc1")


class X11:
    def __init__(self):
        from Xlib import X, display
        self.X=X
        self.d=display.Display()
        self.root=self.d.screen().root

    def prop(self,window,name):
        try:
            found=window.get_full_property(self.d.intern_atom(name),self.X.AnyPropertyType)
            return list(found.value) if found else []
        except Exception:
            return []

    def monitor(self):
        """Primary monitor as left, top, right, bottom."""
        try:
            monitors=self.root.xrandr_get_monitors().monitors
            m=next((m for m in monitors if m.primary),monitors[0])
            return m.x,m.y,m.x+m.width_in_pixels,m.y+m.height_in_pixels
        except Exception:
            g=self.root.get_geometry()
            return 0,0,g.width,g.height

    def work(self):
        """The primary monitor without panels."""
        l,t,r,b=screen=self.monitor()
        g=self.root.get_geometry()
        for ident in self.prop(self.root,"_NET_CLIENT_LIST"):
            window=self.d.create_resource_object("window",ident)
            strut=self.prop(window,"_NET_WM_STRUT_PARTIAL")
            if len(strut)<12:
                continue
            if strut[3] and strut[10]<screen[2] and strut[11]>=screen[0]:
                b=min(b,max(t+1,g.height-strut[3]))
            if strut[2] and strut[8]<screen[2] and strut[9]>=screen[0]:
                t=max(t,strut[2])
            if strut[1] and strut[6]<screen[3] and strut[7]>=screen[1] and screen[2]==g.width:
                r=min(r,g.width-strut[1])
        area=self.prop(self.root,"_NET_WORKAREA")
        if len(area)>=4 and (screen[2]-screen[0],screen[3]-screen[1])==(g.width,g.height):
            x,y,w,h=area[:4]
            if w>100 and h>100:
                l,t,r,b=max(l,x),max(t,y),min(r,x+w),min(b,y+h)
        return l,t,r,b

    def box(self,window):
        """Window bounds on the root window, or None when it is gone."""
        try:
            g=window.get_geometry()
            at=window.translate_coords(self.root,0,0)
        except Exception:
            return None
        return -at.x,-at.y,-at.x+g.width,-at.y+g.height

    def kind(self,ident):
        """"full", "panel" or "window" on the counter's monitor; None elsewhere."""
        window=self.d.create_resource_object("window",ident)
        found=self.box(window)
        l,t,r,b=self.monitor()
        if not found or not (found[0]<r and found[2]>l and found[1]<b and found[3]>t):
            return None
        states=self.prop(window,"_NET_WM_STATE")
        if self.d.intern_atom("_NET_WM_STATE_HIDDEN") in states:
            return None
        types=self.prop(window,"_NET_WM_WINDOW_TYPE")
        if self.d.intern_atom("_NET_WM_WINDOW_TYPE_DESKTOP") in types:
            return None
        if self.d.intern_atom("_NET_WM_WINDOW_TYPE_DOCK") in types:
            return "panel"
        filled=found[0]<=l and found[1]<=t and found[2]>=r and found[3]>=b
        return "full" if filled or self.d.intern_atom("_NET_WM_STATE_FULLSCREEN") in states else "window"

    def any_full_screen(self):
        return any(self.kind(ident)=="full" for ident in self.prop(self.root,"_NET_CLIENT_LIST_STACKING"))

    def full_screen(self):
        """True while a full-screen window hides the panel on the counter's monitor.

        Opening the start menu or raising the panel over a game brings the counter back;
        working on another monitor does not put it over the game.
        """
        active=(self.prop(self.root,"_NET_ACTIVE_WINDOW") or [0])[0]
        if not active or self.kind(active) in ("window","panel"):
            return False
        desktop=self.prop(self.root,"_NET_CURRENT_DESKTOP")
        for ident in reversed(self.prop(self.root,"_NET_CLIENT_LIST_STACKING")):
            place=self.prop(self.d.create_resource_object("window",ident),"_NET_WM_DESKTOP")
            if desktop and place and place[0] not in (desktop[0],0xFFFFFFFF):
                continue
            kind=self.kind(ident)
            if kind=="panel":
                return False
            if kind=="full":
                return True
        return self.kind(active)=="full"

    def has_tray(self):
        atom=self.d.intern_atom(f"_NET_SYSTEM_TRAY_S{self.d.get_default_screen()}")
        return bool(self.d.get_selection_owner(atom))

    def shape(self,ident,width,height,radius):
        from Xlib.ext import shape
        rows=[]
        for y in range(height):
            edge=max(radius-y-.5,y+.5-(height-radius),0)
            inset=round(radius-max(0,radius*radius-edge*edge)**.5)
            rows.append((inset,y,width-2*inset,1))
        window=self.d.create_resource_object("window",ident)
        while (parent:=window.query_tree().parent) and parent!=self.root:
            window=parent
        window.shape_rectangles(shape.SO.Set,shape.SK.Bounding,0,0,0,rows)
        self.d.sync()


@lru_cache(maxsize=1)
def screen():
    return X11()


def place(work,width,height,margin=8):
    """Bottom right, clear of any panel."""
    l,t,r,b=work
    return max(l,r-width-margin),max(t,b-height-margin)


class LinuxCounter:
    def __init__(self,app):
        self.app=app
        self.window=self.popup=self.waiting=None
        self.text=self.key=self.next_code=None

    def refresh(self):
        self.key=None
        self.tick()

    def tick(self):
        try:
            self.sync()
        except Exception:
            self.stop()

    def rest(self):
        if self.waiting:
            self.app.root.after_cancel(self.waiting)
            self.waiting=None

    def check_again(self):
        """While a full-screen window is open, come and go with the panel or start menu."""
        self.waiting=None
        try:
            hidden=screen().full_screen()
        except Exception:
            hidden=False
        if hidden==bool(self.window):
            self.tick()
        elif not self.waiting:
            self.waiting=self.app.root.after(60,self.check_again)

    def stop(self):
        self.rest()
        self.dismiss()
        if self.window:
            self.window.destroy()
        self.window=self.key=None

    def dismiss(self):
        if self.popup:
            popup,self.popup=self.popup,None
            popup.destroy()
            self.paint()

    def sync(self):
        from ui_compat import round_corners
        prefs=self.app.committed
        found=upcoming(self.app) if prefs["counter"] else None
        if prefs["counter"] and not self.app.timings:
            from counter_view import pending_caption
            found=None,pending_caption(self.app)
        if not found:
            self.stop()
            return
        if prefs["hide_full"] and screen().full_screen():
            self.stop()
            self.waiting=self.app.root.after(60,self.check_again)
            return
        self.rest()
        if prefs["hide_full"] and screen().any_full_screen():
            self.waiting=self.app.root.after(60,self.check_again)
        code,self.text=found
        if self.popup and code!=self.next_code:
            self.dismiss()
        self.next_code=code
        if not self.window:
            win=self.window=tk.Toplevel(self.app.root,class_="SalatiCounter")
            win.withdraw()
            win.overrideredirect(True)
            win.attributes("-topmost",True)
            win.label=tk.Label(win,font=("Segoe UI",11,"bold"),padx=14,pady=5,cursor="hand2",bg=COLORS[0],fg=COLORS[1])
            win.label.pack(fill="both",expand=True)
            win.label.bind("<Button-1>",lambda e:self.show())
            win.bind("<Button-1>",lambda e:self.show() if e.widget is self.window else None)
            win.label.bind("<Enter>",lambda e:self.paint(True))
            win.label.bind("<Leave>",lambda e:self.paint())
        win=self.window
        work=screen().work()
        key=self.text,work
        if key!=self.key:
            win.label.configure(text=self.text)
            win.update_idletasks()
            w,h=win.label.winfo_reqwidth(),win.label.winfo_reqheight()
            x,y=place(work,w,h)
            win.geometry(f"{w}x{h}+{x}+{y}")
            win.deiconify()
            win.update_idletasks()
            round_corners(win,w,h,10)
            self.key=key
        win.lift()

    def paint(self,hover=False):
        if self.window:
            self.window.label.configure(bg="#174543" if hover or self.popup else COLORS[0],
                                        fg=COLORS[2] if self.popup else COLORS[1])

    def show(self):
        from ui_compat import round_corners
        if self.popup:
            self.dismiss()
            return
        if not self.app.timings:
            if not self.app.loading:
                self.app.fetch_today()
            self.app.desktop.restore()
            return
        if not self.window:
            return
        p=self.popup=tk.Toplevel(self.app.root,bg=COLORS[0],class_="SalatiCounter")
        p.withdraw()
        p.overrideredirect(True)
        p.attributes("-topmost",True)
        scale=max(1,self.app.root.winfo_fpixels("1i")/96)
        px=lambda n:round(scale*n)
        p.canvas,width,height=draw_list(p,self.app,self.next_code,COLORS,px)
        ar=self.app.language.get()=="ar"
        p.open=tk.Label(p,text="فتح صلاتي" if ar else "Open Salati",bg="#174543",fg=COLORS[2],
                        font=("Segoe UI",11,"bold"),pady=px(7),cursor="hand2")
        p.open.pack(fill="x")
        p.open.bind("<Button-1>",lambda e:(self.dismiss(),self.app.desktop.restore()))
        p.update_idletasks()
        height=p.winfo_reqheight()
        l,t,r,b=screen().work()
        x=max(l+4,self.window.winfo_x()+self.window.winfo_width()-width)
        y=max(t+4,self.window.winfo_y()-height-8)
        p.geometry(f"{width}x{height}+{x}+{y}")
        p.deiconify()
        p.update_idletasks()
        round_corners(p,width,height,px(13))
        self.paint()
        p.focus_force()
        p.bind("<Escape>",lambda e:self.dismiss())
        # Shell activation can take focus back during the opening click.
        down=False
        def outside():
            nonlocal down
            if self.popup is not p:
                return
            pressed=bool(screen().root.query_pointer().mask & 0x500)
            if pressed and not down:
                x,y=p.winfo_pointerxy()
                def inside(widget):
                    return (widget and widget.winfo_rootx()<=x<widget.winfo_rootx()+widget.winfo_width()
                            and widget.winfo_rooty()<=y<widget.winfo_rooty()+widget.winfo_height())
                if not inside(p) and not inside(self.window):
                    self.dismiss()
                    return
            down=pressed
            p.after(35,outside)
        p.after(35,outside)


class MacCounter:
    """The menu bar item carries the next prayer and lists today's times."""
    def __init__(self,app):
        self.app=app
        self.text=self.key=None

    def button(self):
        desktop=getattr(self.app,"desktop",None)
        icon=getattr(desktop,"icon",None)
        item=getattr(icon,"_status_item",None)
        return item.button() if item and desktop.ready else None

    def refresh(self):
        self.key=None
        self.tick()

    def tick(self):
        button=self.button()
        if not button:
            return
        found=upcoming(self.app) if self.app.committed["counter"] else None
        text=found[1].replace("  |  "," · ") if found else ""
        key=text,tuple(self.app.timings.items()),self.app.language.get()
        if key!=self.key:
            self.key,self.text=key,text
            button.setTitle_(" "+text if text else "")
            button.setImagePosition_(2)
            self.app.desktop.icon.update_menu()

    def stop(self):
        button=self.button()
        if button:
            button.setTitle_("")


Counter=MacCounter if sys.platform=="darwin" else LinuxCounter
