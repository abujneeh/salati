"""Offline integration test with a real Tk window and real native menu objects."""
from datetime import datetime
from pathlib import Path
import sys, tempfile, traceback, os, subprocess
from unittest.mock import patch
import main as m
import salati_posix as desk

def run():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp,patch.object(m.PrayerDesk,"fetch_today"),patch.object(m,"first_launch",return_value=False):
        desk.APP_DIR=m.APP_DIR=Path(tmp)
        m.SETTINGS_FILE=m.APP_DIR/"settings.json"
        lock=desk.instance()
        assert lock and desk.instance(activate=False) is None
        m.save_settings(dict(city="Al Ghat",country="Saudi Arabia",language="ar",auto_location=False,auto_updates=False))
        root=m.Tk()
        root.report_callback_exception=lambda *e:errors.append(''.join(traceback.format_exception(*e)))
        a=m.PrayerDesk(root)
        a.timings=dict(Fajr="05:19",Dhuhr="11:59",Asr="14:55",Maghrib="17:15",Isha="18:45")
        a.now_for_location=lambda:datetime(2026,12,23,17,3,tzinfo=m.ZoneInfo("Asia/Riyadh"))
        a.fetch_date=a.now_for_location().date()
        a.committed.update(counter=True,remaining=True,prayer_sound=False)
        a.desktop=d=desk.Desktop(a,lock)
        root.after(2600,root.quit)
        root.mainloop()
        assert not errors,errors
        assert d.panel and d.counter.last[0]=="المغرب  ·  12 د",d.counter.last
        p=d.panel
        if desk.MAC:
            assert p.item.button().title().endswith("12 د")
            assert p.kit.NSApplication.sharedApplication().dockTile().badgeLabel()==d.counter.last[0]
            assert p.menu.numberOfItems()==10
        else:
            assert p.item.get_label()==d.counter.last[0]
            assert len(p.menu.get_children())==10
        print("native panel",sys.platform,d.counter.last,"connected",d.ready,flush=True)
        if os.environ.get("SALATI_TEST_XFCE"):
            from PIL import ImageGrab,ImageChops,Image
            # The first Xfce launch may finish migrating config after xfconf-query.
            for num,pos in [(2,6),(1,10)]:
                subprocess.run(["xfconf-query","-c","xfce4-panel","-p",f"/panels/panel-{num}/position","-s",f"p={pos};x=720;y=886"],check=True)
            root.after(1300,root.quit)
            root.mainloop()
            assert "12 د" in root.title()
            ImageGrab.grab().save("panel.png")
            print(subprocess.getoutput("xfconf-query -c xfce4-panel -lv"), flush=True)
            for name in ("systray","clock"):
                print(subprocess.getoutput("xdotool search --name "+name+" getwindowgeometry"),flush=True)
            assert d.ready, "No status notifier connection"
            import time
            # Locate the green/gold Salati icon in the Xfce notification area.
            frame=ImageGrab.grab().convert("RGB")
            marks=[(x,y) for y in range(850,900) for x in range(1200,1420)
                   for r,g,b in [frame.getpixel((x,y))] if g>r+22 and g>b+6 and 30<g<140]
            print("Icon pixels",len(marks),marks[:2],marks[-2:],flush=True)
            assert marks,"Missing bottom status icon"
            if marks:
                x=sum(x for x,y in marks)//len(marks)
                y=sum(y for x,y in marks)//len(marks)
                subprocess.run(["xdotool","mousemove",str(x),str(y),"click","1"],check=True)
                root.after(700,root.quit)
                root.mainloop()
                ImageGrab.grab().save("panel-menu.png")
                subprocess.run(["xdotool","key","Escape"],check=True)
                root.after(300,root.quit)
                root.mainloop()
                subprocess.run(["xdotool","click","3"],check=True)
                root.after(800,root.quit)
                root.mainloop()
                right=ImageGrab.grab()
                right.save("panel-right.png")
                area=(1100,400,1440,850)
                assert any(ImageChops.difference(frame.crop(area),im.convert("RGB").crop(area)).getbbox() for im in [right,Image.open("panel-menu.png")]),"No menu appeared"
                subprocess.run(["xdotool","key","Escape"],check=True)
        d.hide()
        d.restore()
        a.committed['counter']=False
        d.counter.refresh()
        assert not d.counter.last[0]
        if desk.MAC:assert not p.kit.NSApplication.sharedApplication().dockTile().badgeLabel()
        else:assert not p.item.get_label()
        a.committed['counter']=True
        d.counter.refresh()
        assert d.counter.last[0]
        a.close()
        assert not errors,errors

if __name__=="__main__":run()
