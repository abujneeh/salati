"""Text and daily list shared by every platform's prayer counter."""
import math
import tkinter as tk


def caption(name,minutes,ar,remaining):
    if not remaining:
        return name
    h,m=divmod(minutes,60)
    if ar:
        span=f"{h}:{m:02d}" if h else f"{m} د"
        return f"{name}  |  باقي {span}"
    return f"{name}  |  {h}h {m:02d}m left" if h else f"{name}  |  {m} min left"


def pending_caption(app):
    ar=app.language.get()=="ar"
    if app.loading:
        return "تحميل المواقيت…" if ar else "Loading times…"
    return "المواقيت · إعادة المحاولة" if ar else "Retry prayer times"


def upcoming(app):
    """Next prayer code and the text beside it, or None before times arrive."""
    item=app.next_prayer() if app.timings else None
    if not item:
        return None
    code,name,target=item
    minutes=max(1,math.ceil((target.timestamp()-app.now_for_location().timestamp())/60))
    return code,caption(name,minutes,app.language.get()=="ar",app.committed["remaining"])


def draw_list(parent,app,next_code,colors,px):
    bg,fg,accent=colors
    ar=app.language.get()=="ar"
    width,height=px(278),px(260)
    cv=tk.Canvas(parent,width=width,height=height,bg=bg,bd=0,highlightthickness=0)
    cv.pack()
    border="#c8d1d6" if bg=="#f4f6fa" else "#48555d"
    tint="#d1eee8" if bg=="#f4f6fa" else "#194340"
    cv.create_text(px(259 if ar else 19),px(25),anchor="e" if ar else "w",
                   text="مواقيت اليوم" if ar else "Today's prayers",fill=fg,
                   font=("Segoe UI",-px(17),"bold"))
    cv.create_line(px(17),px(49),px(261),px(49),fill=border)
    for i,(code,name,clock) in enumerate(app.counter_rows()):
        y=px(76+39*i)
        active=code==next_code
        color=accent if active else fg
        if active:
            cv.create_line(px(26),y,px(252),y,fill=tint,width=px(35),capstyle=tk.ROUND)
        face=("Segoe UI",-px(15),"bold" if active else "normal")
        cv.create_text(px(226 if ar else 52),y,anchor="e" if ar else "w",
                       text=name,fill=color,font=face,tags=("prayer",code))
        cv.create_text(px(23 if ar else 255),y,anchor="w" if ar else "e",
                       text=clock,fill=color,font=face,tags=("clock",code))
        x=px(249 if ar else 29)
        moon=i in (0,3,4)
        r=px(8 if moon else 5)
        cv.create_oval(x-r,y-r,x+r,y+r,outline=color,width=px(2),fill=color if moon else "")
        if moon:
            cv.create_oval(x-r+px(4),y-r-px(3),x+r+px(4),y+r-px(3),
                           fill=tint if active else bg,outline="")
        else:
            for n in range(8):
                dx,dy=math.cos(n*math.pi/4),math.sin(n*math.pi/4)
                cv.create_line(x+dx*px(8),y+dy*px(8),x+dx*px(11),y+dy*px(11),
                               fill=color,width=px(2))
    return cv,width,height
