from test_language import WindowTest
from unittest.mock import patch
import main as m
class ThemeImageTest(WindowTest):
    def test_switch(self):
        a=self.app
        for index,asset in [(1,'prayer_day.png'),(0,'prayer_background.png'),(1,'prayer_day.png')]:
            with patch.object(m.Image,'open',wraps=m.Image.open) as opened:
                self.choose(a.theme_box,index)
                a.show_page('main')
                self.root.update()
                self.assertEqual(a._main_canvas_cache_key[2],a.theme.get())
                self.assertTrue(any(str(c.args[0]).endswith(asset) for c in opened.call_args_list))
                a.show_page('settings')
                self.root.update()
