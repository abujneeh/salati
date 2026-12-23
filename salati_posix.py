"""Portable desktop integration. No registry, Windows updater or hidden orphan window."""
import sys, os, time, subprocess, shutil, plistlib, tempfile, threading, webbrowser
from pathlib import Path
import tkinter as tk
import salati_windows as common
from panel_model import PanelCounter
from native_panel import LinuxPanel,MacPanel
MAC=sys.platform=="darwin"
CONFIG=Path.home()/"Library/Application Support" if MAC else Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config")
APP_DIR=CONFIG/"Salati"
START=(Path.home()/"Library/LaunchAgents/io.github.abujneeh.salati.plist" if MAC
       else CONFIG/"autostart/salati.desktop")

def packaged():return False

def instance(*, activate=True):
    import fcntl
    APP_DIR.mkdir(parents=True,exist_ok=True,mode=0o700)
    lock=(APP_DIR/"instance").open("a+")
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        if activate:(APP_DIR/"activate").touch()
        return None
    (APP_DIR/"activate").unlink(missing_ok=True)
    return lock

def startup_value():
    try:return START.read_bytes()
    except FileNotFoundError:return None

def startup_command():
    args=[sys.executable]
    if not getattr(sys,"frozen",False):
        args.append(str(common.ASSETS/"main.py"))
    args.append("--background")
    if MAC:
        return plistlib.dumps(dict(Label="io.github.abujneeh.salati",ProgramArguments=args,RunAtLoad=True))
    def quote(s):
        if '\n' in s or '\r' in s:raise OSError("Invalid path")
        for c in ('\\','"','`','$'):
            s=s.replace(c,'\\'+c)
        return '"'+s.replace('\\','\\\\').replace('%','%%')+'"'
    return ('[Desktop Entry]\nType=Application\nName=Salati\nExec='+' '.join(map(quote,args))+'\n').encode()

def set_startup_value(cmd):
    if cmd is None:START.unlink(missing_ok=True)
    else:
        START.parent.mkdir(exist_ok=True,parents=True)
        START.write_bytes(cmd)

class Audio:
    SND_FILENAME,SND_ASYNC,SND_NODEFAULT,SND_MEMORY=1,2,4,8
    def __init__(self):
        self.player=next((shutil.which(n) for n in (["afplay"] if MAC else ["paplay","aplay"]) if shutil.which(n)),None)
        self.proc=None
        self.guard=threading.Lock()
    def PlaySound(self,sound,flags):
        with self.guard:
            if self.proc and self.proc.poll() is None:
                self.proc.terminate()
            if sound is None or not self.player:return
            tmp=None
            if isinstance(sound,bytes):
                with tempfile.NamedTemporaryFile(suffix=".wav",delete=False) as f:
                    f.write(sound)
                    tmp=sound=f.name
            try:
                self.proc=subprocess.Popen([self.player,sound],stderr=subprocess.DEVNULL)
            except OSError:
                if tmp:Path(tmp).unlink(missing_ok=True)
                return
            def reap(proc):
                proc.wait()
                if tmp:Path(tmp).unlink(missing_ok=True)
            threading.Thread(target=reap,args=(self.proc,),daemon=True).start()
audio=Audio()

class Desktop(common.Desktop):
    def window_icon(self):
        self.panel=None
        self.photo=tk.PhotoImage(file=str(common.ASSETS/"Salati.png"))
        self.root.iconphoto(True,self.photo)
        if MAC:
            self.root.createcommand("::tk::mac::ReopenApplication",self.restore)
            self.root.createcommand("::tk::mac::Quit",self.app.close)

    def make_counter(self,app):
        return PanelCounter(app,self.display)

    def display(self,model):
        if not MAC and not self.closing:
            self.root.title(("صلاتي" if model[2] else "Salati")+("  |  "+model[0] if model[0] else ""))
        if self.panel and not self.closing:
            self.panel.show(model)

    def start_icon(self):
        if self.closing:return
        try:
            self.panel=(MacPanel if MAC else LinuxPanel)(self)
            self.counter.last=None
            self.counter.refresh()
        except Exception as exc:
            self.ready=False
            print("Panel unavailable:",exc,file=sys.stderr)
        self.root.after(2000,self.ensure_visible)

    def ensure_visible(self):
        if not self.closing and not self.ready and self.root.state()=="withdrawn":
            self.root.deiconify()
            self.root.iconify()

    def hide(self):
        if self.ready:self.root.withdraw()
        else:self.root.iconify()

    def pump(self):
        if self.closing:return
        flag=APP_DIR/"activate"
        if flag.exists():
            flag.unlink(missing_ok=True)
            self.restore()
        while not self.closing and not self.q.empty():
            self.q.get_nowait()()
        if not self.closing:self.root.after(350,self.pump)

    def stop(self):
        super().stop()
        if self.panel:self.panel.close()
        if self.event:self.event.close()
        audio.PlaySound(None,0)

    def render(self):
        super().render()
        self.app.download_button.configure(text=self.text("عرض الإصدار الرسمي","View release"))
        self.counter.refresh()

    def run(self,install=False,silent=False):
        if install:
            if self.release and self.release.repo==self.repo:
                webbrowser.open(f"https://github.com/{self.repo}/releases/tag/{self.release.tag}")
            return
        super().run(False,silent)

    def done(self,rc,silent):
        ready=self.ready
        self.ready=False
        try:super().done(rc,silent)
        finally:self.ready=ready
        if self.release and self.available:
            key=self.repo+"@"+self.release.tag.lstrip("v")
            if self.app.committed.get("notified_release")!=key:
                if shutil.which("notify-send") and not MAC:
                    subprocess.Popen(["notify-send","Salati",self.status])
                self.remember(notified_release=key)
