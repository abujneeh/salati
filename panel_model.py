"""Shared panel data. Local time is supplied by PrayerDesk, including tomorrow's Fajr."""
from math import ceil

class PanelCounter:
    def __init__(self, app, display):
        self.app, self.display = app,display
        self.last = None
        self.key = None

    def stop(self):
        self.key=None
        self.publish(("", (), self.app.language.get()=="ar"))

    def publish(self, model):
        if self.last != model:
            self.last=model
            self.display(model)

    def refresh(self):
        self.key=None
        self.tick()

    def tick(self):
        a=self.app
        if not a.committed['counter'] or not a.timings:
            self.stop()
            return
        now=a.now_for_location()
        ar=a.language.get()=="ar"
        key=(int(now.timestamp()//60),str(now.tzinfo),ar,a.committed['remaining'],
             tuple(a.timings.items()),id(a.tomorrow))
        if key==self.key:
            return
        item=a.next_prayer()
        if not item:
            self.stop()
            return
        code,title,target=item
        if key[3]:
            minutes=max(1,ceil((target.timestamp()-now.timestamp())/60))
            title+=f"  ·  {minutes} د" if ar else f"  ·  {minutes} min"
        rows=tuple(("●  " if k==code else "")+name+"    "+clock for k,name,clock in a.counter_rows())
        self.publish((title,rows,ar))
        self.key=key
