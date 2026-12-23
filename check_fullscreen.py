"""Watch the real taskbar and counter while a full-screen window is open and Start is pressed."""
import ctypes as c
from ctypes import wintypes as w
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
import subprocess
import sys
import time
import tkinter as tk

HERE = Path(__file__).resolve().parent
GAME = """
import ctypes,tkinter as tk
ctypes.windll.user32.SetProcessDPIAware()
r=tk.Tk();r.title("Salati full-screen check");r.configure(bg="#203040")
r.overrideredirect(True)
r.geometry(f"{r.winfo_screenwidth()}x{r.winfo_screenheight()}+0+0")
r.update()
u=ctypes.windll.user32
u.keybd_event(18,0,0,0);u.keybd_event(18,0,2,0)
u.SetForegroundWindow(u.GetParent(r.winfo_id()))
r.after(60000,r.destroy)
r.mainloop()
"""


def main():
    sys.path.insert(0, str(HERE))
    c.windll.user32.SetProcessDPIAware()
    import taskbar as tb
    from PIL import ImageGrab
    log = open(HERE / "fullscreen.txt", "w", encoding="utf-8")

    def say(*parts):
        line = " ".join(map(str, parts))
        print(line, flush=True)
        log.write(line + "\n")
        log.flush()

    root = tk.Tk()
    root.withdraw()
    target = datetime.now().astimezone() + timedelta(hours=1)
    app = SimpleNamespace(
        root=root, committed={"counter": True, "hide_full": True, "remaining": True},
        timings={"Fajr": "05:00"}, tomorrow=None, language=SimpleNamespace(get=lambda: "ar"),
        now_for_location=lambda: datetime.now().astimezone(), next_prayer=lambda: ("Isha", "العشاء", target))
    if len(sys.argv) > 2:
        # The build machine's left-to-right taskbar has its free space on the left.
        tb.anchor = lambda info, width, height: (info[3][0]+8, info[3][1]+(info[3][3]-info[3][1]-height)//2)
    counter = tb.Counter(app)

    def loop():
        counter.tick()
        root.after(1000, loop)

    loop()

    def wait(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            root.update()
            time.sleep(.02)

    def visible(h):
        """Read the counter's own colour back from the screen: an existing window can be covered."""
        win = counter.windows.get(h)
        if not win:
            return False
        l, t, r, b = tb.bounds(tb.user.GetParent(win.winfo_id()))
        color = win.label.cget("bg")
        want = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
        picture = ImageGrab.grab(bbox=(l, t, r, b), all_screens=True)
        points = [(x, y) for x in range(6, r-l-6, 3) for y in (5, b-t-6)]
        return sum(picture.getpixel(p)[:3] == want for p in points) > len(points)*.8

    def state(step):
        name = c.create_unicode_buffer(128)
        front = tb.user.GetForegroundWindow()
        tb.user.GetClassNameW(w.HWND(front), name, 128)
        found = []
        for h, screen, work, bar, left in tb.bars():
            shown = visible(h)
            over = tb.user.GetAncestor(tb.user.WindowFromPoint(w.POINT((bar[0]+bar[2])//2, (bar[1]+bar[3])//2)), 2)
            found.append((shown, bool(tb.user.GetWindowLongW(w.HWND(h), -20) & 8)))
            say(step, "bar", bar, "topmost", found[-1][1], "on top", over == h, "counter", shown)
        say(step, "front", name.value, tb.bounds(front))
        ImageGrab.grab(all_screens=True).save(HERE / f"fullscreen-{step}.png")
        return found

    def press(key):
        tb.user.keybd_event(key, 0, 0, 0)
        tb.user.keybd_event(key, 0, 2, 0)

    wait(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
    before = state("1-desktop")
    game = subprocess.Popen([sys.executable, "-c", GAME])
    try:
        wait(4)
        during = state("2-game")
        press(0x5B)
        wait(1.5)
        start = state("3-start")
        wait(3)
        later = state("4-start-3s")
        delays = []
        for _ in range(4):
            press(0x5B)
            end = time.monotonic() + 4
            lowered = hidden = None
            while time.monotonic() < end and not hidden:
                root.update()
                h, screen, _work, bar, _left = next(tb.bars())
                moment = time.monotonic()
                if not lowered and not tb.user.GetWindowLongW(w.HWND(h), -20) & 8:
                    lowered = moment
                if lowered and h not in counter.windows:
                    hidden = moment
                time.sleep(.002)
            delays.append(round((hidden - lowered)*1000) if hidden else 9999)
            wait(1)
            press(0x5B)
            wait(1.5)
        say("hidden after the taskbar, ms:", delays)
        press(0x5B)
        wait(2.5)
        back = state("5-game-again")
    finally:
        game.terminate()
    wait(2)
    after = state("6-desktop")
    good = [before[0][0], not during[0][0], start[0][0], later[0][0], not back[0][0], after[0][0]]
    good.append(max(delays) < 150)
    if len(sys.argv) > 2:
        subprocess.run(["taskkill", "/f", "/im", "explorer.exe"], check=False)
        wait(3)
        if not tb.user.FindWindowExW(None, None, "Shell_TrayWnd", None):
            subprocess.Popen(["explorer.exe"])
        wait(12)
        press(0x1B)
        wait(2)
        good.append(state("7-explorer-restarted")[0][0])
    say("RESULT", good, "PASS" if all(good) else "FAIL")
    counter.stop()
    root.destroy()
    log.close()
    return 0 if all(good) else 1


if __name__ == "__main__":
    raise SystemExit(main())
