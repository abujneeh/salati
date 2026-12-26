import sys
from types import SimpleNamespace
import unittest
if sys.platform == "win32":
    raise unittest.SkipTest("Linux and macOS only")
import os
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

import main as m
import panel_unix
import salati_unix as system
import ui_compat
from test_language import WindowTest


class SystemTest(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(Path, "home", return_value=folder))
        self.enterContext(patch.dict(os.environ, {"XDG_RUNTIME_DIR": str(folder), "XDG_CONFIG_HOME": str(folder / "config")}))
        self.enterContext(patch.object(system, "_socket_path", return_value=folder / "s.sock"))

    def test_startup_entry(self):
        self.assertIsNone(system.startup_value())
        command = "'/opt/My Apps/Salati' --background"
        system.set_startup_value(command)
        self.assertEqual(system.startup_value(), command)
        system.set_startup_value(None)
        system.set_startup_value(None)
        self.assertIsNone(system.startup_value())

    def test_second_launch_opens_first(self):
        first = system.instance()
        self.addCleanup(first.close)
        self.assertFalse(first.signaled())
        self.assertIsNone(system.instance(activate=False))
        time.sleep(.1)
        self.assertFalse(first.signaled())
        self.assertIsNone(system.instance())
        time.sleep(.2)
        self.assertTrue(first.signaled())
        self.assertFalse(first.signaled())

    def test_silent_player(self):
        with patch.object(system.shutil, "which", return_value=None):
            with self.assertRaises(RuntimeError):
                system.Sound.PlaySound(b"data", system.Sound.SND_MEMORY)
            system.Sound.PlaySound(None, 0)

    def test_place(self):
        self.assertEqual(panel_unix.place((0, 0, 1920, 1040), 160, 30), (1752, 1002))
        self.assertEqual(panel_unix.place((-1280, 0, 0, 1024), 160, 30), (-168, 986))


class ArabicTextTest(unittest.TestCase):
    def test_joining(self):
        self.assertEqual(ui_compat.join_letters("سلام"), "\ufeb3\ufefc\ufee1")
        self.assertEqual(ui_compat.join_letters("Salati 1.5"), "Salati 1.5")
        self.assertEqual(ui_compat.join_letters("صلِّ")[0], "\ufebb")

    @unittest.skipUnless(ui_compat.LINUX, "the Mac orders Arabic by itself")
    def test_order(self):
        self.assertEqual(ui_compat.visual("باقي 1:16")[:4], "1:16")


class CounterTest(WindowTest):
    def setUp(self):
        super().setUp()
        self.app.now_for_location = lambda: datetime(2026, 12, 20, 17, 30)
        self.app.timings = dict(zip(dict(m.PRAYERS), ["05:00", "12:00", "15:00", "18:00", "19:30"]))
        self.app.desktop = Mock(ready=True)

    def test_round_trip(self):
        """Arabic text reads back exactly as it was written."""
        a = self.app
        self.assertEqual(a.nav_button["text"], m.TEXT["ar"]["home"])
        a.city.set("حفر الباطن")
        self.assertEqual((a.city.get(), a.city_api()), ("حفر الباطن", "Hafar Al-Batin"))

    @unittest.skipUnless(ui_compat.LINUX, "desktop counter")
    def test_linux_counter(self):
        a = self.app
        c = panel_unix.LinuxCounter(a)
        self.addCleanup(c.stop)
        with patch.object(panel_unix.X11, "full_screen", return_value=False) as full:
            c.sync()
            self.root.update()
            self.assertIn("30", c.text)
            win, (l, t, r, b) = c.window, panel_unix.screen().work()
            self.assertTrue(win.winfo_ismapped())
            self.assertEqual((win.winfo_x() + win.winfo_width(), win.winfo_y() + win.winfo_height()), (r - 8, b - 8))
            c.show()
            self.root.update()
            self.assertEqual(len(c.popup.canvas.find_withtag("prayer")), 5)
            c.show()
            self.assertIsNone(c.popup)
            full.return_value = True
            c.sync()
            self.assertIsNone(c.window)
            full.return_value = False
            c.sync()
            self.assertIsNotNone(c.window)
            a.committed["counter"] = False
            c.sync()
            self.assertIsNone(c.window)

    @unittest.skipUnless(ui_compat.LINUX, "desktop counter")
    def test_full_screen_rules(self):
        """The start menu or panel over a game shows the counter; another monitor does not."""
        x = panel_unix.X11.__new__(panel_unix.X11)
        x.root = None
        x.d = SimpleNamespace(create_resource_object=lambda _, ident: ident)
        kinds = {1: "full", 2: "panel", 3: "window", 4: None}
        x.kind = kinds.get
        for active, order, hidden in [(1, [2, 1], True), (1, [1, 2], False), (3, [2, 1, 3], False), (0, [2, 1], False),
                                      (4, [2, 1, 4], True), (4, [1, 3, 2, 4], False), (4, [3, 4], False)]:
            props = {"_NET_ACTIVE_WINDOW": [active], "_NET_CLIENT_LIST_STACKING": order}
            x.prop = lambda window, name: props.get(name, []) if window is None else []
            self.assertEqual(x.full_screen(), hidden, (active, order))

    @unittest.skipUnless(ui_compat.MAC, "menu bar")
    def test_mac_counter(self):
        a = self.app
        button = Mock()
        a.desktop.icon._status_item.button.return_value = button
        c = panel_unix.MacCounter(a)
        c.tick()
        self.assertIn("30", button.setTitle_.call_args.args[0])
        a.committed["counter"] = False
        c.tick()
        self.assertEqual(button.setTitle_.call_args.args[0], "")
