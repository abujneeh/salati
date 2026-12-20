"""Responsive Salati home view."""
from PIL import Image, ImageDraw, ImageTk, ImageOps
from pathlib import Path
from datetime import timedelta
import math
from tkinter import font
import adhkar

def icon(d, x, y, r, i, gold, fill):
    pen=max(2,round(r*.10))
    def line(*coords):
        d.line([(x+a*r,y+b*r) for a,b in zip(coords[::2],coords[1::2])],fill=gold,width=pen)
    def box(a,b,size):
        return (x+(a-size)*r,y+(b-size)*r,x+(a+size)*r,y+(b+size)*r)
    if i==4:
        d.ellipse(box(-.1,0,.88),fill=gold)
        d.ellipse(box(.2,-.25,.83),fill=fill)
        for a,b in ((.35,-.75),(.83,-.25)):
            line(a-.14,b,a+.14,b)
            line(a,b-.14,a,b+.14)
        return
    a,b=(.3,-.22) if i==2 else (0,.3 if i in (0,3) else 0)
    size=.47 if i in (1,2) else .63
    d.arc(box(a,b,size),180,360 if i in (0,3) else 540,fill=gold,width=pen)
    for j in range(12):
        if i in (0,3) and j not in range(7,12):continue
        u,v=math.cos(j*math.pi/6),math.sin(j*math.pi/6)
        line(a+u*(size+.16),b+v*(size+.16),a+u*(size+.39),b+v*(size+.39))
    if i in (0,3):
        line(-1.23,.3,1.23,.3)
        if i==3:
            line(-.85,.54,.85,.54)
            line(-.4,.78,.4,.78)
    if i==2:
        d.rounded_rectangle((x-r,y,x+.54*r,y+.72*r),radius=.36*r,fill=fill,outline=gold,width=pen)
        d.ellipse(box(-.25,.04,.43),fill=fill,outline=gold,width=pen)
        d.rectangle((x-.63*r,y+.08*r,x+.13*r,y+.5*r),fill=fill)

def paint(app,prayers,strings):
    canvas=app.main_canvas
    w,h=canvas.winfo_width(),canvas.winfo_height()
    if w<200 or h<150:return
    lang=app.language.get()
    rtl=lang=='ar'
    light=app.theme.get()=='light'
    c=app.colors
    ink,gold=('#103626','#a57413') if light else ('#fff5dc','#f1c45d')
    scale=min(w/1450,h/845)
    hero=round(h*.485)
    top=round(h*.61)
    bottom=round(h*.9)
    gap=round(w*.011)
    cw=(w-6*gap)/5
    now=app.now_for_location()
    item,iq_start=app.home_event(now)
    active=item[0] if item else None
    key=(w,h,app.theme.get(),rtl,active)
    if getattr(app,'_main_canvas_cache_key',None)!=key:
        im=Image.new('RGB',(w,h),c['bg'])
        d=ImageDraw.Draw(im)
        asset=Path(__file__).with_name('prayer_day.png' if light else 'prayer_background.png')
        with Image.open(asset) as src:
            photo=ImageOps.fit(src.convert('RGB'),(w,hero),method=Image.Resampling.LANCZOS,centering=(.5,1))
        mask=Image.new('L',(w,hero))
        ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,hero-1),radius=round(30*scale),fill=255)
        im.paste(photo,(0,0),mask)
        # Soft centre scrim keeps the timer readable without covering either mosque.
        shadow=Image.new('L',(w,1))
        shadow.putdata([round((232 if light else 180)*math.exp(-((x-w/2)/(.184*w))**2)) for x in range(w)])
        im.paste('#fffaf0' if light else '#001f31',(0,0,w,hero),shadow.resize((w,hero)))
        for i,(code,_) in enumerate(prayers):
            x=gap+(4-i if rtl else i)*(cw+gap)
            on=active==code
            fill=('#005137' if light else '#00603c') if on else ('#fffdf7' if light else '#07352c')
            border='#e1b449' if on else ('#e5dcca' if light else '#356b59')
            radius=round(24*scale)
            d.rounded_rectangle((x,top+4,x+cw,bottom+4),radius,fill='#eae2d2' if light else '#001d17')
            d.rounded_rectangle((x,top,x+cw,bottom),radius,fill=fill,outline=border,width=3 if on else 1)
            icon(d,x+cw/2,top+(bottom-top)*.18,round(26*scale),i,'#f9d57b' if on else gold,fill)
        app._main_canvas_photo=ImageTk.PhotoImage(im,master=canvas)
        app._main_canvas_cache_key=key
    canvas.delete('all')
    canvas.create_image(0,0,anchor='nw',image=app._main_canvas_photo)
    canvas.configure(scrollregion=(0,0,w,h))
    app.main_scrollbar.place_forget()
    def label(x,y,value,size,bold=False,color=ink,anchor='center',limit=None,family='Segoe UI'):
        px=max(12,round(size*scale))
        ident=canvas.create_text(x,y,text=value,fill=color,anchor=anchor,font=(family,-px,'bold' if bold else 'normal'))
        if limit:
            bounds=canvas.bbox(ident)
            if bounds and bounds[2]-bounds[0]>limit:
                px=max(10,int(px*limit/(bounds[2]-bounds[0])))
                canvas.itemconfigure(ident,font=(family,-px,'bold' if bold else 'normal'))
        return canvas.bbox(ident)
    def rule(x1,x2,y):
        if x2>x1:canvas.create_line(x1,y,x2,y,fill=gold)
    mid=w/2
    txt=strings[lang]
    heading=('المتبقي على إقامة صلاة' if rtl else 'Time until iqamah') if iq_start else txt['next']
    box=label(mid,.145*hero,heading,28,True)
    rule(box[0]-55*scale,box[0]-12,.145*hero)
    rule(box[2]+12,box[2]+55*scale,.145*hero)
    if item:
        code,name,target=item
        remaining=max(0,math.ceil(target.timestamp()-now.timestamp()))
        start=iq_start
        if not start:
            prev=prayers[[p[0] for p in prayers].index(code)-1][0]
            hh,mm=map(int,app.timings.get(prev,'00:00').split(':'))
            start=target.replace(hour=hh,minute=mm,second=0,microsecond=0)
            if start>=target:start-=timedelta(days=1)
            kind='Friday' if prev=='Dhuhr' and start.weekday()==4 else prev
            after=start+timedelta(minutes=app.iq_delay(kind))
            if after<=now and after<target:start=after
        fraction=max(0,min(1,1-remaining/max(1,target.timestamp()-start.timestamp())))
        label(mid,hero*.39,name,86,True,ink if light else gold,limit=.32*w)
        label(mid,hero*.645,f'{remaining//3600:02}:{remaining//60%60:02}:{remaining%60:02}',71,family='Georgia')
        y=hero*.826
        x=w*(.36+.28*fraction)
        canvas.create_line(w*.36,y,w*.64,y,width=4,fill='#e4d6b7')
        canvas.create_line(w*.36,y,x,y,width=4,fill=gold)
        r=max(4,7*scale)
        canvas.create_oval(x-r,y-r,x+r,y+r,fill=gold,outline='')
    else:
        label(mid,hero*.5,app.status.get(),27,True,limit=w*.46)
    if getattr(app,'estimated',False) and item:
        label(mid,hero*.93,'مواقيت تقديرية عند خط عرض ٤٨٫٥°' if rtl else 'Estimated at latitude 48.5°',18,True)
    y=(hero+top)/2
    hijri,greg=app.display_dates()
    day=['الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت','الأحد'][now.weekday()] if rtl else now.strftime('%A')
    date=f'{day}  {hijri}{" هـ" if rtl else ""}   •   {greg}' if hijri!='—' else greg
    lhs=label(gap,y,date if rtl else txt['schedule'],24 if rtl else 35,True,anchor='w',limit=.62*w if rtl else .32*w)
    rhs=label(w-gap,y,txt['schedule'] if rtl else date,35 if rtl else 24,True,anchor='e',limit=.32*w if rtl else .62*w)
    rule(lhs[2]+16,rhs[0]-16,y)
    for i,(code,ar) in enumerate(prayers):
        x=gap+(4-i if rtl else i)*(cw+gap)+cw/2
        fg='#fffaeb' if active==code else ink
        label(x,top+(bottom-top)*.41,app.display_prayer_name(code,ar,lang),32,True,fg,limit=cw*.89)
        label(x,top+(bottom-top)*.622,app.clock_label(code,lang),30,False,fg,limit=cw*.9)
        iq=app.iq_clock(code,now)
        if iq_start and active==code:
            iq=app.target_clock(item[2])
        caption=('الإقامة  ' if rtl else 'Iqamah  ')+iq
        label(x,top+(bottom-top)*.838,caption,21,True,'#ffe09b' if active==code else ('#72511d' if light else gold),limit=cw*.91)
    y=h*.956
    phrases=(('سبحان الله وبحمده، سبحان الله العظيم','Glory and praise be to Allah, the Almighty'),)+adhkar.PHRASES
    phrase=phrases[int(now.timestamp()//60)%len(phrases)][0 if rtl else 1]
    box=label(mid,y,phrase,25,True,limit=w*.63)
    for x in (box[0]-28*scale,box[2]+28*scale):
        for angle in (0,math.pi/4):
            canvas.create_polygon(*[v for i in range(4) for v in (x+11*scale*math.cos(angle+i*math.pi/2),y+11*scale*math.sin(angle+i*math.pi/2))],outline=gold,width=2,fill='')
    rule(box[0]-155*scale,box[0]-50*scale,y)
    rule(box[2]+50*scale,box[2]+155*scale,y)

