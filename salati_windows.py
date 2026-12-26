"""Notification area, activation and update lifecycle. Windows services live here."""
from pathlib import Path
import os
import queue, subprocess,sys,threading
from tkinter import messagebox
from PIL import Image, ImageTk

import github_updates
from datetime import datetime
from urllib.error import HTTPError
import tkinter as tk
from tkinter.scrolledtext import ScrolledText
from release_config import VERSION, REPOSITORY
ASSETS=Path(__file__).resolve().parent
WINDOWS=sys.platform=="win32"
if WINDOWS:
    import ctypes as ct
    from ctypes import wintypes as wt
    import winreg
    from taskbar import Counter
    kernel=ct.WinDLL("kernel32",use_last_error=True)
    kernel.CreateEventW.restype=wt.HANDLE
    kernel.CreateEventW.argtypes=(ct.c_void_p,wt.BOOL,wt.BOOL,wt.LPCWSTR)
    kernel.SetEvent.argtypes=(wt.HANDLE,)
    kernel.CloseHandle.argtypes=(wt.HANDLE,)
    kernel.WaitForSingleObject.argtypes=(wt.HANDLE,wt.DWORD)
    def packaged():
        size=wt.UINT()
        return kernel.GetCurrentPackageFullName(ct.byref(size),None)==122

    def instance(*, activate=True):
        event=kernel.CreateEventW(None,False,False,"Local\\Salati.Activate.v1")
        if event and ct.get_last_error()==183:
            if activate:
                kernel.SetEvent(event)
            kernel.CloseHandle(event)
            return None
        return event or False

    STARTUP_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

    def startup_command():
        # In one-file builds __file__ is temporary. Always target the installed exe.
        if getattr(sys, "frozen", False):
            return f'"{sys.executable}" --background'
        return subprocess.list2cmdline([str(Path(sys.executable).with_name("pythonw.exe")),
                                        str(ASSETS / "main.py"), "--background"])

    def startup_value():
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY) as key:
                return winreg.QueryValueEx(key, "Salati")[0]
        except FileNotFoundError:
            return None

    def set_startup_value(command):
        if command is not None and len(command) > 260:
            raise OSError("The Windows startup command exceeds 260 characters.")
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, STARTUP_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if command is None:
                try:
                    winreg.DeleteValue(key, "Salati")
                except FileNotFoundError:
                    pass
            else:
                winreg.SetValueEx(key, "Salati", 0, winreg.REG_SZ, command)
else:
    from salati_unix import (Counter, DATA, Sound, has_tray, instance, notify, open_page, packaged,
                             set_startup_value, startup_command, startup_value, work_area)
MAC=sys.platform=="darwin"
if not WINDOWS and not MAC:
    os.environ.setdefault("PYSTRAY_BACKEND","xorg")

class Desktop:
    def __init__(self,app,event):
        self.app=app
        self.root=app.root
        self.event=event
        self.store=packaged()
        self.closing = False
        self.exit_requested = threading.Event()
        self.cancelled = threading.Event()
        self.release = None
        self.status = ""
        self.notified = None
        self.busy=False
        self.available=False
        self.ready=False
        self.tip=False
        self.q=queue.SimpleQueue()
        self.icon=None
        if WINDOWS:
            self.root.iconbitmap(default=str(ASSETS/'Salati.ico'))
        elif not MAC:
            self.window_icon=ImageTk.PhotoImage(Image.open(ASSETS/'Salati-logo.png').resize((128,128)),master=self.root)
            self.root.iconphoto(True,self.window_icon)
        else:
            self.root.createcommand("::tk::mac::ReopenApplication",self.restore)
            self.root.createcommand("::tk::mac::Quit",app.close)
        self.root.protocol("WM_DELETE_WINDOW",self.close_window)
        self.root.after(200,self.pump)
        self.root.after(500,self.watch_icon)
        self.counter=Counter(app)
        self.schedule=None
        self.plan(12000)
        self.render()

    def text(self,ar,en):
        return ar if self.ar else en

    def watch_icon(self):
        if self.closing:
            return
        if MAC:
            self.start_icon()
            return
        self.root.after(5000,self.watch_icon)
        thread=getattr(self,"tray_thread",None)
        if not thread or not thread.is_alive():
            self.ready=False
            self.start_icon()
        elif WINDOWS and self.icon.visible:
            from pystray._util import win32
            if not win32.PostMessage(self.icon._hwnd,0x808a,0,0):
                self.ready=False
        elif not WINDOWS:
            icon=self.icon
            host=has_tray()
            docked=getattr(icon,"_systray_manager",True)
            self.ready=bool(host and icon.visible and docked)
            if host and icon.visible and not docked and not getattr(self,"docking",False):
                self.docking=True
                def redock():
                    try:
                        icon.visible=False
                        if not self.closing and self.icon is icon:
                            icon.visible=True
                    finally:
                        self.docking=False
                threading.Thread(target=redock,daemon=True).start()
        if not self.ready and self.root.state()=="withdrawn" and not getattr(self,"starting_tray",True):
            self.root.iconify()
        self.starting_tray=False

    def start_icon(self):
        if self.closing:
            return
        if not WINDOWS:
            if not has_tray():
                return
        import pystray
        def setup(icon):
            if self.closing:
                icon.stop()
                return
            icon.visible=True
            if not WINDOWS:
                self.ready=bool(getattr(icon,'_systray_manager',True))
        def click(icon,item):
            self.q.put(self.restore)
        def quit_app(icon,item):
            self.exit_requested.set()
        def check(icon,item):
            self.q.put(self.open_update)
        class Icon(pystray.Icon):
            if WINDOWS:
                def _message(icon,code,flags,**kwargs):
                    from pystray._util import win32
                    data=win32.NOTIFYICONDATAW(cbSize=ct.sizeof(win32.NOTIFYICONDATAW),
                        hWnd=icon._hwnd,uID=0,uFlags=flags,**kwargs)
                    ok=win32.Shell_NotifyIcon(code,data)
                    if code==win32.NIM_ADD:
                        self.ready=bool(ok) and not self.closing
                    return ok

                def repair(icon,wp,lp):
                    from pystray._util import win32
                    if not self.closing and icon is self.icon and icon.visible:
                        self.ready=bool(icon._message(win32.NIM_MODIFY,0))
                        if not self.ready:
                            icon._show()
                    return 0

            def _on_notify(icon,wparam,lparam):
                if lparam==0x405:
                    self.q.put(self.open_update if self.available else self.restore)
                    return
                return super()._on_notify(wparam,lparam)
        def times():
            rows=[]
            if MAC and self.app.timings:
                next_code=(self.app.next_prayer() or (None,))[0]
                for code,name,clock in self.app.counter_rows():
                    rows.append(pystray.MenuItem(f"{name}    {clock}",None,enabled=False,checked=(lambda item:True) if code==next_code else None))
                rows.append(pystray.Menu.SEPARATOR)
            return rows
        options=lambda:(*times(),
            pystray.MenuItem(lambda item:self.text("فتح صلاتي","Open Salati"),click,default=True),
            pystray.MenuItem(lambda item:self.text("التحديثات","Updates"),check),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(lambda item:self.text("خروج كامل","Exit Salati"),quit_app))
        self.icon=Icon("Salati",Image.open(ASSETS/'Salati.png').convert('RGBA'),"صلاتي | Salati" if WINDOWS or MAC else "Salati",
            pystray.Menu(options) if MAC else pystray.Menu(*options()))
        if WINDOWS:
            self.icon._message_handlers[0x808a]=self.icon.repair
        if MAC:
            # Tk already runs the application loop that menu bar items need.
            self.icon.run_detached(setup)
            return
        # Both the tray loop and its setup worker must be unable to hold Python open.
        self.tray_thread = threading.Thread(target=self.icon.run, args=(setup,),
                                            name="SalatiTray", daemon=True)
        self.tray_thread.start()

    def close_window(self):
        if self.app.committed["keep_running"]:
            self.hide()
        else:
            self.app.close()

    def hide(self):
        if not WINDOWS and not MAC and not has_tray():
            self.ready=False
        if not self.ready:
            self.root.iconify()
            return
        self.root.withdraw()
        if not self.tip:
            self.tip=True
            self.notify(self.text("صلاتي يعمل بالخلفية. اضغط الأيقونة لفتحه، أو انقر باليمين للخروج.","Salati is running. Click to restore or right-click to exit."))
    def notify(self,message):
        if WINDOWS:
            self.icon.notify(message,"صلاتي")
        else:
            notify(message,self.text("صلاتي","Salati"))
    def restore(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.app.update_next()
    def stop(self):
        self.closing = True
        self.counter.stop()
        self.plan(None)
        self.cancelled.set()
        self.ready = False
        if self.icon and not MAC:
            try:
                self.icon.visible = False
            except (OSError, RuntimeError):
                pass
            try:
                self.icon.stop()
            except (OSError, RuntimeError):
                pass

    def pump(self):
        if self.closing:
            return
        if self.exit_requested.is_set():
            self.app.close()
            return
        self.root.after(250,self.pump)
        if self.event and (kernel.WaitForSingleObject(self.event,0)==0 if WINDOWS else self.event.signaled()):
            self.restore()
        while not self.closing and not self.q.empty():
            self.q.get_nowait()()

    @property
    def repo(self):
        return REPOSITORY

    def preferences_changed(self, old):
        self.counter.refresh()
        if self.app.committed["auto_updates"]!=old["auto_updates"]:
            self.plan(250)

    def plan(self,delay):
        if self.schedule:
            self.root.after_cancel(self.schedule)
            self.schedule=None
        if delay and self.app.committed["auto_updates"] and (self.store or self.repo):
            self.schedule=self.root.after(delay,self.periodic)

    def auto_check(self):
        if self.app.committed["auto_updates"] and not self.busy and not self.closing:
            self.run(False,True)

    def periodic(self):
        self.schedule=None
        self.plan(86400000)
        self.auto_check()

    def remember(self,**fields):
        try:
            self.app.persist_fields(**fields)
        except OSError:
            self.status+=self.text(" · تعذر حفظ الحالة"," · Could not save status")

    def notes(self):
        if not self.release:
            return
        w=tk.Toplevel(self.root)
        w.title("Salati "+self.release.tag)
        box=ScrolledText(w,width=56,height=16,wrap="word",padx=14,pady=14,
            font=("Segoe UI",11),bg=self.app.colors["panel"],fg=self.app.colors["text"])
        box.pack(fill="both",expand=True)
        box.tag_configure("body",justify="right" if self.ar else "left")
        box.insert("end",self.release.notes or self.text("لم يضف الناشر تفاصيل.","No release notes supplied."),"body")
        box.configure(state="disabled")

    def open_update(self):
        self.restore()
        self.app.show_page("settings")
        self.app._toggle_card("updates",True)

    def render(self):
        a = self.app
        self.ar = a.language.get()=="ar"
        if self.icon and self.ready:
            self.icon.update_menu()
        if self.store or self.repo:
            if not a.update_button.winfo_manager():
                a.auto_box.pack(before=a.update_info,fill="x",padx=18,pady=4)
                a.update_button.pack(before=a.exit_button,fill="x",padx=18,pady=6,ipady=6)
        else:
            a.auto_box.pack_forget()
            a.update_button.pack_forget()
        lines=[self.text("الإصدار الحالي  ","Current version  ")+VERSION]
        if not self.store:
            lines.append(self.text("آخر إصدار معروف  ","Latest known version  ")+a.committed.get("latest_tag","—"))
        lines.append(self.text("آخر تحقق ناجح  ","Last successful check  ")+a.committed.get("checked_at","—"))
        if self.status:
            lines.append(self.status)
        if self.available and self.release:
            lines.append(self.release.notes[:180])
        a.update_info.configure(text="\n".join(lines))
        for button,visible,title in [
            (a.notes_button,self.available and self.release,self.text("تفاصيل الإصدار","Release notes")),
            (a.download_button,self.available,self.text("تحديث الآن","Update now") if self.store else self.text("تحميل التحديث وتثبيته","Download and install update") if WINDOWS else self.text("فتح صفحة التحميل","Open download page"))]:
            button.configure(text=title,state="disabled" if self.busy else "normal")
            if visible:
                button.pack(before=a.exit_button,fill="x",padx=18,pady=5,ipady=5)
            else:
                button.pack_forget()
        a.update_button.configure(text=self.text("التحقق من التحديثات","Check for updates"),
            state="normal" if (self.store or self.repo) and not self.busy else "disabled")
        a.exit_button.configure(text=self.text("خروج كامل","Exit Salati"))
        a.minimize_button.configure(text=self.text("تشغيل في الخلفية","Run in background"))
        a._render_card("updates")
        if self.available:
            a.cards["updates"][1].configure(text=self.text("التحديثات · متوفر تحديث","Updates · Update available"))

    def run(self,install=False,silent=False):
        if self.closing or self.busy or not (self.store or self.repo):
            return
        if self.store:
            self.busy=True
            self.status=self.text("جارٍ الاتصال بالمتجر…","Connecting to Microsoft Store…")
            self.render()
            def store_work():
                try:
                    rc=subprocess.run([str(Path(sys.executable).with_name("StoreUpdate.exe")),
                        "install" if install else "check"], timeout=1800 if install else 90).returncode
                except (OSError,subprocess.TimeoutExpired):
                    rc=3
                self.q.put(lambda:self.done(rc,silent))
            threading.Thread(target=store_work,daemon=True).start()
            return
        repo, release, token = self.repo, self.release, self.cancelled
        if install:
            if not release or release.repo != repo:
                return
            if not WINDOWS:
                page=f"https://github.com/{repo}/releases/tag/{release.tag}"
                self.status=self.text("فتحنا صفحة التحميل في المتصفح","Opened the download page in your browser") if open_page(page) else page
                self.render()
                return
            prompt=self.text("سيُعاد تشغيل صلاتي بعد التحديث. احفظ تغييراتك أولًا. هل تريد التحديث الآن؟",
                             "Salati will restart after the update. Save your changes first. Update now?")
            if not messagebox.askyesno("صلاتي",prompt,parent=self.root):
                return
            if token.is_set() or self.busy or self.release!=release:
                return
        self.busy = True
        self.status = self.text("جارٍ تنزيل التحديث…","Downloading update…") if install else self.text("جارٍ التحقق من التحديثات…","Checking for updates…")
        self.render()
        def post(fn):
            self.q.put(lambda: None if token.is_set() else fn())
        def work():
            try:
                if install:
                    dest=github_updates.download(release,Path.home()/"AppData"/"Local"/"PrayerDesk"/"Updates",
                            token,lambda p: post(lambda: self.progress(p)))
                    post(lambda: self.launch_installer(dest))
                else:
                    found,tag=github_updates.check(repo, metadata=True)
                    post(lambda: self.checked(found,silent,tag))
            except HTTPError as error:
                code=error.code
                post(lambda: self.failed(install,code))
            except ValueError:
                post(lambda: self.failed(install,"invalid"))
            except Exception:
                post(lambda: self.failed(install))
        threading.Thread(target=work,name="SalatiUpdates",daemon=True).start()

    def progress(self, value):
        self.status = self.text("تنزيل التحديث","Downloading update")+f"  {value}%"
        self.app.update_info.configure(text=self.status)

    def checked(self, release, silent, tag=None):
        self.remember(latest_tag=tag or (release.tag if release else VERSION),
                      checked_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        self.release = release
        self.done(10 if release else 0,silent)

    def failed(self, install, code=None):
        self.busy=False
        self.status = (self.text("تعذّر تنزيل التحديث أو التحقق منه. لم تُثبّت أي ملفات.","Download or verification failed. Nothing installed.")
                       if install else self.text("تعذّر الاتصال بـ GitHub. تحقق من الإنترنت وحاول لاحقاً.","Cannot reach GitHub. Check your internet connection and retry."))
        if not install:
            if code==404:
                self.status=self.text("لم يُعثر على إصدار مستقر منشور أو تعذّر الوصول للمستودع.","No published stable release found or repository unavailable.")
            elif code=="invalid":
                self.status=self.text("بيانات الإصدار أو ملف التثبيت غير مكتملة.","Invalid release data or missing verified installer.")
            elif code:
                self.status+=f" (HTTP {code})"
        self.render()

    def launch_installer(self, path):
        if self.closing or self.exit_requested.is_set():
            return
        args = [str(path), "/SP-", "/SILENT", "/NORESTART", "/NORESTARTAPPLICATIONS", "/SALATIUPDATE=1"]
        try:
            subprocess.Popen(args, env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
        except OSError:
            self.failed(True)
            return
        self.app.close()

    def done(self,rc,silent):
        self.busy=False
        self.available=rc==10
        tag = " "+self.release.tag if self.release else ""
        self.status={0:self.text("أنت تستخدم أحدث إصدار","Up to date"),
                     10:self.text("يتوفر تحديث جديد","Salati update available")+tag,
                     11:self.text("اكتمل التحديث، أعد فتح التطبيق","Update complete. Reopen Salati."),
                     4:self.text("لم يكتمل التحديث","Update cancelled or incomplete")}.get(
                        rc,self.text("تعذّر الاتصال بالمتجر. حاول لاحقًا.","Store unavailable. Try again later."))
        self.render()
        if self.store and rc in (0,10):
            self.remember(checked_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            self.render()
        if not self.available:
            return
        identity=self.repo+"@"+tag.strip().lstrip("v")
        seen=self.notified==identity or (not self.store and self.app.committed.get("notified_release")==identity)
        if seen and (silent or not self.store):
            return
        self.notified=identity
        summary=""
        if self.release and self.release.notes:
            summary=next((line.strip(" #*-") for line in self.release.notes.splitlines() if line.strip()),"")
            if len(summary)>150:
                summary=summary[:147]+"…"
        message=self.status+("\n"+summary if summary else "")
        if (self.ready or not WINDOWS) and not seen:
            try:
                self.notify(message)
                if not self.store:
                    self.remember(notified_release=identity)
            except (RuntimeError,OSError):
                pass
        if self.root.state() not in ("withdrawn","iconic"):
            if self.store:
                if messagebox.askyesno("صلاتي",self.status+self.text("، هل تريد التحديث الآن؟"," · Update now?"),parent=self.root):
                    self.run(True)
            elif silent and messagebox.askyesno("صلاتي",message+"\n\n"+self.text("هل تريد عرض تفاصيل التحديث؟","View release details?"),parent=self.root):
                self.open_update()
