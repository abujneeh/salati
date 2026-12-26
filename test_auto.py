from unittest.mock import patch
import unittest,tempfile
import main as m
import auto_location as a
from pathlib import Path
class LocationTests(unittest.TestCase):
 def setUp(self):
  folder=Path(self.enterContext(tempfile.TemporaryDirectory()))
  self.enterContext(patch.multiple(m,APP_DIR=folder,SETTINGS_FILE=folder/'test.json'))
  self.enterContext(patch.object(m.PrayerDesk,'fetch_today'))
  self.enterContext(patch.object(a,'windows_fix',side_effect=OSError))
  self.ip=self.enterContext(patch.object(a,'network_fix',side_effect=OSError))
  self.root=m.Tk();self.root.attributes('-alpha',0)
  self.addCleanup(self.root.destroy)
  self.addCleanup(lambda:[self.root.after_cancel(x) for x in self.root.tk.splitlist(self.root.tk.call("after","info"))])
  self.errors=[]
  self.root.report_callback_exception=lambda *e:self.errors.append(str(e))
 def wait(self,app):
  # Wait for the asynchronous location lookup, including the consent retry.
  deadline=self.root.after(8000,self.root.quit)
  def poll():
   if app.locating or (app.auto_place.get() and not app.loc_seq):
    self.root.after(40,poll)
   else:
    self.root.quit()
  self.root.after(220,poll)
  self.root.mainloop()
  self.root.after_cancel(deadline)
  self.assertFalse(app.locating)
  self.assertFalse(self.errors)
 def test_denied(self):
  with patch.object(m.PrayerDesk,'ask_ip',return_value=False):
   app=m.PrayerDesk(self.root);self.wait(app)
   self.ip.assert_not_called()
   self.assertEqual(app.current_page,'settings')
   self.assertFalse(app.timings)
   self.assertFalse(app.city_api())
 def test_manual(self):
  m.save_settings(dict(city='Jeddah',country='Saudi Arabia',auto_location=True,ip_location=True))
  app=m.PrayerDesk(self.root);self.wait(app)
  self.assertTrue(app.loc_error)
  self.assertEqual(app.city_api(),'Jeddah')
  app.country.set('Japan');app.update_city_options(True);app.city.set('Tokyo');app.refresh()
  self.assertEqual(m.load_settings()['city'],'Tokyo')
  self.assertFalse(m.load_settings()['auto_location'])
 def test_approved_ip(self):
  self.ip.side_effect=None
  self.ip.return_value=(21.49,39.18,'SA','Jeddah')
  with patch.object(m.PrayerDesk,'ask_ip',return_value=True):
   app=m.PrayerDesk(self.root);self.wait(app)
  self.ip.assert_called_once()
  saved=m.load_settings()
  self.assertEqual((saved['city'],saved['country'],saved['location_source']),('Jeddah','Saudi Arabia','ip'))
  self.assertIn('UTC',app.location_section.cget('text'))
  self.assertNotIn('Asia/Riyadh',app.location_section.cget('text'))
  self.assertTrue(saved['enabled'] and saved['counter'] and saved['auto_updates'])
  app.loc_toggle.invoke()
  self.assertFalse(m.load_settings()['auto_location'])
 def test_world(self):
  for city,country,lat,lon,zone in [('Paris','France',48.86,2.35,'Europe/Paris'),('New York','United States',40.71,-74.0,'America/New_York'),('Tokyo','Japan',35.68,139.69,'Asia/Tokyo')]:
   with patch.object(a,'pc_zone',return_value=zone):
    row=a.nearest(lat,lon,None,city)
    self.assertEqual((row['country'],row['city'],row['pc_zone']),(country,city,zone))
 def test_windows_priority(self):
  with patch.object(a,'windows_fix',return_value=(21.49,39.18)):
   result=a.detect(True);self.ip.assert_not_called();self.assertEqual(result['location_source'],'windows')
 def test_existing(self):
  m.save_settings(dict(city='London',country='United Kingdom'))
  app=m.PrayerDesk(self.root);self.wait(app)
  self.assertFalse(app.auto_place.get())
  self.ip.assert_not_called()
if __name__=='__main__':unittest.main()

