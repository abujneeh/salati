"""Tk differences on Linux and macOS. Windows uses tkinter directly."""
import ctypes
import re
import sys
import tkinter
import unicodedata
from functools import lru_cache
from pathlib import Path
from tkinter import Label

ASSETS = Path(__file__).resolve().parent
LINUX = sys.platform.startswith("linux")
MAC = sys.platform == "darwin"
FAMILY = "Vazirmatn"
ARABIC = re.compile("[\u0600-\u06ff\ufb50-\ufdff\ufe70-\ufefc]")


def register_fonts():
    """Make the bundled font available to this process only."""
    paths = [ASSETS / f"{FAMILY}-{weight}.ttf" for weight in ("Regular", "Bold")]
    try:
        if LINUX:
            fc = ctypes.CDLL("libfontconfig.so.1")
            fc.FcConfigAppFontAddFile.argtypes = (ctypes.c_void_p, ctypes.c_char_p)
            return all([fc.FcConfigAppFontAddFile(None, str(p).encode()) for p in paths])
        cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        ct = ctypes.CDLL("/System/Library/Frameworks/CoreText.framework/CoreText")
        cf.CFURLCreateFromFileSystemRepresentation.restype = ctypes.c_void_p
        cf.CFURLCreateFromFileSystemRepresentation.argtypes = (ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_bool)
        cf.CFRelease.argtypes = (ctypes.c_void_p,)
        ct.CTFontManagerRegisterFontsForURL.argtypes = (ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p)
        ct.CTFontManagerRegisterFontsForURL.restype = ctypes.c_bool
        done = []
        for path in paths:
            raw = str(path).encode()
            url = cf.CFURLCreateFromFileSystemRepresentation(None, raw, len(raw), False)
            done.append(ct.CTFontManagerRegisterFontsForURL(url, 1, None))
            cf.CFRelease(url)
        return all(done)
    except (OSError, AttributeError):
        return False


def _letter_forms():
    """Joined shapes from Unicode: letter -> isolated, final, initial, medial."""
    order = {"<isolated>": 0, "<final>": 1, "<initial>": 2, "<medial>": 3}
    letters, pairs = {}, {}
    for code in range(0xFE80, 0xFEFD):
        kind, *base = unicodedata.decomposition(chr(code)).split()
        table = letters if len(base) == 1 else pairs
        table.setdefault("".join(chr(int(b, 16)) for b in base), [None] * 4)[order[kind]] = chr(code)
    letters["\u0640"] = ["\u0640"] * 4
    return letters, pairs


LETTERS, LAM_ALEF = _letter_forms()


def join_letters(text):
    out, joined = [], None  # index of the last letter that can connect forward
    i = 0
    while i < len(text):
        char, forms, step = text[i], LETTERS.get(text[i]), 1
        if char == "\u0644" and text[i:i+2] in LAM_ALEF:
            forms, step = LAM_ALEF[text[i:i+2]], 2
        if forms is None:
            out.append(char)
            if not unicodedata.combining(char):
                joined = None
        else:
            linked = joined is not None and forms[1] is not None
            if linked:
                at, before = joined
                out[at] = before[3 if out[at] == before[1] else 2]
            out.append(forms[1] if linked else forms[0])
            joined = (len(out)-1, forms) if forms[2] is not None else None
        i += step
    return "".join(out)


@lru_cache(maxsize=20000)
def visual(text):
    """X11 Tk neither joins Arabic letters nor orders them right to left."""
    from bidi.algorithm import get_display
    return "\n".join(get_display(join_letters(line), base_dir="R") if ARABIC.search(line) else line
                     for line in text.split("\n"))


class Interpreter:
    """Pass Tk calls through, translating fonts and, on X11, Arabic text."""
    RAW = {"bind", "image", "wm", "send", "after", "event", "clipboard", "rename", "package", "source", "eval"}
    WRAPPING = {"label", "button", "checkbutton"}

    def __init__(self, tk):
        self._tk = tk
        self._logical = {}
        self._labels = {}

    def __getattr__(self, name):
        return getattr(self._tk, name)

    def _show(self, value):
        if not LINUX or not isinstance(value, str) or not ARABIC.search(value):
            return value
        shown = visual(value)
        self._logical[shown] = value
        return shown

    def _read(self, value):
        if isinstance(value, str):
            return self._logical.get(value, value)
        if isinstance(value, tuple):
            return tuple(self._read(v) for v in value)
        return value

    def _font(self, value):
        if isinstance(value, tuple) and value:
            return (self._font(value[0]), *value[1:])
        if isinstance(value, str):
            return re.sub(r"\{Segoe UI\}|\bTahoma\b|^Segoe UI$" + (r"|\bGeorgia\b" if LINUX else ""), FAMILY, value)
        return value

    def _wrapped(self, text, font, width):
        lines = []
        for paragraph in text.split("\n"):
            line = ""
            for word in paragraph.split(" "):
                trial = f"{line} {word}" if line else word
                if line and int(self._tk.call("font", "measure", font, visual(trial))) > width:
                    lines.append(line)
                    trial = word
                line = trial
            lines.append(line)
        return "\n".join(lines)

    def _label(self, path, args, start):
        """Wrap before reordering, otherwise the last words land on the first line."""
        state = self._labels.setdefault(path, {"-text": "", "-wraplength": 0, "-font": "TkDefaultFont"})
        options = dict(zip(args[start::2], args[start+1::2]))
        touched = [k for k in state if k in options]
        if not touched:
            return args
        for key in touched:
            state[key] = self._read(options[key]) if key == "-text" else self._font(options[key])
        try:
            width = int(float(str(state["-wraplength"])))
        except ValueError:
            return args
        text = str(state["-text"])
        if not ARABIC.search(text):
            return args
        options["-text"] = self._wrapped(text, state["-font"], width) if width > 0 else text
        options["-wraplength"] = 0
        return args[:start] + tuple(v for pair in options.items() for v in pair)

    def call(self, *args):
        if len(args) == 1 and isinstance(args[0], tuple):
            args = args[0]
        command = str(args[0])
        if command in self.RAW:
            return self._tk.call(*args)
        if LINUX and len(args) > 2:
            if command in self.WRAPPING:
                args = self._label(str(args[1]), args, 2)
            elif command in self._labels and args[1] == "configure" and len(args) > 3:
                args = self._label(command, args, 2)
            elif command in self._labels and args[1] == "cget" and args[2] in ("-text", "-wraplength"):
                return self._labels[command][args[2]]
            elif command == "tk_messageBox":
                args = tuple(self._wrapped(v, "TkDefaultFont", 420) if i and args[i-1] == "-message" and ARABIC.search(str(v)) else v
                             for i, v in enumerate(args))
        out = []
        for i, value in enumerate(args):
            before = args[i-1] if i else None
            if before in ("-font", "-family") or str(before).endswith(("Font", ".font")):
                value = self._font(value)
            elif command == "font" and isinstance(value, (str, tuple)) and i == 2:
                value = self._font(value)
            elif before == "-values" and LINUX:
                value = tuple(self._show(v) for v in self._tk.splitlist(value))
            elif i:
                value = tuple(self._show(v) for v in value) if isinstance(value, tuple) else self._show(value)
            out.append(value)
        return self._read(self._tk.call(*out))

    def globalsetvar(self, name, value):
        return self._tk.globalsetvar(name, self._show(value))

    def globalgetvar(self, name):
        return self._read(self._tk.globalgetvar(name))


if LINUX:
    def _window_state(self, newstate=None, original=tkinter.Wm.wm_state):
        if newstate == "zoomed":
            self.attributes("-zoomed", True)
            return ""
        return original(self, newstate)

    tkinter.Wm.state = tkinter.Wm.wm_state = _window_state


class Tk(tkinter.Tk):
    def __init__(self, *args, **kwargs):
        register_fonts()
        kwargs.setdefault("className", "Salati")
        super().__init__(*args, **kwargs)
        self.tk = Interpreter(self.tk)
        for name in ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkCaptionFont", "TkMenuFont"):
            self.tk.call("font", "configure", name, "-family", FAMILY)
        if LINUX:
            # X11 draws a light focus frame around flat buttons by default.
            for kind in ("Button", "Checkbutton"):
                self.option_add(f"*{kind}.highlightThickness", 0)
            for event, delta in (("<Button-4>", 120), ("<Button-5>", -120)):
                self.bind_all(event, lambda e, d=delta: self._wheel(e, d))
                # Scrolling the page must not change a saved choice.
                for kind in ("TCombobox", "TScale"):
                    self.bind_class(kind, event, lambda e, d=delta: self._wheel(e, d) or "break")

    def _wheel(self, event, delta):
        handler = getattr(self, "wheel_handler", None)
        if handler and event.widget.winfo_class() not in ("Listbox", "Text"):
            event.delta = delta
            return handler(event)


class FlatButton(Label):
    """Aqua ignores colors on native buttons, so draw the same flat button as Windows."""
    def __init__(self, master=None, **options):
        self._command = options.pop("command", None)
        self._active = (options.pop("activebackground", None), options.pop("activeforeground", None))
        options["cursor"] = "pointinghand"
        super().__init__(master, takefocus=1, **options)
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<space>", lambda e: self.invoke())

    def _hover(self, on):
        if on and str(self["state"]) != "disabled" and not hasattr(self, "_rest"):
            self._rest = self["bg"], self["fg"]
            super().configure(bg=self._active[0] or self._rest[0], fg=self._active[1] or self._rest[1])
        elif not on and hasattr(self, "_rest"):
            bg, fg = self._rest
            del self._rest
            super().configure(bg=bg, fg=fg)

    def _release(self, event):
        if 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self.invoke()

    def invoke(self):
        if self._command and str(self["state"]) != "disabled":
            return self._command()

    def configure(self, cnf=None, **options):
        options = {**(cnf or {}), **options} if isinstance(cnf, dict) or cnf is None else options
        if not options and not isinstance(cnf, dict):
            return super().configure(cnf)
        if "command" in options:
            self._command = options.pop("command")
        self._active = (options.pop("activebackground", self._active[0]), options.pop("activeforeground", self._active[1]))
        options.pop("cursor", None)
        if hasattr(self, "_rest") and ("bg" in options or "fg" in options):
            self._rest = options.get("bg", self._rest[0]), options.get("fg", self._rest[1])
        return super().configure(**options) if options else None

    config = configure


Button = FlatButton if MAC else tkinter.Button


def edit_right_to_left(entry, variable):
    """X11 entries cannot show joined Arabic while typing, so edit the logical text."""
    if not LINUX:
        return

    def key(event):
        if event.state & 0x4 or event.keysym in ("Tab", "Return", "Escape", "Up", "Down", "ISO_Left_Tab", "KP_Enter"):
            return None
        text = variable.get()
        try:
            whole = bool(entry.selection_present())
        except tkinter.TclError:
            whole = False
        if event.keysym in ("BackSpace", "Delete"):
            text = "" if whole else text[:-1]
        elif event.char and event.char.isprintable():
            text = ("" if whole else text) + event.char
        else:
            return "break" if ARABIC.search(text) else None
        variable.set(text)
        entry.selection_clear()
        entry.icursor(0 if ARABIC.search(text) else "end")
        return "break"

    entry.bind("<Key>", key)


def overlay_background(overlay, fallback):
    """Return a canvas color that lets the rounded banner float on the desktop."""
    if MAC:
        try:
            overlay.attributes("-transparent", True)
            return "systemTransparent"
        except tkinter.TclError:
            pass
    return fallback


def round_corners(window, width, height, radius):
    """Clip an X11 window to a rounded rectangle."""
    if not LINUX:
        return
    try:
        from panel_unix import screen
        screen().shape(window.winfo_id(), width, height, radius)
    except Exception:
        pass
