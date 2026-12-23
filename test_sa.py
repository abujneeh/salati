import csv
from pathlib import Path
from test_language import WindowTest
import main as m

class Saudi(WindowTest):
    def test_regions(self):
        a=self.app
        a.country.set("Saudi Arabia")
        a.language.set("ar")
        with Path(__file__).with_name('sa_data').joinpath('check.csv').open(encoding='utf-8-sig') as f:
            records=list(csv.reader(f))[1:]
        self.assertEqual(sum(r[1]=='محافظة' for r in records),141)
        self.assertEqual(len(set(r[0] for r in records)),13)
        for region,kind,ar,en,page,lat,lon,note in records:
            with self.subTest(city=ar):
                a.city.set(('محافظة ' if kind=='محافظة' else 'مدينة ')+ar)
                a.filter_cities()
                self.assertIn(ar,a.city_box['values'])
                self.assertEqual(a.city_api(),en)
                self.assertEqual(m.directory('SA')[1][en][1],[float(lat),float(lon),'Asia/Riyadh'])
        for q in ['الغاط','محافظة الغاط','الغَاط','Al Ghat','Ghat','Alghat','Al Ghaat']:
            a.city.set(q)
            self.assertEqual(a.city_api(),'Al Ghat')
        a.city.set('محافظة الغاط')
        a.update_city_options()
        self.assertEqual(a.city.get(),'الغاط')
        self.assertEqual(m.auto_location.nearest(26.04,44.95,'SA')['city'],'Al Ghat')

    def test_all(self):
        cities,rows,_=m.directory('SA')
        self.assertEqual(len(cities),len(rows))
        self.assertGreaterEqual(len(rows),4581)
        self.app.country.set('Saudi Arabia')
        for en,(ar,(lat,lon,zone)) in rows.items():
            self.assertTrue(ar.strip() and en.strip() and 16<lat<33 and 34<lon<56 and zone=='Asia/Riyadh')
            self.app.city.set(ar)
            self.assertEqual(self.app.city_api(),en)
