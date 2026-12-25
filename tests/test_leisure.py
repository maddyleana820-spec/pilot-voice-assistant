import test_isolated  # noqa: F401 (first, so nothing real is touched)
from datetime import date, timedelta
import unittest
from unittest.mock import patch

import commands
from dialogue import Dialogue
import extras
import learning
import leisure
import pc
from test_agenda import Base
import tracker
import writer


class TimeTests(Base):
    def test_activities_and_the_week(self):
        self.assertIn("nothing to look back",self.say("how was my week"))
        self.assertEqual(self.say("I read for 30 minutes"),"Noted, 30 minutes of reading.")
        self.assertIn("1 hour and 15 minutes today",self.say("log 45 minutes of reading"))
        self.say("I did half an hour of yoga")
        self.assertEqual(self.say("how much did I read this week"),"In the last seven days: 1 hour and 15 minutes of reading.")
        tracker._change("INSERT INTO counted(what,day,amount) VALUES ('did:reading',?,600)",(date.today()-timedelta(days=9)).isoformat())
        self.say("I slept 8 hours")
        said = self.say("how was my week")
        self.assertIn("1 hour and 15 minutes on reading and 30 minutes on yoga",said)
        self.assertIn("Sleep: on average 8 hours",said)
        for other in ("I read for fun","I worked for my father","I ran for the bus"):
            self.assertIsNone(leisure.request(other,other.lower()),other)

    def test_facts_do_not_repeat_soon(self):
        leisure._told.clear()
        said = [leisure.do_fact() for _ in range(12)]
        self.assertEqual(len(set(said)),12)
        self.assertRegex(self.say("truth or dare"),"^(Truth|Dare)")
        self.assertTrue(self.say("truth").startswith("Truth"))
        for _ in range(100):
            leisure.do_fact()


class PageTests(Base):
    def test_pages_and_sites(self):
        with patch("leisure.os.startfile") as opened:
            self.assertIn("Pick Spotify",self.say("uninstall spotify"))
            self.assertIn("don't read passwords",self.say("what's my wifi password"))
            self.say("search wikipedia for black holes & stars")
            self.say("look for blue shoes on amazon")
            self.say("show me pictures of iceland")
        used = [c.args[0] for c in opened.call_args_list]
        self.assertEqual(used[0],"ms-settings:appsfeatures")
        self.assertTrue(used[2].endswith("search=black%20holes%20%26%20stars"))
        self.assertTrue(used[3].endswith("k=blue%20shoes"))
        self.assertIn("udm=2",used[4])

    def test_every_page_has_its_words(self):
        for name,(address,said) in leisure.PAGES.items():
            self.assertRegex(address,r"^(?:ms-|microsoft\.windows\.camera:)",name)
            self.assertTrue(said.format(what="x").endswith("."),name)


class SmallGapTests(Base):
    def test_commands_said_twice(self):
        self.assertEqual(learning.split_steps("zoom in twice")[0],["zoom in"]*2)
        self.assertEqual(learning.split_steps("next tab three times")[0],["next tab"]*3)
        for never in ("lock the computer three times","zoom in ninety times"):
            self.assertEqual(learning.split_steps(never)[0],[],never)

    def test_new_words_for_commands(self):
        for said, meant in (("reopen the closed tab","reopen tab"),("fullscreen","full screen"),("clear my browsing history","clear browsing data"),("new paragraph","new line")):
            self.assertEqual(commands.direct(said),meant)
        self.assertEqual(pc.request("open the last file I downloaded"),("latest","downloads"))
        self.assertEqual(pc.request("find my resume"),("file","resume"))

    def test_name_and_money(self):
        d = Dialogue()
        d.wake = False
        self.assertEqual(d.accept("call me boss"),("say","Nice, I'll call you Boss."))
        self.assertEqual(extras.request("what's the exchange rate for euros"),("currency",(1.0,"EUR","USD","dollars")))
        self.assertEqual(extras.request("exchange rate from dollars to yen")[1][:3],(1.0,"USD","JPY"))

    def test_the_clipboard_in_short(self):
        d = Dialogue()
        d.wake = False
        self.assertEqual(d.accept("summarize my clipboard")[0],"marked")
        with patch("writer._clipboard",return_value=""), patch("writer.selected") as selected:
            self.assertIn("no text",writer.run(("copied","Sum it up.")))
            with patch("writer._clipboard",return_value="A long text."), patch("writer.mail._model",return_value={"answer":"Short."}) as model:
                self.assertEqual(writer.run(("copied","Sum it up.")),"Short.")
            self.assertEqual(model.call_args.args[1],"A long text.")
            selected.assert_not_called()


if __name__=="__main__":
    unittest.main()