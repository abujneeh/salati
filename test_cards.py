from test_language import WindowTest

class CardsTest(WindowTest):
    def test_cards(self):
        a=self.app
        self.assertEqual(len(a.cards),10)
        self.assertEqual(a.open_cards,{"auto_location"})
        for key,(_,button,_,body,*_) in a.cards.items():
            button.invoke()
            self.root.update()
            self.assertTrue(body.winfo_ismapped())
            self.assertTrue(a.save_button.winfo_ismapped())
            self.assertLess(body.winfo_rootx(),button.winfo_rootx())
            self.assertEqual([k for k,v in a.cards.items() if v[3].winfo_ismapped()],[key])
        self.choose(a.theme_box,1)
        self.assertEqual(a.open_cards,{"updates"})
        a.cards["updates"][1].invoke()
        self.root.update()
        self.assertTrue(a.cards["updates"][3].winfo_ismapped())

    def test_window_sizes(self):
        a=self.app
        self.root.after(180,self.root.quit)
        self.root.mainloop()
        for size in ("820x600","1180x760","max","980x680"):
            self.root.state("zoomed" if size=="max" else "normal")
            if size!="max":
                self.root.update()
                self.root.geometry(size)
            self.root.update()
            for key in a.cards:
                a._toggle_card(key)
                self.root.update()
                self.assertLessEqual(abs(a.nav_column.winfo_rootx()+a.nav_column.winfo_width()-a.body.winfo_rootx()-a.body.winfo_width()),2)
                self.assertGreaterEqual(a.settings_panel.winfo_width(),a.settings_canvas.winfo_width()-2)
                self.assertTrue(a.save_button.winfo_ismapped())
                self.assertLessEqual(a.save_button.winfo_rooty()+a.save_button.winfo_height(),self.root.winfo_rooty()+self.root.winfo_height())
                self.assertLessEqual(a.settings_actions.winfo_y(),a.settings_panel.winfo_reqheight()+2)
