"""Native system menus on the Tk main thread."""
from pathlib import Path
import sys
ASSETS=Path(__file__).resolve().parent

def actions(owner,model):
    title,rows,ar=model
    if title:
        yield title,None
        for row in rows:
            yield row,None
        yield "",None
    yield ("فتح صلاتي" if ar else "Open Salati"),owner.restore
    yield ("التحديثات" if ar else "Updates"),owner.open_update
    yield ("خروج كامل" if ar else "Quit Salati"),owner.app.close

class LinuxPanel:
    def __init__(self,owner):
        import gi
        gi.require_version("Gtk","3.0")
        gi.require_version("AyatanaAppIndicator3","0.1")
        from gi.repository import GLib,Gtk,AyatanaAppIndicator3 as AI
        if not Gtk.init_check()[0]:
            raise RuntimeError("No GTK display")
        self.owner,self.Gtk,self.AI=owner,Gtk,AI
        self.loop=GLib.MainContext.default()
        self.item=AI.Indicator.new("salati",str(ASSETS/"Salati.png"),AI.IndicatorCategory.APPLICATION_STATUS)
        self.item.connect("connection-changed",self.connection)
        self.menu=None
        self.pump()

    def connection(self,indicator,connected):
        self.owner.ready=bool(connected)
        if not connected and not self.owner.closing:
            self.owner.root.after(1500,self.owner.ensure_visible)

    def pump(self):
        if self.owner.closing:return
        for i in range(16):
            if not self.loop.pending():break
            self.loop.iteration(False)
        self.owner.root.after(100,self.pump)

    def show(self,model):
        menu=self.Gtk.Menu()
        for label,action in actions(self.owner,model):
            item=self.Gtk.MenuItem.new_with_label(label) if label else self.Gtk.SeparatorMenuItem()
            if action:
                item.connect("activate",lambda _,fn=action:self.owner.q.put(fn))
            else:item.set_sensitive(False)
            menu.append(item)
        menu.show_all()
        self.item.set_menu(menu)
        self.item.set_label(model[0],"")
        self.item.set_status(self.AI.IndicatorStatus.ACTIVE)
        self.menu=menu

    def close(self):
        self.item.set_status(self.AI.IndicatorStatus.PASSIVE)

class MacPanel:
    def __init__(self,owner):
        import AppKit as kit
        self.owner,self.kit=owner,kit
        class SalatiMenuHandler(kit.NSObject):
            def selected_(handler,sender):
                owner.q.put(handler.mapping[sender.tag()])
        self.target=SalatiMenuHandler.alloc().init()
        self.bar=kit.NSStatusBar.systemStatusBar()
        self.item=self.bar.statusItemWithLength_(kit.NSVariableStatusItemLength)
        owner.ready=True

    def show(self,model):
        menu=self.kit.NSMenu.alloc().initWithTitle_("Salati")
        menu.setAutoenablesItems_(False)
        self.target.mapping={}
        for i,(label,action) in enumerate(actions(self.owner,model)):
            if not label:
                menu.addItem_(self.kit.NSMenuItem.separatorItem())
                continue
            entry=self.kit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(label,"selected:" if action else None,"")
            entry.setEnabled_(bool(action))
            if action:
                entry.setTarget_(self.target)
                entry.setTag_(i)
                self.target.mapping[i]=action
            menu.addItem_(entry)
        self.item.button().setTitle_("☾  "+model[0] if model[0] else "☾")
        self.item.setMenu_(menu)
        app=self.kit.NSApplication.sharedApplication()
        app.dockTile().setBadgeLabel_(model[0] or None)
        self.dock_menu=menu.copy()
        self.menu=menu

    def close(self):
        self.kit.NSApplication.sharedApplication().dockTile().setBadgeLabel_(None)
        self.bar.removeStatusItem_(self.item)

