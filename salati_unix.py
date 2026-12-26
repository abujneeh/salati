"""Linux and macOS counterparts of the Windows services Salati uses."""
import os
import plistlib
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from panel_unix import Counter  # noqa: F401  re-exported for the desktop module

ASSETS = Path(__file__).resolve().parent
MAC = sys.platform == "darwin"
if MAC:
    DATA = Path.home() / "Library" / "Application Support" / "Salati"
else:
    DATA = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "salati"
LABEL = "io.github.abujneeh.salati"
if getattr(sys, "frozen", False):
    # A standalone build cannot rely on the certificate folder of the machine that built it.
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())


def packaged():
    return False


class Activation:
    """A second launch connects here and asks the first one to open."""
    def __init__(self, listener):
        self.listener = listener
        self.asked = threading.Event()
        threading.Thread(target=self._listen, name="SalatiActivation", daemon=True).start()

    def _listen(self):
        while True:
            try:
                client, _ = self.listener.accept()
                with client:
                    client.settimeout(1)
                    if client.recv(8) == b"open":
                        self.asked.set()
            except TimeoutError:
                continue
            except OSError:
                return

    def signaled(self):
        if self.asked.is_set():
            self.asked.clear()
            return True
        return False

    def close(self):
        self.listener.close()


def _socket_path():
    # Unix socket paths have a short limit, so avoid deep home folders.
    folder = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
    return Path(folder) / f"salati-{os.getuid()}.sock"


def instance(*, activate=True):
    path = _socket_path()
    probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    probe.settimeout(1)
    try:
        probe.connect(str(path))
        if activate:
            probe.sendall(b"open")
        return None
    except OSError:
        pass
    finally:
        probe.close()
    try:
        path.unlink(missing_ok=True)
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(str(path))
        os.chmod(path, 0o600)
        listener.listen(4)
        return Activation(listener)
    except OSError:
        return False


def program():
    # An AppImage mounts itself on a temporary path, so point at the real file.
    if os.environ.get("APPIMAGE"):
        return [os.environ["APPIMAGE"]]
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable, str(ASSETS / "main.py")]


def startup_command():
    return shlex.join([*program(), "--background"])


def _startup_file():
    if MAC:
        return Path.home() / "Library" / "LaunchAgents" / (LABEL + ".plist")
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "autostart" / "salati.desktop"


def startup_value():
    try:
        content = _startup_file().read_bytes()
    except FileNotFoundError:
        return None
    if MAC:
        try:
            return shlex.join(plistlib.loads(content)["ProgramArguments"])
        except (ValueError, KeyError, TypeError) as error:
            raise OSError(str(error)) from error
    for line in content.decode("utf-8", "replace").splitlines():
        if line.startswith("Exec="):
            return line[5:]
    return None


def set_startup_value(command):
    path = _startup_file()
    if command is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    if MAC:
        path.write_bytes(plistlib.dumps({"Label": LABEL, "ProgramArguments": shlex.split(command), "RunAtLoad": True}))
    else:
        path.write_text("[Desktop Entry]\nType=Application\nName=Salati\nName[ar]=صلاتي\n"
                        f"Exec={command}\nTerminal=false\nX-GNOME-Autostart-enabled=true\n", encoding="utf-8")


def clean_environment():
    """System programs must not load the libraries bundled with Salati."""
    env = dict(os.environ)
    env.pop("SSL_CERT_FILE", None)
    for name in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
        original = env.pop(name + "_ORIG", None)
        env.pop(name, None)
        if original:
            env[name] = original
    return env


def notify(message, title):
    if MAC:
        script = "on run argv\ndisplay notification (item 1 of argv) with title (item 2 of argv)\nend run"
        command = ["osascript", "-e", script, message, title]
    else:
        command = ["notify-send", "--app-name=Salati", title, message]
    try:
        subprocess.Popen(command, env=clean_environment(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def open_page(url):
    try:
        subprocess.Popen(["open" if MAC else "xdg-open", url], env=clean_environment(),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def has_tray():
    if MAC:
        return True
    try:
        from panel_unix import screen
        return screen().has_tray()
    except Exception:
        return False


def work_area():
    from panel_unix import screen
    return screen().work()


class Sound:
    """The part of winsound that Salati uses."""
    SND_ASYNC, SND_NODEFAULT, SND_MEMORY, SND_FILENAME = 1, 2, 4, 0x20000
    PLAYERS = (["afplay"],) if MAC else (["pw-play"], ["paplay"], ["aplay", "-q"], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"])
    current = None

    @classmethod
    def PlaySound(cls, sound, flags):
        if sound is None or flags & cls.SND_ASYNC:
            with cls.lock:
                cls.generation+=1
                generation=cls.generation
                if cls.current and cls.current.poll() is None:
                    try:
                        cls.current.terminate()
                    except ProcessLookupError:
                        pass
                cls.current=None
            if sound is None:
                return
            if not any(shutil.which(cmd[0]) for cmd in cls.PLAYERS):
                raise RuntimeError("No audio player available")
            threading.Thread(target=cls._play,args=(sound,flags,generation),daemon=True).start()
            return
        cls._play(sound,flags,None)

    lock=threading.Lock()
    generation=0

    @classmethod
    def _play(cls,sound,flags,generation):
        temporary=None
        if flags & cls.SND_MEMORY:
            with tempfile.NamedTemporaryFile(suffix=".wav",delete=False) as out:
                out.write(sound)
            temporary=sound=out.name
        try:
            for player in cls.PLAYERS:
                if not shutil.which(player[0]):
                    continue
                with cls.lock:
                    if generation is not None and generation!=cls.generation:
                        return
                    try:
                        process=subprocess.Popen([*player,sound],env=clean_environment(),
                            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    except OSError:
                        continue
                    if generation is not None:
                        cls.current=process
                if process.wait()==0:
                    return
            if generation is None:
                raise RuntimeError("No audio player available")
        finally:
            if temporary:
                Path(temporary).unlink(missing_ok=True)
