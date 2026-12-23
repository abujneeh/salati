from datetime import datetime,timedelta
from unittest.mock import Mock
from test_language import WindowTest
from panel_model import PanelCounter
import main as m

class PanelTest(WindowTest):
    def test_countdown(self):
        a=self.app
        a.language.set("ar")
        a.committed.update(counter=True,remaining=True)
        a.timings=dict(Fajr='05:00',Dhuhr='12:00',Asr='15:00',Maghrib='18:00',Isha='19:30')
        day=datetime(2026,12,23,17,48,tzinfo=m.ZoneInfo("Asia/Riyadh"))
        a.now_for_location=Mock(return_value=day)
        pushes=[]
        c=PanelCounter(a,pushes.append)
        c.tick()
        c.tick()
        self.assertEqual(len(pushes),1)
        self.assertEqual(c.last[0],"المغرب  ·  12 د")
        self.assertEqual(len(c.last[1]),5)
        a.now_for_location.return_value=day+timedelta(minutes=12)
        c.tick()
        self.assertEqual(c.last[0],"العشاء  ·  90 د")
        a.now_for_location.return_value=day.replace(hour=23,minute=59)
        a.language.set("en")
        c.tick()
        self.assertEqual(c.last[0],"Fajr  ·  301 min")
        a.committed["remaining"]=False
        c.refresh()
        self.assertEqual(c.last[0],"Fajr")
        a.committed["counter"]=False
        c.refresh()
        self.assertEqual(c.last[0],"")
