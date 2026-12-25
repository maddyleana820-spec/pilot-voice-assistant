import test_isolated  # noqa: F401 (first, so nothing real is touched)
import http.client
import json
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from dialogue import Dialogue
from live import Live
from streaming import Reply, boundary

HEADER = '{"actions":[],"affect":"warm","answer":"'


def packet(text, done=False):
    return (json.dumps({"message":{"content":text},"done":done})+"\n").encode()


class StreamingTests(unittest.TestCase):
    def setUp(self):
        self.reply = Reply("Tell me a story",[],"\n","auto")

    def test_split_escape_and_no_repeats(self):
        text = 'Here we go! She said, "Hi there." A café in Paris is open today.'
        raw = HEADER+json.dumps(text)[1:]+"}"
        self.reply.read([packet(char) for char in raw]+[packet("",True)])
        phrases = [pair[0] for pair in self.reply.queue.queue]
        self.assertEqual(phrases[0],"Here we go!")
        self.assertEqual(" ".join(phrases),text)
        self.assertEqual(boundary("one two three four five six sev",True),0)
        self.assertEqual(boundary("One two. Three",True),8)

    def test_incomplete_or_invalid_actions(self):
        for content in ('{"actions":["click"]', '{"actions":["anything"],"affect":"calm","answer":""}'):
            with self.assertRaises(ValueError):
                self.reply.read([packet(content,True)])
            self.assertFalse(self.reply.actions)
            self.assertTrue(self.reply.queue.empty())

    def test_approval_requires_finished_readback(self):
        d = Dialogue()
        def data():
            yield packet('{"actions":["click"],"affect":"warm","answer":"')
            self.assertTrue(self.reply.queue.empty())
            self.assertFalse(self.reply.actions)
            yield packet('"}',True)
        self.reply.read(data())
        self.assertFalse(d.pending)
        self.reply.finish(d,True)
        self.assertFalse(d.pending)
        self.reply.finish(d,False)
        self.assertEqual(d.pending,["click"])

    def test_reordered_fields(self):
        self.reply.read([packet('{"answer":"Hello there.", "actions":[], "affect":"calm"}',True)])
        self.assertEqual(self.reply.queue.get_nowait(),("Hello there.","calm"))

    def test_interrupted_history(self):
        d=Dialogue()
        self.reply.played=["This part finished."]
        self.reply.sent="This part finished. Never heard."
        self.reply.finish(d,True)
        self.assertNotIn("Never heard",d.history[-1]["content"])

    def test_playback_precedes_last_token(self):
        self.run_stream(False)

    def test_cut_closes_generation(self):
        self.run_stream(True)

    def run_stream(self,cut,voice=None):
        started, disconnected, timed_out = (threading.Event() for _ in range(3))
        live = Live()
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                request=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if not request["stream"]:
                    self.send_error(400)
                    return
                self.send_response(200)
                self.send_header("Content-Type","application/x-ndjson")
                self.end_headers()
                self.wfile.write(packet(HEADER+"Here we go! "))
                self.wfile.flush()
                if not started.wait(12 if voice else 2):
                    timed_out.set()
                if cut:
                    self.connection.settimeout(3)
                    if self.connection.recv(1)==b"":
                        disconnected.set()
                else:
                    self.wfile.write(packet('Let me tell you a story."}',True))
        class Output:
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def abort(self): pass
            def write(self,data):
                if np.any(data):
                    started.set()
                if cut and started.is_set():
                    live.microphone(np.full((480,1),.05,dtype="float32"))
        conn=http.client.HTTPConnection
        with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                fake = SimpleNamespace(OutputStream=lambda **kw:Output())
                from speech import render
                renderer = render if voice else lambda *args:[np.ones(4800,dtype="float32")]
                with patch.dict(sys.modules,sounddevice=fake),patch("live.render",renderer), \
                     patch("live.Interrupt.microphone",return_value=True), patch("live.Interrupt.talking",return_value=True), \
                     patch("streaming.http.client.HTTPConnection",side_effect=lambda *a,**k:conn(*server.server_address,timeout=15)):
                    self.assertEqual(live.speak(self.reply,0,voice or object()),cut)
                self.assertTrue(started.is_set())
                self.assertFalse(timed_out.is_set())
                if cut:
                    self.assertTrue(disconnected.wait(3))
                else:
                    self.assertEqual(self.reply.played,["Here we go!","Let me tell you a story."])
            finally:
                server.shutdown()
