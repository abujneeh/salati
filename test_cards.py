from test_language import WindowTest
class CardsTest(WindowTest):
    def test_cards(self):
        a=self.app
        self.assertEqual(len(a.cards),9)
        self.assertIn("auto_location",a.cards)
        self.assertIn("taskbar",a.cards)
        self.assertFalse(a.open_cards)
        for key, (_,button,_,body,*_) in a.cards.items():
            button.invoke()
            self.root.update()
            self.assertTrue(body.winfo_ismapped())
            self.assertTrue(a.save_button.winfo_ismapped())
        self.assertEqual(len(a.open_cards),9)
        self.choose(a.theme_box,1)
        self.assertEqual(len(a.open_cards),9)
        for key, (_,button,_,body,*_) in a.cards.items():
            button.invoke()
            self.root.update()
            self.assertFalse(body.winfo_ismapped())
        self.assertIn("taskbar",a.cards)
        self.assertFalse(a.open_cards)
        self.assertTrue(a.save_button.winfo_ismapped())

