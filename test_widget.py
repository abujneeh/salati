from test_language import WindowTest
import main as m
from types import SimpleNamespace
from desktop_widget import fit,screens

class DesktopSchedule(WindowTest):
    def test_move_resize(self):
        a=self.app
        a.timings=dict(zip(dict(m.PRAYERS),['05:38','12:24','15:28','17:49','19:19']))
        a.now_for_location=lambda:m.datetime(2026,12,27,1,54)
        controls=a.widget_controls
        controls.change(widget_enabled=True)
        w=a.widget
        self.root.update()
        self.assertEqual(w.size,(212,262))
        self.assertTrue(w.win.winfo_ismapped())
        w.start(SimpleNamespace(x_root=w.xy[0]+5,y_root=w.xy[1]+6))
        area=screens(w.win)[-1]
        x,y=area[0]+24,area[1]+38
        w.drop(SimpleNamespace(x_root=x+5,y_root=y+6))
        self.assertEqual(m.load_settings()['widget_position'],[x,y])
        controls.layout.current(1)
        controls.layout.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assertEqual(w.size,(366,152))
        for key,val in [('widget_size',120)]:
            controls.sliders[key][0].set(val)
            controls.commit(key)
        self.assertEqual(w.size,(439,182))
        self.assertNotIn("widget_opacity",controls.sliders)
        if m.sys.platform=="win32":
            from taskbar import user,bounds
            from desktop_widget import desktop_host
            hwnd=user.GetParent(w.win.winfo_id())
            self.assertEqual(user.GetParent(hwnd),desktop_host())
            self.assertEqual(bounds(hwnd)[:2],(x,y))
            self.assertFalse(user.GetWindowLongW(hwnd,-20)&8)
        w.stop()
        w.refresh()
        self.assertEqual(w.xy,(x,y))
        self.root.withdraw()
        self.root.update()
        self.assertTrue(w.win.winfo_ismapped())
        controls.change(widget_enabled=False)
        self.assertIsNone(w.win)

    def test_disconnected(self):
        self.assertEqual(fit((-900,10),200,100,[(0,0,1024,704)]),(0,10))

    def test_drag_limits(self):
        self.app.widget_controls.change(widget_enabled=True,widget_wide=True,widget_size=119)
        z=self.app.widget
        z.start(SimpleNamespace(x_root=z.xy[0]+42,y_root=z.xy[1]+32))
        z.areas=[(0,0,2560,1392),(-1080,0,0,1872)]
        for x,y,expected in [(300,-30,(258,0)),(300,1600,(258,1211)),(-2,1600,(-436,1568)),(-1090,1930,(-1080,1691)),(0,30,(0,0)),(2600,90,(2124,58))]:
            z.motion(SimpleNamespace(x_root=x,y_root=y))
            self.assertEqual(z.xy,expected)
        z.stop()
