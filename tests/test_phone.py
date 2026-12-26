"""Calls to the user's phone. Twilio is played by the test, and nothing leaves this computer."""
import asyncio
import json
import queue
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

import addons
import dialogue
import handy
import learning
import live
import phone

ACCOUNT = {"sid":"AC"+"0"*32,"token":"t"*32,"from":"+15550100000","to":"+15550100001","code":"4821"}


class Call(unittest.TestCase):
    def setUp(self):
        self.asked, self.requests, self.port = queue.Queue(), [], queue.Queue()
        phone._calls.clear()
        handy.SAY.clear()
        self.status = "in-progress"
        def reach(line, port):
            self.port.put(port)
            return "example.invalid"
        for p in (patch.object(phone,"_saved",lambda:ACCOUNT),patch.object(phone,"twilio",self.twilio),patch.object(phone.Line,"reach",reach),
                  patch.object(phone,"heard",self.asked.put),patch.object(addons,"installed",lambda name:True)):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.stop)

    def stop(self):
        if phone._line:
            phone._line.over.set()
        until = time.monotonic()+8
        while phone._line and time.monotonic()<until:
            time.sleep(.02)
        self.assertIsNone(phone._line)

    def twilio(self, method, path, account, **fields):
        self.requests.append((method,path,fields))
        return {"sid":"CA1","status":self.status}

    def dial(self, first="", sid="CA1"):
        self.assertIn("calling you",phone.do_phone(first))
        self.line = phone._line
        port = self.port.get(timeout=5)
        self.assertTrue(self.line.known.wait(5))
        socket = connect(f"ws://127.0.0.1:{port}{self.line.path}")
        self.addCleanup(socket.close)
        self.at = port
        socket.send(json.dumps({"type":"setup","callSid":sid}))
        return socket

    def press(self, socket, digits):
        for digit in digits:
            socket.send(json.dumps({"type":"dtmf","digit":digit}))
        return json.loads(socket.recv(timeout=5))["token"]

    def test_whole_call(self):
        socket = self.dial()
        method, path, fields = self.requests[0]
        self.assertEqual((method,path,fields["To"],fields["TimeLimit"]),("POST","/Calls",ACCOUNT["to"],900))
        self.assertIn(f'url="wss://example.invalid{self.line.path}"',fields["Twiml"])
        self.assertNotIn(ACCOUNT["code"],fields["Twiml"])
        socket.send('{"type":"prompt","voicePrompt":"Open the garage","last":true}')
        self.assertIsNone(phone.line())
        self.assertIn("Try again",self.press(socket,"1111"))
        self.assertIn("What can I do",self.press(socket,"4821"))
        self.assertTrue(self.asked.empty())  # Nothing counts before the code.
        self.assertIs(phone.line(),self.line)
        socket.send('{"type":"prompt","voicePrompt":"What time","last":false}')
        socket.send('{"type":"prompt","voicePrompt":"What time is it?","last":true}')
        self.assertEqual(self.asked.get(timeout=5),"What time is it?")
        self.assertIn("already on the phone",phone.do_phone())
        socket.send('{"type":"prompt","voicePrompt":"Okay, thanks. Bye, Pilot!","last":true}')
        self.assertEqual(json.loads(socket.recv(timeout=5))["token"],"Bye!")
        self.assertEqual(json.loads(socket.recv(timeout=5)),{"type":"end"})
        self.assertTrue(self.asked.empty())
        self.stop()
        self.assertEqual(self.requests[-1],("POST","/Calls/CA1",{"Status":"completed"}))
        self.assertFalse(handy.SAY)

    def test_first_request(self):
        socket = self.dial("tell me the weather")
        self.assertIn("One moment",self.press(socket,"4821"))
        self.assertEqual(self.asked.get(timeout=5),"tell me the weather")

    def test_wrong_code_three_times(self):
        socket = self.dial()
        self.press(socket,"1111")
        self.press(socket,"2222")
        self.assertIn("Bye",self.press(socket,"3333"))
        self.assertIsNone(phone.line())

    def test_strangers(self):
        socket = self.dial(sid="CA2")  # Another call.
        with self.assertRaises(WebSocketException):
            socket.recv(timeout=5)
        self.assertIsNone(phone.line())
        self.assertTrue(self.line.over.is_set())

    def test_address(self):
        self.dial()
        for path in ("/","/guess",self.line.path):  # The right one works only once.
            with self.assertRaises(WebSocketException):
                connect(f"ws://127.0.0.1:{self.at}{path}")

    def test_talking(self):
        socket = self.dial()
        self.press(socket,"4821")
        said, result = [], []
        def speak():
            result.append(self.line.say(["<laugh> Hello there.","This is a long sentence that takes a good while to say."],said.append))
        thread = threading.Thread(target=speak)
        thread.start()
        self.assertEqual(json.loads(socket.recv(timeout=5)),{"type":"text","token":"Hello there. ","last":False})
        socket.recv(timeout=5)
        self.assertTrue(json.loads(socket.recv(timeout=5))["last"])
        socket.send('{"type":"interrupt","utteranceUntilInterrupt":"Hello"}')
        thread.join(5)
        self.assertEqual((result,len(said)),([True],2))
        self.assertFalse(self.line.say(["Yes."]))
        self.line.over.set()
        self.assertTrue(self.line.say(["Yes."]))  # Hung up, so never heard.

    def test_not_answered(self):
        for self.status, words in (("no-answer","didn't pick up"),("busy","busy"),("completed","AI features")):
            with patch.object(phone.Line,"dial",lambda line,host:setattr(line,"sid","CA1")):
                phone.do_phone()
                self.port.get(timeout=5)
                self.stop_waiting()
            self.assertIn(words,handy.SAY.popleft())

    def stop_waiting(self):
        until = time.monotonic()+9
        while phone._line and time.monotonic()<until:
            time.sleep(.02)

    def test_limits(self):
        phone._calls.extend([time.monotonic()]*phone.A_DAY)
        self.assertIn("costs money",phone.do_phone())
        self.assertFalse(self.requests)
        with patch.object(phone,"_saved",lambda:None):
            self.assertEqual(phone.do_phone(),phone.SETUP)

    def test_pilot_answers_on_the_phone(self):
        said = []
        line = SimpleNamespace(say=lambda source,played=None:said.extend(source) or False)
        pilot = live.Live()
        self.assertTrue(callable(phone.heard))
        with patch.object(phone,"line",lambda:line):
            self.assertFalse(pilot.speak("It's four o'clock.",0))
        self.assertEqual(" ".join(said),"It's four o'clock.")


    def test_conversation(self):
        """From the words on the phone, through everything Pilot does with a request, to the answer on the phone."""
        socket = self.dial()
        self.press(socket,"4821")
        pilot = live.Live()
        def listen():
            time.sleep(.02)
        with patch.object(phone,"heard",lambda text:pilot.typed.put(text)), patch.object(pilot,"listen",listen):
            thread = threading.Thread(target=lambda:asyncio.run(pilot.loop(None)))
            thread.start()
            try:
                socket.send('{"type":"prompt","voicePrompt":"What\'s 15 percent of 80?","last":true}')
                self.assertIn("12",json.loads(socket.recv(timeout=8))["token"])
            finally:
                pilot.stop.set()
                self.line.over.set()
                thread.join(8)
        self.assertFalse(thread.is_alive())


class Words(unittest.TestCase):
    def test_requests(self):
        for text, first in (("Call me",""),("Can you call my phone?",""),("Give me a call",""),("Call me and tell me the weather","tell me the weather")):
            self.assertEqual(dialogue.Dialogue().accept(text),("extra",("phone",(first,))),text)
        for text in ("Call me boss","Remind me at 5 PM to call mom","Call mom","Call me a taxi"):
            self.assertNotIn("phone",str(dialogue.Dialogue().accept(text)),text)

    def test_later(self):
        for text in ("Call me at 7 PM","In ten minutes call me"):
            self.assertIn("call me",str(dialogue.Dialogue().accept(text)).lower(),text)
            self.assertNotEqual(dialogue.Dialogue().accept(text)[0],"ask",text)
        self.assertEqual(learning.resolve("call me"),("extra",("phone",("",))))

    def test_plan_says_you(self):
        import everyday
        with patch.object(everyday,"_add"):
            self.assertIn("I'll call you",everyday.plan(("call me",600,"",None,None)))

    def test_account(self):
        good = ("AC"+"a1"*16,"b2"*16,"+1 (555) 010-0000","+44 7700 900000","4821")
        kept = {}
        def store(name, value=None):
            kept[name] = value or kept.get(name,"")
            return kept[name]
        phone._cache.clear()
        self.addCleanup(phone._cache.clear)
        with patch.object(phone.accounts,"store",store), patch.object(phone,"twilio",lambda *a,**k:{"status":"active"}):
            for i, bad in ((0,"AC1"),(1,"short"),(2,"5550100000"),(3,"+1 555 010 0000"),(4,"1234"),(4,"7777"),(4,"12")):
                phone.connect(*good[:i],bad,*good[i+1:])
                self.assertFalse(kept.get("phone"),bad)
            self.assertIn("Connected",phone.connect(*good))
            self.assertEqual(phone._saved()["from"],"+15550100000")
        self.assertIsNotNone(kept["phone"])

    def test_bye(self):
        for text, ends in (("bye",True),("okay, goodbye pilot",True),("that's all, thanks",True),("hang up",True),("bye the way what time is it",False),("say goodbye in french",False)):
            self.assertEqual(bool(phone._BYE.fullmatch(text)),ends,text)


if __name__ == "__main__":
    unittest.main()
