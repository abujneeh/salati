"""Open the real app, walk through it and save screenshots. Used by the platform checks."""
import json
import os
import subprocess
import sys
import tkinter
from pathlib import Path

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "shots").resolve()
OUT.mkdir(parents=True, exist_ok=True)
MAC = sys.platform == "darwin"
report = {}


def shot(name):
    command = ["screencapture", "-x", str(OUT / f"{name}.png")] if MAC else ["import", "-window", "root", str(OUT / f"{name}.png")]
    subprocess.run(command, check=False, timeout=30)


def main():
    import main as m
    event = m.desktop.instance()
    root = m.Tk()
    m.save_settings({"city": "Jeddah", "country": "Saudi Arabia", "language": "ar", "auto_updates": False})
    app = m.PrayerDesk(root)
    app.desktop = m.desktop.Desktop(app, event)
    errors = []
    root.report_callback_exception = lambda *exc: errors.append(repr(exc[1]))

    def wait(ms):
        done = tkinter.BooleanVar(root)
        root.after(ms, lambda: done.set(True))
        root.wait_variable(done)

    def title():
        if MAC:
            item = app.desktop.icon._status_item
            return str(item.button().title()), bool(item.isVisible())
        window = app.desktop.counter.window
        return (app.desktop.counter.text, bool(window and window.winfo_ismapped()))

    def steps():
        for _ in range(30):
            wait(1000)
            if app.timings:
                break
        wait(3000)
        root.lift()
        report["times"] = dict(app.timings)
        report["tray_ready"] = app.desktop.ready
        report["counter"] = title()
        report["screen"] = root.winfo_screenwidth(), root.winfo_screenheight()
        report["font"] = tkinter.font.Font(root=root, font=app._font(12)).actual("family")
        report["tk"] = root.tk.call("info", "patchlevel")
        shot("1-home")
        app.show_page("settings")
        app._toggle_card("location", True)
        app.search_text.set("عسير")
        wait(900)
        report["search"] = [ar for ar, _ in app.search_hits][:4]
        shot("2-search")
        app.search_text.set("القنفذه")
        app.search_pick()
        report["picked"] = app.city.get(), app.city_api()
        app._toggle_card("location", False)
        for card in ("appearance", "background", "taskbar", "updates"):
            app._toggle_card(card, True)
        wait(900)
        shot("3-settings")
        app.test_soon_button.invoke()
        wait(1500)
        shot("4-alert")
        app._close_banner()
        app.dhikr_preview.invoke()
        wait(1500)
        shot("5-dhikr")
        app._close_banner()
        app.show_page("main")
        app.theme.set("light")
        app.settings["theme"] = "light"
        app.rebuild_ui()
        wait(1200)
        shot("6-light")
        full = m.Toplevel(root)
        full.configure(bg="#803080")
        full.attributes("-fullscreen", True)
        full.focus_force()
        wait(4500)
        report["counter_in_full_screen"] = title()
        shot("7-full-screen")
        if not MAC:
            menu = m.Toplevel(root)
            menu.geometry("420x500+40+60")
            menu.transient(full)
            menu.focus_force()
            wait(1200)
            report["counter_with_start_menu"] = title()
            shot("7-start-menu")
            menu.destroy()
            full.focus_force()
            wait(1500)
            report["counter_in_full_screen_again"] = title()
        full.attributes("-fullscreen", False)
        wait(2500 if MAC else 300)
        full.destroy()
        wait(3000)
        report["counter_after_full_screen"] = title()
        app.desktop.tip = True
        app.desktop.close_window()
        wait(1200)
        report["hidden_state"] = root.state()
        report["counter_when_hidden"] = title()
        shot("8-background")
        m.desktop.instance()
        wait(1200)
        report["state_after_second_launch"] = root.state()
        report["errors"] = errors
        (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        app.close()

    root.after(200, steps)
    root.mainloop()


if __name__ == "__main__":
    import tkinter.font
    sys.argv = sys.argv[:1]
    main()
    print((OUT / "report.json").read_text(encoding="utf-8"), flush=True)
    os._exit(0)
