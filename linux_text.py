"""Arabic display for Tk 8.6/X11. Keep logical strings in app state and native GTK."""
import ctypes as c
import tkinter as tk
from tkinter import ttk
from functools import lru_cache
import re

_bidi=c.CDLL("libfribidi.so.0").fribidi_log2vis
_bidi.argtypes=[c.c_wchar_p,c.c_int,c.POINTER(c.c_uint32),c.c_wchar_p,c.c_void_p,c.c_void_p,c.c_void_p]
_bidi.restype=c.c_int
_ar=re.compile("[\u0600-\u06ff]")

@lru_cache(maxsize=8192)
def visual(text):
    if not isinstance(text,str) or not _ar.search(text):return text
    lines=[]
    for line in text.split("\n"):
        buffer=c.create_unicode_buffer(len(line)+1)
        direction=c.c_uint32(0x40)
        success=_bidi(line,len(line),c.byref(direction),buffer,None,None,None)
        lines.append(buffer.value.replace("\ufeff","") if success else line)
    return "\n".join(lines)

class Styled:
    def _options(self,cnf,kw=None):
        opts=list(super()._options(cnf,kw))
        for i in range(0,len(opts),2):
            if opts[i]=="-text":
                self.logical_text=opts[i+1]
                opts[i+1]=visual(opts[i+1])
        return tuple(opts)

    def cget(self,key):
        if key=="text" and hasattr(self,"logical_text"):return self.logical_text
        return super().cget(key)
    __getitem__=cget

class Label(Styled,tk.Label):pass
class Button(Styled,tk.Button):pass
class Checkbutton(Styled,tk.Checkbutton):pass

class Canvas(tk.Canvas):
    def create_text(self,*args,**kw):
        text=kw.get("text","")
        kw["text"]=visual(text)
        ident=super().create_text(*args,**kw)
        if not hasattr(self,"texts"):self.texts={}
        self.texts[ident]=text
        return ident
    def delete(self,*args):
        if hasattr(self,"texts"):
            for tag in args:
                if tag=="all":self.texts.clear()
                else:
                    for i in self.find_withtag(tag):self.texts.pop(i,None)
        return super().delete(*args)
    def itemcget(self,tag,key):
        if key=="text" and hasattr(self,"texts"):
            for i in self.find_withtag(tag):
                if i in self.texts:return self.texts[i]
        return super().itemcget(tag,key)

class Combobox(ttk.Combobox):
    def __init__(self,master=None,**kw):
        self.names={}
        self.var=kw.get("textvariable")
        if self.var:
            self.shown=tk.StringVar(master,value=visual(self.var.get()))
            kw['textvariable']=self.shown
            self.in_change=False
            self.var.trace_add("write",self.render_var)
            self.shown.trace_add("write",self.edit_var)
        super().__init__(master,**kw)

    def render_var(self,*args):
        if not self.in_change:self.shown.set(visual(self.var.get()))

    def edit_var(self,*args):
        self.in_change=True
        try:
            value=self.shown.get()
            if value!=visual(self.var.get()):
                self.var.set(self.names.get(value,value))
        finally:self.in_change=False

    def _options(self,cnf,kw=None):
        for settings in (cnf,kw):
            if isinstance(settings,dict) and 'values' in settings:
                self.original=tuple(settings['values'])
                self.names={visual(s):s for s in self.original}
                settings['values']=tuple(visual(s) for s in self.original)
        return super()._options(cnf,kw)

    def cget(self,key):
        if key=="values" and hasattr(self,"original"):return tuple(map(str,self.original))
        return super().cget(key)
    __getitem__=cget
    def get(self):
        value=super().get()
        return self.names.get(value,value)
    def set(self,value):super().set(visual(value))
