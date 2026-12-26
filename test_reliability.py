from datetime import datetime,timedelta
from unittest.mock import Mock,patch
from test_language import WindowTest
import main as m

class Reliability(WindowTest):
    def setUp(self):
        super().setUp()
        a=self.app
        self.now=datetime(2026,12,19,15)
        a.fetch_date=self.now.date()
        a.timings={'Fajr':'broken','Asr':'15:00'}
        a.committed.update(enabled=True,iq_enabled=True,iq_auto=False)
        a.committed['iq_minutes']['Asr']=20
        a.now_for_location=lambda:self.now

    def test_recover_once(self):
        a=self.app
        with patch.object(a,'show_alert',side_effect=[False,None,None]) as show:
            self.now+=timedelta(seconds=75)
            for _ in range(3):
                a._scheduled_prayers()
            self.assertEqual(show.call_count,2)
            self.now+=timedelta(minutes=15)
            a._scheduled_prayers()
            a._scheduled_prayers()
            self.assertEqual(show.call_count,3)
            self.assertIn('iqama',show.call_args.kwargs)

    def test_not_early_or_stale(self):
        with patch.object(self.app,'show_alert') as show:
            self.now-=timedelta(seconds=1)
            self.app._scheduled_prayers()
            self.now+=timedelta(seconds=121)
            self.app._scheduled_prayers()
            show.assert_not_called()

    def test_timer_survives(self):
        a=self.app
        with patch.object(a,'_refresh_views',side_effect=RuntimeError),patch.object(a,'show_alert') as show,patch.object(a.root,'after') as timer:
            with self.assertRaises(RuntimeError):
                a.tick()
            timer.assert_called_with(1000,a.tick)
            self.assertFalse(a.scheduled_alert)
            show.assert_called_once()

    def test_linux_panel_recovery(self):
        d=m.desktop
        desk=Mock(closing=False,starting_tray=False)
        desk.icon.visible=True
        desk.icon._systray_manager=None
        desk.docking=False
        desk.root.state.return_value='withdrawn'
        with patch.multiple(d,WINDOWS=False,MAC=False),patch.object(d,'has_tray',create=True,return_value=True),patch.object(d.threading,'Thread') as worker:
            d.Desktop.watch_icon(desk)
            desk.root.iconify.assert_called_once()
            worker.call_args.kwargs['target']()
            desk.icon._systray_manager=object()
            d.Desktop.watch_icon(desk)
            self.assertTrue(desk.ready)

    def test_linux_sound_fallback(self):
        import salati_unix as linux
        from pathlib import Path
        sound=linux.Sound
        seen=[]
        def player(cmd,**kw):
            seen.append(Path(cmd[-1]))
            self.assertTrue(seen[-1].exists())
            process=Mock()
            process.wait.return_value=int(len(seen)==1)
            return process
        with patch.object(sound,"PLAYERS",(["a"],["b"])),patch.object(linux.shutil,"which",return_value=True),patch.object(linux.subprocess,"Popen",side_effect=player),patch.object(linux.threading,"Thread") as worker:
            sound.PlaySound(b"sample",sound.SND_MEMORY|sound.SND_ASYNC)
            worker.call_args.kwargs["target"](*worker.call_args.kwargs["args"])
            self.assertEqual(len(seen),2)
            self.assertFalse(seen[0].exists())
            sound.current=None
