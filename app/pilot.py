import ctypes
import time
import tkinter as tk
from tkinter import ttk
from concurrent.futures import ThreadPoolExecutor
from commands import COMMANDS, SHORTCUTS, load_shortcuts, execute, plan


def load_model():
    from faster_whisper import WhisperModel
    return WhisperModel("base.en", device="cpu", compute_type="int8", local_files_only=True)


def recognize(model, frames):
    import numpy as np
    audio = np.concatenate(frames).flatten()
    if len(audio) < 4000:
        raise ValueError("Hold F8 while speaking.")
    segments, _ = model.transcribe(audio, language="en", beam_size=1,
                                   vad_filter=True, vad_parameters={"min_silence_duration_ms": 250},
                                   condition_on_previous_text=False)
    return " ".join(s.text.strip() for s in segments).strip()


class Pilot:
    def __init__(self, root):
        load_shortcuts()
        self.root = root
        root.title("Pilot  /  Local voice control")
        root.attributes("-topmost", True)
        root.geometry("+35+45")
        frame = ttk.Frame(root, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Hold F8 to talk", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(frame, text="F9 approve    ·    Esc cancel    ·    15 second limit").pack(anchor="w")
        self.preview = tk.BooleanVar(value=True)
        self.ai = tk.BooleanVar()
        self.quick = tk.BooleanVar()
        for title, var in [("Preview only", self.preview), ("Use Ollama for other requests", self.ai),
                           ("Run simple voice controls immediately", self.quick)]:
            ttk.Checkbutton(frame, text=title, variable=var).pack(anchor="w")
        self.entry = ttk.Entry(frame, width=49)
        self.entry.pack(fill="x", pady=9)
        self.entry.bind("<Return>", self.typed)
        self.status = tk.StringVar(value="Loading Whisper…")
        self.heard = tk.StringVar()
        for var in [self.heard, self.status]:
            ttk.Label(frame, textvariable=var, wraplength=355, justify="left").pack(anchor="w", pady=4)
        ttk.Button(frame, text="Command list", command=self.help).pack(anchor="w")
        self.pool = ThreadPoolExecutor(1)
        self.future = self.pool.submit(load_model)
        self.phase = "load"
        self.model = self.stream = None
        self.pending = []
        self.previous = set()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(40, self.tick)

    def help(self):
        box = tk.Toplevel(self.root)
        box.title("Say one command")
        area = tk.Text(box, width=38, height=24)
        area.pack()
        area.insert("end", "type <words>\nmove <direction> <1-1500>\n" + "\n".join(COMMANDS + sorted(SHORTCUTS)))
        area.configure(state="disabled")

    def close(self):
        if self.stream:
            self.stream.close()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()

    def reset(self, message):
        if self.stream:
            stream, self.stream = self.stream, None
            stream.close()
        self.pending = []
        self.phase = "idle"
        self.status.set(message)

    def typed(self, event):
        if self.phase in ("idle", "approve") and self.entry.get().strip():
            self.pending = []
            self.request(self.entry.get().strip(), False)
            self.entry.delete(0, "end")

    def request(self, text, voice):
        if not text:
            self.reset("No speech detected.")
            return
        self.heard.set(text)
        self.phase = "plan"
        self.fast = voice and self.quick.get()
        self.preview_request = self.preview.get()
        self.status.set("Interpreting locally…")
        self.future = self.pool.submit(plan, text, self.ai.get())

    def record(self):
        import sounddevice as sd
        self.pending = []
        self.frames = []
        self.stream = sd.InputStream(samplerate=16000, channels=1, dtype="float32",
                                     callback=lambda data, *_: self.frames.append(data.copy()))
        self.stream.start()
        self.started = time.monotonic()
        self.phase = "record"
        self.heard.set("")
        self.status.set("Listening… Release F8 to finish.")

    def ready(self, result):
        actions, answer, quick = result
        if not actions:
            self.reset(answer or "No matching action.")
            return
        summary = "  →  ".join(actions)
        if actions[0] in SHORTCUTS:
            summary += "\n" + str(SHORTCUTS[actions[0]])
        if self.preview_request or self.preview.get():
            self.reset("Preview only · " + summary)
            return
        self.pending = actions
        if self.fast and quick and self.quick.get():
            self.run()
        else:
            self.phase = "approve"
            self.deadline = time.monotonic() + 30
            self.status.set(summary + "\nFocus the target window, then press F9 within 30 seconds.")

    def run(self):
        self.phase = "run"
        self.deadline = time.monotonic() + 0.1
        self.status.set("Running… Esc stops remaining actions.")

    def step(self):
        down = {k for k in (0x77, 0x78, 0x1b) if ctypes.windll.user32.GetAsyncKeyState(k) & 0x8000}
        pressed = down - self.previous
        self.previous = down
        now = time.monotonic()
        if 0x1b in pressed and self.phase not in ("idle", "load"):
            self.reset("Cancelled.")
        elif self.phase in ("load", "speech", "plan") and self.future.done():
            result = self.future.result()
            if self.phase == "load":
                self.model = result
                self.reset("Ready. Try “open calculator” or type a command and press Enter.")
            elif self.phase == "speech":
                self.request(result, True)
            else:
                self.ready(result)
        elif self.phase in ("idle", "approve") and 0x77 in pressed:
            if self.model:
                self.record()
            else:
                self.reset("Voice unavailable. Rerun setup or use text.")
        elif self.phase == "record" and (0x77 not in down or now-self.started >= 15):
            self.stream.close()
            self.stream = None
            self.phase = "speech"
            self.status.set("Transcribing…")
            self.future = self.pool.submit(recognize, self.model, self.frames)
        elif self.phase == "approve":
            if self.preview.get() or now >= self.deadline:
                self.reset("Approval cancelled or expired.")
            elif 0x78 in pressed:
                self.run()
        elif self.phase == "run":
            if self.preview.get():
                self.reset("Stopped.")
            elif now >= self.deadline and not down:
                if self.root.focus_displayof() and not self.pending[0].startswith("open "):
                    self.reset("Focus another app before approving.")
                    return
                import pyautogui
                execute(self.pending.pop(0), pyautogui)
                self.deadline = time.monotonic() + 0.75
                if not self.pending:
                    self.reset("Command sent.")

    def tick(self):
        try:
            self.step()
        except Exception as exc:
            self.reset(f"{type(exc).__name__} · {exc}")
        self.root.after(35, self.tick)


if __name__ == "__main__":
    root = tk.Tk()
    Pilot(root)
    root.mainloop()
