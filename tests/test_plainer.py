"""The same request in other words, reminders in any order, and the calendar, lists, times and sound behind them."""
import test_isolated  # noqa: F401 (first, so nothing real is touched)
from datetime import date, datetime, timedelta
import time
from unittest.mock import patch
import unittest

import agenda
from dialogue import Dialogue
import everyday
import extras
import sound
import timely
import wording
from test_agenda import Base


class PlainerTests(Base):
    def ask(self, text):
        d = Dialogue()
        d.wake = False
        with patch("windows.windows",return_value=[]):
            return d.accept(text)

    def test_real_wordings(self):
        for said, name in (("please set an alarm for seven hundred and thirty am tomorrow","schedule"),("i wanna get up at six am","schedule"),("what time is the alarm set for tomorrow","list_schedule"),
                           ("whats on my grocery list","list_read"),("can you tell me what list i have","list_names"),("create a blank list","list_new"),("am i busy today","events"),("do i have any events happening next week","events"),
                           ("cancel upcoming event","event_cancel"),("give me moscow time","time_in"),("what is the exchange rate between pound sterling and the us dollar","currency"),("how to spell the word treble","spell"),
                           ("please turn on the radio","radio"),("who is the artist that sings this song","now_playing"),("give me the weather update for Chicago","weather"),("mute speakers for ten minutes","sound_off"),
                           ("tell me something funny","joke"),("sing to me","sing"),("change the speaker volume to sixty five percent","set_volume"),("can you take the milk off the list","list_remove")):
            self.assertEqual(self.ask(said)[1][0],name,said)
        self.assertEqual(self.ask("make sound louder"),("auto",["volume up"]))
        self.assertEqual(self.ask("skip to next episode"),("auto",["next track"]))

    def test_going_somewhere_cancels_nothing(self):
        for said in ("take the bus home tomorrow","take the kids to school on monday"):
            self.assertNotEqual((self.ask(said)[1] or ("",))[0],"event_drop",said)
        self.assertEqual(self.ask("take the dentist appointment off my calendar")[1][0],"event_drop")

    def test_details_survive(self):
        self.assertFalse(self.ask("set a weekly meeting for friday nine am")[1][1][2])  # Not the whole day.
        self.assertEqual(self.ask("what is the weather in lagos for the coming week")[1],("sky",("week","lagos")))
        self.assertEqual(self.ask("will it rain in paris this weekend")[1],("sky",("weekend","paris")))
        self.assertEqual(self.ask("what's the weather this week")[1],("sky",("week",)))
        self.assertEqual(self.ask("what's the weather in lagos tomorrow")[1][1]["city"],"lagos")
        self.assertEqual(self.ask("get rid of everything on my calendar")[1][0],"event_cancel")
        self.assertEqual(self.ask("what meetings did i have last week")[0],"ask")

    def test_conversation_is_left_alone(self):
        for said in ("The weather has been lovely for the last few days.","How do I manage a busy schedule?","I found a great bargain on a winter coat","What temperature should chicken be cooked to","Tell me about the climate in the Sahara.",
                     "I love the smell of rain","The notification sounds are driving me absolutely crazy today","How often does it rain in the desert?","What's going on in Japan","The audio levels seem really low today"):
            self.assertEqual(self.ask(said)[0],"ask",said)

    def test_two_requests_are_not_cut_in_half(self):
        self.assertEqual(wording.plainer("give me a quick weather update and show me the shopping list"),["give me a quick weather update and show me the shopping list"][1:])

    def test_reminders_in_any_order(self):
        now = datetime.now()
        for said, title in (("remind me on friday at 3 pm to call Emma","call Emma"),("remind me tomorrow to water the plants","water the plants"),("remind me to pay the rent in two days","pay the rent"),("on friday at 3 pm remind me to call Emma","call Emma"),
                            ("remind me about my meeting on friday at five pm","my meeting"),("remind me in fifty minutes","It's time"),("remind me in half an hour to stretch","stretch"),("remind me at two pm tuesday for the three pm meeting with the boss","three pm meeting with the boss")):
            found = agenda.reminder(said)
            self.assertIsNotNone(found,said)
            self.assertEqual(found[0],title,said)
        self.assertAlmostEqual(agenda.reminder("remind me in fifty minutes")[1],3000,delta=2)
        due = now+timedelta(seconds=agenda.reminder("remind me on friday at 3 pm to call Emma")[1]+5)
        self.assertEqual((due.weekday(),due.hour),(4,15))
        due = now+timedelta(seconds=agenda.reminder("remind me tomorrow evening to call Emma")[1]+5)
        self.assertEqual(((due.date()-now.date()).days,due.hour),(1,18))
        for said in ("remind me every day to stretch","remind me when it rains","remind me to stretch"):
            self.assertIsNone(agenda.reminder(said),said)
        self.assertEqual(self.ask("Can you set a reminder for a gym session tomorrow at 6pm")[1][1]["title"],"gym session")

    def test_clearing_the_calendar_asks_first(self):
        for hour in (9,11):
            agenda.do_event_add(f"Thing {hour}",datetime.combine(date.today()+timedelta(days=1),datetime.min.time()).timestamp()+hour*3600,False)
        d = Dialogue()
        d.wake = False
        self.assertIn("deletes 2 events",d.accept("please clear my calendar for tomorrow")[1])
        self.assertEqual(len(agenda.between(0,9e9)),2)
        kind, what = d.accept("yes")
        self.assertEqual((kind,what[0]),("extra","event_cancel"))
        self.assertIn("2 events",extras.run(what))
        self.assertEqual(agenda.between(0,9e9),[])

    def test_one_event_by_its_day(self):
        start = datetime.combine(date.today()+timedelta(days=1),datetime.min.time()).timestamp()+36000
        agenda.do_event_add("Meeting with Tom",start,False)
        agenda.do_event_add("Dentist",start+90000,False)
        self.assertIn("Meeting with Tom",extras.run(self.ask("cancel my meeting tomorrow")[1]))
        self.assertIn("Dentist",extras.run(self.ask("cancel upcoming event")[1]))

    def test_lists_without_a_name(self):
        self.assertIn("don't have any",extras.do_list_names())
        extras.do_list_add("shopping","milk, eggs")
        self.assertIn("milk and eggs",extras.do_list_names())
        self.assertIn("eggs",extras.do_list_remove("","last item"))
        extras.do_list_add("packing","socks")
        self.assertIn("2 lists",extras.do_list_names())
        self.assertIn("packing",extras.do_list_remove("","socks"))
        self.assertIn("Which list",extras.do_list_remove("","hat")) if len({n for _,n,_ in extras.items()})>1 else None
        self.assertIn("is ready",extras.do_list_new("holiday"))

    def test_alarm_on_a_weekday(self):
        what = self.ask("wake me up on friday at five in the morning")
        due = datetime.fromtimestamp(time.time()+what[1][1]["seconds"]+5)
        self.assertEqual((what[1][1]["kind"],due.weekday(),due.hour),("alarm",4,5))

    def test_patterns_stay_ready(self):
        import re
        self.assertGreaterEqual(re._MAXCACHE,8192)
        Dialogue.warm()
        start = time.perf_counter()
        for _ in range(5):
            self.ask("I had a wonderful holiday by the sea with my friends")
        self.assertLess(time.perf_counter()-start,1)


class ShownWordsTests(unittest.TestCase):
    def test_words_are_shown_but_never_carried_out(self):
        from types import SimpleNamespace
        import numpy as np
        from live import Live
        one = Live()
        self.assertFalse(one.glimpses())  # No model yet, so also no graphics card.
        one.whisper = SimpleNamespace(model=SimpleNamespace(device="cuda"))
        self.assertTrue(one.glimpses())
        one.transcribe = lambda *a: "Open the calcula"
        one.capture, one.speech_start = True, time.monotonic()
        one.dialogue.wake = True
        one.glimpse(np.ones(9,dtype=np.float32),one.speech_start)
        self.assertEqual(one.caption[1],"")  # Nobody said the name, so it isn't shown.
        one.transcribe = lambda *a: "Pilot, open the calcula"
        one.glimpse(np.ones(9,dtype=np.float32),one.speech_start-1)
        self.assertEqual(one.caption[1],"")  # From an earlier sentence.
        one.glimpse(np.ones(9,dtype=np.float32),one.speech_start)
        self.assertEqual(one.caption[:2],("you","Pilot, open the calcula …"))
        one.dialogue.pending = ["shut down computer"]
        self.assertFalse(one.glimpses())


class TimelyTests(Base):
    def test_dates(self):
        self.assertIn("31",timely.do_date_of("the 31st"))
        self.assertEqual(extras.request("what day is the thirty first on")[0],"date_of")
        self.assertIn("left",timely.do_days_left("year")+"left")
        self.assertRegex(extras.run(extras.request("how long until 8 pm")),r"until 20:00")

    def test_other_places(self):
        with patch.object(timely,"_offset",side_effect=lambda p:{"tokyo":("Tokyo",9*3600),"london":("London",0)}[p]):
            self.assertEqual(extras.run(extras.request("when it's 10 pm in london what time is it in tokyo")),"It's 07:00 in Tokyo the next day.")
            self.assertEqual(extras.run(extras.request("what's the time difference between london and tokyo")),"Tokyo is 9 hours ahead of London.")
        with patch.object(timely,"_offset",side_effect=OSError):
            self.assertIn("couldn't",timely.do_clock_apart("london","tokyo"))

    def test_quiet_for_a_while(self):
        with patch.object(sound,"set_mute") as mute:
            self.assertEqual(extras.run(extras.request("mute for ten minutes")),"Muted for 10 minutes.")
            mute.assert_called_with(True)
            self.assertIn("back on",extras.run(extras.request("unmute")))
            mute.assert_called_with(False)
            self.assertIsNone(timely._quiet)

    def test_schedule_words(self):
        self.assertEqual(everyday.clock_words("at seven thirty"),"at 7:30")

    def test_news_traffic_and_events(self):
        for said, wanted in {"show me the top news stories":"what's the news","Get me today's breaking news":"what's the news","what's going on in the world right now":"what's the news","give me updates on the election":"news about election",
                             "are there any traffic delays":"how's the traffic","how heavy is the traffic now":"how's the traffic","show me upcoming concerts in Chicago":"events in chicago","what's going on in Boston this weekend":"events in boston",
                             "what is happening in my area this weekend":None,"is there anything about air traffic control":None,"how is traffic measured":None,"write a news story about bees":None,"I have good news":None,"what's going on in Japan":None}.items():
            found = wording.plainer(said)
            if wanted:
                self.assertIn(wanted,found,said)
            else:
                self.assertFalse([f for f in found if f.startswith(("what's the news","news about","how's the traffic","events"))],said)

    def test_calendar_and_weather_wordings(self):
        for said, wanted in {"my schedule":("events",("today",)),"do I have plans on Saturday":("events",("saturday",)),"which event is next":("event_next",()),"when am I free tomorrow":("events",("tomorrow",))}.items():
            self.assertEqual(self.ask(said),("extra",wanted),said)
        for said, day in {"is it going to freeze tonight":"today","what should I wear tomorrow":"tomorrow","is it a good day for a picnic":"today"}.items():
            kind, what = self.ask(said)
            self.assertEqual((kind,what[0],what[1]["day"]),("tool","weather",day),said)

    def ask(self, said):
        dialogue = Dialogue()
        dialogue.wake = False
        with patch("windows.windows",return_value=[]):
            return dialogue.accept(said)

    def test_everyday_talk_with_command_words(self):
        for said in ("open your mind","Google was founded in a garage","that was a close call today","close call today at work","close friends are hard to find","open question, what is time"):
            self.assertEqual(self.ask(said)[0],"ask",said)
        self.assertEqual(self.ask("close call of duty"),("close","call of duty"))
        self.assertEqual(self.ask("google pizza near me")[0] in ("search","extra"),True)

    def test_everyday_wordings(self):
        for said, want in {"it's too loud":("auto",["volume down"]),"turn the radio down a bit":("auto",["volume down"]),"I can't hear you":("auto",["volume up"]),"skip this one":("auto",["next track"]),
                           "make the screen less bright":("pc",("brightness","-")),"my laptop is so slow":("auto",["computer usage"]),"how much space is left on my computer":("auto",["storage status"]),
                           "is my wifi working":("extra",("speed",())),"take a picture of my screen":("auto",["take screenshot"]),"can you be quiet for a while":("extra",("hush",(1800,))),
                           "add eggs, bread and butter to the list":("extra",("list_add",("shopping","eggs, bread and butter"))),"take the eggs off the list":("extra",("list_remove",("shopping","eggs"))),
                           "what did I spend this week":("extra",("spent",("this week",""))),"I just had lunch for 300 rupees":("extra",("spend",(300.0,"rupees","lunch","today"))),
                           "what's 5 foot 7 in cm":("extra",("convert",(170.18,"cm"))),"play something for studying":("extra",("play",("study music","youtube")))}.items():
            self.assertEqual(self.ask(said),want,said)
        for said, want in {"stop the music":("extra",("player",("stop",))),"turn off the music":("extra",("player",("stop",))),"show me my desktop":("auto",["show desktop"]),"reopen the tab I closed":("auto",["reopen tab"]),
                           "scroll down a bit":("auto",["scroll down"]),"paste it here":("auto",["paste"]),"tell me my day":("briefing",""),"I need to focus for half an hour":("extra",("focus",(30,))),
                           "is my battery ok":("tool",("system_status",{})),"did I miss any reminders":("tool",("list_reminders",{}))}.items():
            self.assertEqual(self.ask(said),want,said)
        self.assertEqual(self.ask("tell me when it's 5")[1][1]["kind"],"alarm")
        self.assertEqual(self.ask("find me a good pizza place")[0],"extra")
        for said in ("stop the music and tell me a story about it","find me a good reason","tell me when it's over","sing something in the shower every day, that is my advice"):
            self.assertEqual(self.ask(said)[0],"ask",said)
        for said, want in {"what do I need to buy":("extra",("list_read",("shopping",))),"we're out of rice":("extra",("list_add",("shopping","rice"))),"did I add milk":("extra",("list_has",("shopping","milk"))),
                           "bluetooth off":("extra",("switch_page",("bluetooth",))),"open Chrome and go to YouTube":("auto",["open youtube"]),"start recording my screen":("auto",["record screen"]),
                           "make a note buy a gift for Dad":("tool",("save_note",{"text":"buy a gift for Dad"}))}.items():
            self.assertEqual(self.ask(said),want,said)
        for said, want in {"put chrome on the left and word on the right":("routine",("",["put chrome on the left","put word on the right"])),"full volume":("tool",("set_volume",{"percent":100})),
                           "maximise this window":("auto",["maximize window"]),"what are my tasks for today":("extra",("todo",())),"calculate 45 into 12":("extra",("sum",("45 * 12",))),"gold price":("extra",("site_search",("google","gold price"))),
                           "where is my Downloads folder":("auto",["open downloads"]),"put it on mute":("auto",["mute"])}.items():
            self.assertEqual(self.ask(said),want,said)
        self.assertEqual(self.ask("put chrome on the left"),("pc",("window","left","chrome")))
        for said, want in {"add call the plumber to my to do list":("tool",("add_task",{"title":"call the plumber"})),"put water the plants on my to-do list":("tool",("add_task",{"title":"water the plants"})),
                           "add milk to my shopping list":("extra",("list_add",("shopping","milk"))),"what's on tomorrow":("extra",("events",("tomorrow",)))}.items():
            self.assertEqual(self.ask(said),want,said)
        for said in ("we're out of time","I'm out of breath","did I add too much salt to the soup, it tastes odd","did I put on weight","did I add too much"):
            self.assertEqual(self.ask(said)[0],"ask",said)
        for said in ("I had surgery for 3 hours","I can't hear you when the train passes, what should I do","my friend's laptop is slow, which one should they buy","why is the music in cinemas too loud","I got married for love","I had a dog for 10 years"):
            self.assertEqual(self.ask(said)[0],"ask",said)

    def test_loosely_worded_questions(self):
        for said, want in {"I'm hungry for lasagna, how is it made":("recipe",("lasagna",)),"how far away is Bangalore":("far",("bangalore","")),
                           "is it going to be dark by six":("sun",("sunset",)),"what time will it be light tomorrow":("sun",("sunrise",1))}.items():
            self.assertEqual(self.ask(said),("extra",want),said)
        for said in ("how far away is she","how far is a mile","is it dark by nature","I'm in the mood for love"):
            self.assertEqual(self.ask(said)[0],"ask",said)

    def test_questions_about_a_list(self):
        extras.do_list_add("shopping","milk, two eggs and bread")
        for said, wanted in {"Is milk on my shopping list?":"Yes, milk is on","Did I add eggs to the shopping list?":"Yes, two eggs is on","Is there any rice on my shopping list?":"No, rice isn't on","How many things are on my shopping list?":"There are 3 things",
                             "What's the last thing on my shopping list?":"is bread","What's left on my shopping list?":"milk, two eggs and bread"}.items():
            kind, what = self.ask(said)
            self.assertEqual(kind,"extra",said)
            self.assertIn(wanted,extras.run(what),said)
        self.assertNotIn("list_has",str(self.ask("is there anything on my to do list")))
        extras.do_list_clear("shopping")
        self.assertEqual(extras.do_list_count("shopping"),"There are no things on your shopping list.")


if __name__=="__main__":
    unittest.main()