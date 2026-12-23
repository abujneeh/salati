from test_language import WindowTest
import re
import main as m

class PlacesTest(WindowTest):
    def names(self, query):
        return [ar for ar,_ in m.search_places("SA",query,200)]

    def test_directory(self):
        cities,rows,_=m.directory("SA")
        self.assertEqual(len(cities),len(rows))
        self.assertFalse([ar for ar in cities if re.search("[A-Za-z]",ar)])
        regions=m.REGIONS["SA"]
        self.assertEqual(len(regions),152)
        self.assertEqual(len(set(regions.values())),13)
        for city in regions:
            lat,lon,zone=rows[city][1]
            self.assertTrue(16<lat<33 and 34<lon<56 and zone=="Asia/Riyadh",city)

    def test_ranking(self):
        for query,first in [("حفر","حفر الباطن"),("خرج","الخرج"),("الاحساء","الأحساء (الهفوف)"),("ضبا","ضباء"),
                            ("ابها","أبها"),("تربه","تربة"),("rafha","رفحاء"),("القنفذه","القنفذة")]:
            self.assertEqual(self.names(query)[0],first,query)
        self.assertEqual(len(self.names("منطقة عسير")),18)
        self.assertEqual(self.names("")+self.names("زززز"),[])

    def test_pick(self):
        a=self.app
        a._toggle_card("location",True)
        a.country.set("السعودية")
        a.update_city_options(True)
        a.search_text.set("شرور")
        self.root.update()
        self.assertTrue(a.search_list.winfo_manager())
        self.assertIn("منطقة نجران",a.search_list.get(0))
        a.search_pick()
        self.assertEqual((a.city.get(),a.city_api()),("شرورة","Sharurah"))
        self.assertFalse(a.search_list.winfo_manager())
        a.refresh()
        self.assertEqual(m.load_settings()["city"],"Sharurah")
        a.search_text.set("زززز")
        self.assertTrue(a.search_note.winfo_manager())
        self.choose(a.language_box,1)
        a.search_text.set("asir region")
        self.assertIn("Asir Region",a.search_list.get(0))
