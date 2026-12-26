"""One window with everything that can be changed about Pilot. Every change applies and saves at once."""
from contextlib import closing
import logging
import os
import re
import threading
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTime, QTimer, Signal
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (QAbstractButton, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMessageBox, QProgressBar,
                               QPushButton, QScrollArea, QSlider, QStackedWidget, QTimeEdit, QVBoxLayout, QWidget)

import access
import addons
import briefing
import everyday
import extras
import fixes
import learning
import mail
import mind
import outside
import pc
import phone
import practice
from home import Home
import prefs
import reflex
import smarthome
from soft import VOICES

STYLE = """
#settings, QScrollArea, #page {background:#0c1220; border:none;}
QLabel {color:#e3ecfc; font:10pt 'Segoe UI';}
QLabel#title {font:600 19pt 'Segoe UI'; color:#f4f8ff;}
QLabel#hint {color:#93a2bd; font:9pt 'Segoe UI';}
QLabel#group {color:#77f8fa; font:600 10pt 'Segoe UI';}
QFrame#card {background:#131c2f; border:1px solid #22304b; border-radius:10px;}
QFrame#line {background:#22304b; max-height:1px; border:none;}
QListWidget#side {background:#0a0f1b; border:none; border-right:1px solid #1d2942; padding:12px 8px; outline:none; font:10.5pt 'Segoe UI'; color:#b9c6de;}
QListWidget#side::item {padding:9px 12px; border-radius:7px; margin:1px 0;}
QListWidget#side::item:hover {background:#141e33;}
QListWidget#side::item:selected {background:#1d3350; color:#77f8fa;}
QPushButton {background:#1d2b45; color:#e3ecfc; border:1px solid #6681ad; border-radius:7px; padding:7px 14px; font:10pt 'Segoe UI';}
QPushButton:hover {background:#263a5c;}
QPushButton:focus, QComboBox:focus, QLineEdit:focus, QTimeEdit:focus {border:2px solid #51f5ff;}
QListWidget#side:focus {border-right:2px solid #51f5ff;}
QPushButton:disabled {color:#66748e; background:#151f33;}
QPushButton#main {background:#1c6b78; border-color:#3aa9b8;}
QPushButton#main:hover {background:#1e717e;}
QComboBox, QLineEdit, QTimeEdit {background:#0c1220; color:#e3ecfc; border:1px solid #6681ad; border-radius:7px; padding:6px 10px; font:10pt 'Segoe UI'; min-height:20px; selection-background-color:#1c6b78;}
QComboBox::drop-down {border:none; width:22px;}
QComboBox QAbstractItemView {background:#131c2f; color:#e3ecfc; border:1px solid #6681ad; selection-background-color:#1d3350; outline:none;}
QSlider::groove:horizontal {height:4px; background:#6a7ea3; border-radius:2px;}
QSlider::sub-page:horizontal {background:#35b7c4; border-radius:2px;}
QSlider::handle:horizontal {width:16px; height:16px; margin:-6px 0; border-radius:8px; background:#dff9ff;}
QProgressBar {background:#0c1220; border:1px solid #6681ad; border-radius:6px; height:10px;}
QProgressBar::chunk {background:#35b7c4; border-radius:5px;}
QScrollBar:vertical {background:transparent; width:10px;}
QScrollBar::handle:vertical {background:#2a3955; border-radius:5px; min-height:30px;}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {background:none; height:0;}
"""
PAGES = ["Talk","Today","Media","Routines","General","Accessibility","Voice","Listening","Practice","Robot","Privacy","Alerts","Email","Smart home","Phone","Add-ons","Pet","Lists","Tracker","Memory","Speed","Help"]
EXAMPLES = [("Computer","Open Spotify · Close Chrome · Put Word on the left · Set volume to 30 · How much battery is left? · Gaming mode"),
            ("Your day","Brief me · What's the weather tomorrow? · Remind me at 5 PM to call Emma · Wake me up at 7 · Focus for 25 minutes"),
            ("Lists","Add milk and eggs to my shopping list · What's on my shopping list? · Remove milk from my shopping list"),
            ("Writing","Start dictation · New line · Scratch that · Stop dictation"),
            ("Writing help","Select text in any app, then: Fix the grammar of this · Make this more polite · Summarize this text · Read this to me · Translate this to Spanish"),
            ("Stories and languages","Tell me a story about a brave robot · How do you say thank you in French? · Be more playful · Talk like a pirate"),
            ("Diary and dates","Dear diary, today I went swimming · Read my diary from yesterday · How many days until Christmas?"),
            ("Quick answers","What's 15 percent of 80? · Convert 5 miles to kilometers · 50 dollars in euros · What time is it in Tokyo?"),
            ("Out and about","Find a restaurant near me · Trains to Berlin · Get me a taxi · Flights to Rome · What movies are playing? · Events near me · Apple stock price · How's the traffic?"),
    ("Phone","Call me · Call me at 5 PM · Call me and tell me the weather · Goodbye"),
    ("Radio","Play the radio · Play jazz radio · Play BBC Radio 4 · Next station · What station is this? · Turn off the radio"),
    ("Podcasts and books","Play the podcast Science Friday · Previous episode · Skip ahead 2 minutes · Play the audiobook Treasure Island · Next chapter · Continue my book"),
    ("Your songs","I love this song · Play my favorite songs · Shuffle · Repeat this song · Skip forward 30 seconds"),
    ("Later","In 30 minutes pause the music · At 11 PM turn off the screen · Every weekday at 8 brief me · What's planned? · Cancel all my plans"),
            ("In your own words","It's way too loud · We're out of milk · Give me a shout in ten minutes about the oven · Actually, make it 15 · Do that again"),
            ("Finding out","Look into electric cars and tell me when you're done · What's the news? · What does this error mean?"),
            ("Email","Check my email · Anything important in my inbox? · Read the email from Sarah · Email Tom saying I'll be late · Reply saying thanks · Archive it"),
            ("Goals","Get me ready to study · Help me wind down · It's movie time · Any ideas? · Stop suggesting things"),
            ("Water, habits and money","I drank a glass of water · Track reading as a habit · I did my reading habit · How are my habits? · I spent 12 euros on lunch · How much did I spend this month?"),
            ("People and learning","Sarah's birthday is on March 3 · Whose birthday is next? · Make a flashcard, capital of Peru, answer Lima · Test my flashcards"),
            ("Calm","Play rain sounds · Play ocean waves for 30 minutes · Stop the sound · Start a breathing exercise"),
            ("Files and windows","Tidy up my downloads · Undo the sorting · What's taking up my space? · Find duplicate files · Zip the holiday folder · Save this layout as work · Use my work layout"),
            ("Words and numbers","What does ubiquitous mean? · How do you spell necessary? · What rhymes with moon? · 15 percent tip on 60 · Split 120 between 4 people · Make me a password"),
            ("Sky and history","When is sunset? · What's the moon phase? · How is the air quality? · What happened on this day?"),
            ("Meetings and recordings","Take meeting notes · Mark that as important · Pilot, stop the notes · Summarize my last meeting · Transcribe the recording interview · Make subtitles for the video holiday"),
            ("Text you selected","Make this uppercase · Sort these lines · Number this list · Remove the line breaks · How many words are in this?"),
            ("At your desk","What color is under my mouse? · Keep this window on top · Make this window see-through · Turn on clipboard history · What did I copy before? · What's my screen time?"),
            ("Cooking","Give me a recipe for pancakes · What can I cook with chicken? · Next step · Repeat that step · What are the ingredients? · Put the ingredients on my shopping list"),
            ("Move and focus","Start a 10 minute workout · Let's do a stretching break · Stop the workout · Focus for 25 minutes · How much did I focus this week?"),
            ("Handy","Make a QR code for what I copied · How far is Paris from London? · Monthly payment for a loan of 500000 at 8 percent over 5 years · How long does it take to drive 240 km at 80 km per hour? · What's SOS in Morse code? · Start a metronome at 100 beats per minute"),
            ("Sums and planning","Solve 2x plus 5 equals 15 · What's the average of 4, 8 and 15? · Split Anna, Ben, Cara and Dan into two teams · When it's 5 PM in London, what time is it here? · Make a packing list for a beach trip"),
            ("Around the house","I put my keys in the drawer · Where are my keys? · Split 90 euros between 4 people with 10 percent tip · What's the tip on 48 dollars? · What's 255 in binary? · What's the area of a circle with radius 5?"),
            ("Pressing things","Click on sign in · Press the save button · Click the second link · Tick the remember me box · What can I click?"),
            ("Calendar","Add an event tomorrow at 3 called dentist · What's on my calendar this week? · When is my next event? · My exam is on March 5 · How many days until my exam? · Cancel the dentist appointment"),
            ("How you are","I slept 7 hours · Log my mood as good · How was my mood this week? · I weigh 70 kilos"),
            ("Your time","I read for 30 minutes · How much did I read this week? · How was my week?"),
            ("Sticky notes","Make a sticky note, buy milk · Make a pink sticky note saying call Emma · Read my sticky notes · Hide my sticky notes · Remove the milk sticky note"),
            ("Searching a site","Search Wikipedia for black holes · Look for headphones on Amazon · Show me pictures of Iceland"),
            ("Out and about","Directions to the airport · Find a pharmacy nearby · What's the bitcoin price? · Tech news · Save this link as recipes · Open my recipes link"),
            ("One app's sound","Mute Chrome · Turn down Spotify · Set Chrome volume to 50"),
            ("Changing plans","Add 5 minutes to the timer · Pause the timer · Resume the timer · Move my dentist reminder to 5 PM · What's on my to do list? · Mark buy milk as done · When I open Chrome, remind me to check my mail · Be quiet for an hour"),
            ("Folders and Windows","How big is my downloads folder? · Rename the file ideas to plans · Delete the file ideas · Turn on Bluetooth · Print this page · Scroll to the top · Record my screen · Close everything except Chrome · Create a new Word document · Press enter twice · Move this window to the other screen · Zoom in twice · Reopen the closed tab · Lock in 10 minutes · Create a folder called holiday · Make a text file called ideas · Switch to dark mode · Run a speed test · Show me pictures of a red panda"),
            ("Looking back","Good night · How was my week?"),
            ("Just for fun","Tell me a fun fact · Truth or dare · Give me a journal prompt · Flip a coin ten times · Give me a quote · Word of the day · Tell me a tongue twister · Would you rather · What should we talk about?"),
            ("Texts you use often","Copy a text, then: Save my clipboard as address · Paste my address"),
            ("Cat and games","Feed the cat · Throw the ball for the cat · Play Snake · Play chess · Play solitaire · Play minesweeper · Play connect four · Play 2048"),
            ("Games by voice","Twenty questions · Quiz me · Hangman · Riddles · True or false · Quiz me on capitals · Math quiz · Spelling bee · Word chain · Guess the number · Rock paper scissors"),
            ("Teaching","When I say movie time, open Netflix and set volume to 40 · Remember that my dog is called Rex"),
            ("Fun","Flip a coin · Roll two dice · Choose between pizza and pasta · Dance · Come here"),
            ("Easier to use","Make your text bigger · Turn on high contrast · Keep still · Use simple words"),
            ("Privacy","What did you send online? · Open your privacy settings · Back up everything you know"),
            ("When I hear you wrong","That's not what I said · No, I said open Discord · Open voice practice"),
            ("Any time","Stop · Say that again · Open your settings · Go to sleep")]


class Switch(QAbstractButton):
    def __init__(self, name):
        super().__init__()
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(name)
        self.setFixedSize(44,24)

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            strong = prefs.get("contrast")
            p.setPen(QPen(QColor(access.color("#51f5ff")),3) if self.hasFocus() else QPen(QColor("#ffffff" if strong else "#35b7c4" if self.isChecked() else "#7286aa"),1))
            p.setBrush(QColor(access.color("#1c6b78") if self.isChecked() else access.color("#1d2b45")))
            p.drawRoundedRect(QRectF(1.5,1.5,41,21),10.5,10.5)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#f1fbff" if self.isChecked() else "#93a2bd"))
            p.drawEllipse(QPointF(32 if self.isChecked() else 12,12),8,8)


# (name, minutes, what Pilot says)
CARE = (("Rest your eyes",20,"look at something far away for twenty seconds"),("Stretch",60,"stand up and stretch a little"),("Drink water",120,"drink a glass of water"))


class Page(QScrollArea):
    def __init__(self, title, text=""):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget(objectName="page")
        self.box = QVBoxLayout(body)
        self.box.setContentsMargins(30,24,30,24)
        self.box.setSpacing(10)
        self.box.setAlignment(Qt.AlignTop)
        self.box.addWidget(QLabel(title,objectName="title"))
        if text:
            self.box.addWidget(hint(text))
        self.setWidget(body)
        self.card = None

    def group(self, name=""):
        if name:
            self.box.addSpacing(6)
            self.box.addWidget(QLabel(name,objectName="group"))
        frame = QFrame(objectName="card")
        self.card = QVBoxLayout(frame)
        self.card.setContentsMargins(16,6,16,6)
        self.card.setSpacing(0)
        self.box.addWidget(frame)
        return self.card

    def row(self, title, text, *controls):
        if self.card.count():
            self.card.addWidget(QFrame(objectName="line"))
        holder = QWidget()
        line = QHBoxLayout(holder)
        line.setContentsMargins(0,10,0,10)
        line.setSpacing(12)
        words = QVBoxLayout()
        words.setSpacing(2)
        name = QLabel(title)
        name.setTextFormat(Qt.PlainText)
        name.setWordWrap(True)
        words.addWidget(name)
        if text:
            words.addWidget(hint(text))
        line.addLayout(words,1)
        for control in controls:
            label = control.text() if isinstance(control,QPushButton) else ""
            if not control.accessibleName():  # "Remove, milk" and not only "milk".
                control.setAccessibleName(f"{label}, {title}" if label and label!=title else title)
            if text:
                control.setAccessibleDescription(text)
            line.addWidget(control,0,Qt.AlignVCenter)
        self.card.addWidget(holder)
        return holder


def hint(text):
    label = QLabel(text,objectName="hint")
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    return label


def button(text, action, main=False):
    made = QPushButton(text)
    if main:
        made.setObjectName("main")
    made.clicked.connect(lambda checked=False:action())
    return made


class Week(QWidget):
    """The last seven days of a habit as dots, today on the right."""
    def __init__(self, days):
        super().__init__()
        self.days = days
        self.setFixedSize(112,18)
        self.setAccessibleName(f"Done on {sum(days)} of the last 7 days")
        self.setToolTip(self.accessibleName())

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            for i, done in enumerate(self.days):
                p.setPen(QPen(QColor("#35b7c4") if done else QColor("#7083a5"),1.5))
                p.setBrush(QColor("#35b7c4") if done else Qt.NoBrush)
                p.drawEllipse(QPointF(9+i*15.5,9),5,5)


class Combo(QComboBox):
    """Scrolling the page must not change the choice under the pointer."""
    def __init__(self, options, chosen, changed):
        super().__init__()
        self.setMinimumWidth(190)
        self.setMaximumWidth(270)
        self.setFocusPolicy(Qt.StrongFocus)
        for text, value in options:
            self.addItem(text,value)
        self.setCurrentIndex(max(0,self.findData(chosen)))
        self.activated.connect(lambda i:changed(self.itemData(i)))

    def wheelEvent(self, event):
        event.ignore()

    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor("#93a2bd"),1.8,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            x, y = self.width()-16, self.height()/2
            p.drawPolyline([QPointF(x-4,y-2),QPointF(x,y+2),QPointF(x+4,y-2)])


class Slider(QSlider):
    def wheelEvent(self, event):
        event.ignore()


class Settings(Home,QWidget):
    told = Signal(object,str)  # A label and its new text, from work in the background.
    changed = Signal(str)  # A page to show again.

    def __init__(self, robot):
        super().__init__(None,Qt.Window,objectName="settings")
        self.setAttribute(Qt.WA_StyledBackground)
        self.robot, self.live = robot, robot.live
        self.setWindowTitle("Pilot settings")
        self.setWindowIcon(robot.default_icon)
        self.looks = None
        self.restyle()
        self.setMinimumSize(720,480)
        self.resize(920,660)
        self.side = QListWidget(objectName="side")
        self.side.setAccessibleName("Settings pages")
        self.pages = QStackedWidget()
        self.side.setFixedWidth(round(168*prefs.get("textsize")/100))
        line = QHBoxLayout(self)
        line.setContentsMargins(0,0,0,0)
        line.setSpacing(0)
        line.addWidget(self.side)
        line.addWidget(self.pages,1)
        self.told.connect(self.tell)
        self.changed.connect(lambda page:self.rebuild([page]))
        self.meter = self.heard = self.answer = None
        for name in PAGES:
            self.side.addItem(name)
            self.pages.addWidget(getattr(self,"page_"+name.lower().replace(" ","_").replace("-",""))())
        self.side.currentRowChanged.connect(self.turn)
        QShortcut(QKeySequence(Qt.Key_Escape),self,self.close)
        QShortcut(QKeySequence("Ctrl+PgDown"),self,lambda:self.side.setCurrentRow((self.side.currentRow()+1)%len(PAGES)))
        QShortcut(QKeySequence("Ctrl+PgUp"),self,lambda:self.side.setCurrentRow((self.side.currentRow()-1)%len(PAGES)))
        self.side.setCurrentRow(0)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

    # Window --------------------------------------------------------------------------

    def open(self, page="General"):
        self.rebuild()
        self.side.setCurrentRow(PAGES.index(page if page in PAGES else "General"))
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()
        if page=="Talk":
            self.entry.setFocus()

    def restyle(self):
        """Text size and colors, also right after they were changed by voice."""
        if self.looks!=access.signature():
            self.looks = access.signature()
            self.setStyleSheet(access.style(STYLE))
            if hasattr(self,"side"):
                self.side.setFixedWidth(round(168*prefs.get("textsize")/100))

    def rebuild(self, names=PAGES):
        """Show what is saved now. Voice commands can change most of it too."""
        for name in names:
            i = PAGES.index(name)
            old, spot = self.pages.widget(i), self.pages.widget(i).verticalScrollBar().value()
            new = getattr(self,"page_"+name.lower().replace(" ","_").replace("-",""))()
            showing = self.pages.currentIndex()
            self.pages.insertWidget(i,new)
            self.pages.removeWidget(old)
            old.deleteLater()
            self.pages.setCurrentIndex(showing)
            QTimer.singleShot(0,new,lambda n=new,s=spot:n.verticalScrollBar().setValue(s))

    def turn(self, i):
        if PAGES[i] in ("Today","Media","Routines","Accessibility","Privacy","Listening","Practice","Lists","Memory","Speed","Email","Smart home","Phone","Add-ons","Pet"):
            self.rebuild([PAGES[i]])
        if PAGES[i]!="Practice":
            self.stop_practice()
        self.pages.setCurrentIndex(i)

    def showEvent(self, event):
        self.timer.start(80)

    def hideEvent(self, event):
        self.timer.stop()
        self.stop_practice()  # Otherwise Pilot would stay deaf to requests.

    def tick(self):
        self.restyle()
        if PAGES[self.side.currentRow()]=="Media":
            self.media_tick()
        page = PAGES[self.pages.currentIndex()]
        if page=="Listening":
            self.meter.setValue(min(100,round((self.live.mic_level**.5)*230)))
            who, text, when = self.live.caption
            self.heard.setText(f"Last heard: “{text}”" if text and time.monotonic()-when<30 else "Say something and watch the bar." if not self.live.muted.is_set() else "The microphone is muted.")
        elif page=="Practice":
            self.follow_practice()
        elif page=="Talk":
            words = {"think":"Thinking…","speak":"Talking","confirm":"Waiting for a yes or no","mute":"Muted","error":"Something is wrong with the microphone or speakers","wait":"Waiting for “Pilot”","listen":"Listening"}
            self.state.setText(words.get("mute" if self.live.muted.is_set() and self.live.state!="speak" else self.live.state,""))
            self.mute.setText("Resume listening" if self.live.muted.is_set() else "Mute microphone")
            if self.live.last_heard!=self.misheard and not self.wrong.hasFocus():
                self.misheard = self.live.last_heard
                self.wrong.setText(self.misheard)
            said = re.sub(r"<[^>]*>","",self.live.last_reply)
            if self.answer.text()!=said:
                self.answer.setText(said)

    def tell(self, label, text):
        try:
            label.setText(text)
        except RuntimeError:  # That page was rebuilt in the meantime.
            pass

    def work(self, label, job):
        """Run something slow without freezing the window, then show what it says."""
        label.setText("One moment…")
        def run():
            try:
                text = job()
            except Exception as error:
                logging.warning("Settings action failed (%s)",type(error).__name__)
                text = "That didn't work. Please try again."
            self.told.emit(label,text)
        threading.Thread(target=run,daemon=True).start()

    def save(self, name, value):
        try:
            prefs.put(name,value)
        except OSError:
            QMessageBox.warning(self,"Pilot","This choice couldn't be saved.")

    def switch(self, name, value, changed):
        made = Switch(name)
        made.setChecked(value)
        made.toggled.connect(changed)
        return made

    def linked(self, title, action):
        """A switch for an entry of the right-click menu. Both always agree."""
        made = self.switch(title,action.isChecked(),action.setChecked)
        action.toggled.connect(made.setChecked)
        return made

    def slider(self, name, unit="%"):
        low, high = prefs.LIMITS[name]
        made, label = Slider(Qt.Horizontal), QLabel()
        made.setRange(low//5*5,high)
        made.setSingleStep(5)
        made.setPageStep(10)
        made.setFixedWidth(190)
        made.setValue(prefs.get(name))
        label.setFixedWidth(46)
        def show(value):
            label.setText(f"{value}{unit}")
        def keep():
            self.save(name,made.value())
        show(made.value())
        made.valueChanged.connect(show)
        made.valueChanged.connect(lambda _:None if made.isSliderDown() else keep())
        made.sliderReleased.connect(keep)
        return made, label

    # Pages ---------------------------------------------------------------------------

    def page_talk(self):
        page = Page("Talk to Pilot","Type instead of speaking. This works even while the microphone is muted.")
        card = page.group()
        line = QHBoxLayout()
        line.setContentsMargins(0,10,0,10)
        line.setSpacing(10)
        self.entry = QLineEdit(placeholderText="Ask or tell Pilot anything")
        self.entry.setAccessibleName("Message to Pilot")
        self.entry.setMaxLength(500)
        self.entry.returnPressed.connect(self.send)
        line.addWidget(self.entry,1)
        line.addWidget(button("Send",self.send,True))
        card.addLayout(line)
        self.state = hint("")
        card.addWidget(self.state)
        self.answer = QLabel("")
        self.answer.setTextFormat(Qt.PlainText)
        self.answer.setWordWrap(True)
        self.answer.setTextInteractionFlags(Qt.TextSelectableByMouse|Qt.TextSelectableByKeyboard)
        self.answer.setAccessibleName("Pilot's answer")
        self.answer.setContentsMargins(0,8,0,12)
        card.addWidget(self.answer)
        page.group("Did Pilot hear you wrong?")
        self.wrong = QLineEdit(self.live.last_heard)
        self.wrong.setPlaceholderText("Your last spoken request appears here")
        self.wrong.setAccessibleName("What you really said")
        self.wrong.setMaxLength(200)
        self.wrong.returnPressed.connect(self.put_right)
        self.misheard = self.live.last_heard
        line = QHBoxLayout()
        line.setContentsMargins(0,10,0,4)
        line.setSpacing(10)
        line.addWidget(self.wrong,1)
        line.addWidget(button("Remember",self.put_right))
        page.card.addLayout(line)
        self.fixed = hint("Change it to what you really said. You can also say “That's not what I said”.")
        self.fixed.setContentsMargins(0,0,0,10)
        page.card.addWidget(self.fixed)
        page.group("Shortcuts")
        page.row("Today's briefing","Weather, plans and headlines",button("Brief me",lambda:self.live.ask("Brief me")))
        page.row("Focus time","25 minutes, then a break",button("Start",lambda:self.live.ask("Start a focus session")))
        self.mute = button("Mute microphone",self.robot.toggle_mute)
        page.row("Microphone","You can also double-click the robot",self.mute)
        page.row("Stop talking","You can also click the robot, or press Ctrl+Alt+Space in any app. Ctrl+Alt+T opens this page.",button("Stop",self.live.call))
        return page

    def send(self):
        text = self.entry.text().strip()
        if text:
            self.live.ask(text)
            self.entry.clear()

    def put_right(self):
        meant = self.wrong.text().strip()
        if not self.misheard or not meant:
            self.fixed.setText("Say something to Pilot first. Then correct it here.")
        elif practice.words(meant)==practice.words(self.misheard):
            self.fixed.setText("That is what I heard. Change the words that are wrong.")
        elif fixes.learn(self.misheard,meant):
            self.fixed.setText("Thank you. I'll remember that. You can see it under Memory.")
        else:
            self.fixed.setText("I can't turn that one into a rule. It sounds too different, contains something private, differs in a number or a word like “on” and “off”, or what I heard is a real command or app.")

    def page_general(self):
        page = Page("General")
        page.group("You")
        name, said = QLineEdit(briefing.name(),placeholderText="Your name"), hint("What Pilot calls you")
        name.setMaxLength(40)
        name.setFixedWidth(190)
        def save_name():
            wanted = " ".join(name.text().split())
            if wanted and wanted!=briefing.name():
                said.setText(learning.add_fact("my name is "+wanted))
        name.editingFinished.connect(save_name)
        page.row("Name","",name)
        page.card.addWidget(said)
        home = everyday._config()
        city, found = QLineEdit(home.get("city",""),placeholderText="Your city"), hint("Used for the weather and your briefing")
        city.setMaxLength(60)
        city.setFixedWidth(190)
        def save_city():
            wanted = city.text().strip()
            if wanted and wanted!=everyday._config().get("city",""):
                self.work(found,lambda:everyday.set_city(wanted))
        city.returnPressed.connect(save_city)
        page.row("City","",city,button("Save",save_city))
        page.card.addWidget(found)
        page.row("Temperature","",Combo([("Automatic",""),("Celsius","celsius"),("Fahrenheit","fahrenheit")],home.get("units",""),
                 lambda units:everyday._config({**{k:v for k,v in everyday._config().items() if k!="units"},**({"units":units} if units else {})})))
        page.group("Pilot")
        page.row("Only respond to “Pilot”","Off means it answers everything it hears",self.linked("Only respond to Pilot",self.robot.wake))
        page.row("Keep listening after a reply","How long you can go on without saying “Pilot”",
                 Combo([("10 seconds",10),("30 seconds",30),("1 minute",60),("5 minutes",300)],prefs.get("followup"),lambda v:self.save("followup",v)))
        page.row("Start with Windows","Pilot opens when you sign in",self.switch("Start with Windows",pc._startup_link().exists(),self.startup))
        page.group("More")
        page.row("Windows settings","Wi-Fi, Bluetooth, display and everything else",button("Open",lambda:os.startfile("ms-settings:")))
        page.row("Reset these settings","Back to how they were at first. What Pilot learned, your voice and your lists stay.",button("Reset",self.reset))
        return page

    def page_accessibility(self):
        page = Page("Accessibility","Make Pilot easier to see, hear, follow and use.")
        page.group("Seeing")
        page.row("Text in this window","",Combo([("Normal",100),("Large",115),("Larger",130),("Largest",150)],min(access.SIZES,key=lambda n:abs(n-prefs.get("textsize"))),lambda v:self.save("textsize",v)))
        page.row("Subtitles and captions","",Combo([("Small",9),("Normal",11),("Large",14),("Very large",18)],min((9,11,14,18),key=lambda n:abs(n-prefs.get("subtitle"))),lambda v:self.save("subtitle",v)))
        page.row("High contrast","White and yellow on black, here and in the subtitles",self.switch("High contrast",prefs.get("contrast"),lambda on:self.save("contrast",on)))
        page.row("Less movement","The robot and the cat keep still. No dancing, trembling or walking.",self.switch("Less movement",prefs.get("still"),lambda on:self.save("still",on)))
        page.group("Hearing")
        page.row("Subtitles when Pilot talks","Ringing alarms are always shown on the screen too",self.linked("Subtitles when Pilot talks",self.robot.switches["subtitles"]))
        page.row("Speaking speed","",*self.slider("speed"))
        page.group("Speaking and thinking")
        page.row("Wait longer while I think","For slow speech or long pauses in a sentence",self.switch("Wait longer while I think",prefs.get("pause")=="patient",lambda on:self.save("pause","patient" if on else "normal")))
        page.row("Simple words","Short sentences and common words in conversations",self.switch("Simple words",prefs.get("plain"),lambda on:self.save("plain",on)))
        page.group("Without voice or mouse")
        page.row("Type instead of talking","Ctrl+Alt+T in any app opens the Talk page. Ctrl+Alt+Space makes Pilot stop and listen.",button("Open",lambda:self.side.setCurrentRow(PAGES.index("Talk"))))
        page.row("Keys in this window","Tab moves, Space changes, Ctrl+Page Down and Ctrl+Page Up turn pages, Escape closes.")
        return page

    def startup(self, on):
        try:
            pc.run("start with windows" if on else "stop starting with windows")
        except Exception as error:
            logging.warning("Startup choice failed (%s)",type(error).__name__)
            QMessageBox.warning(self,"Pilot","Windows didn't allow that change.")

    def reset(self):
        if QMessageBox.question(self,"Pilot","Put speed, volume, microphone, briefing and the other choices in this window back to normal?")==QMessageBox.Yes:
            prefs.reset()
            self.live.dialogue.style = "auto"
            self.live.reopen.set()
            self.rebuild()

    def page_voice(self):
        page = Page("Voice")
        page.group("Speaker")
        voices = getattr(self.live,"voices",None)
        if voices:
            pick = Combo([(n+(" · soft" if n in VOICES else ""),n) for n in voices.available],voices.name,lambda n:self.live.ask("Use voice "+n))
            page.row("Voice","Choosing one saves it",pick,button("Preview",lambda:self.live.ask("Preview "+pick.currentData())))
        else:
            page.row("Voice","The voices are still loading. Open this page again in a moment.")
        page.row("Tone","Automatic fits the conversation",Combo([("Automatic" if t=="auto" else t.title(),t) for t in prefs.CHOICES["tone"]],self.live.dialogue.style,self.tone))
        page.row("Expression","How much feeling you hear in the voice and see on the robot's face",Combo([("Subtle","subtle"),("Natural","natural"),("Strong","strong")],prefs.get("expression"),lambda v:self.save("expression",v)))
        page.row("Temper","Being rude makes it angry for a few minutes. Saying sorry helps. It still does what you ask.",Combo([("Never angry","off"),("Normal","normal"),("Short-tempered","short")],prefs.get("temper"),lambda v:self.save("temper",v)))
        page.row("Real laughs and sighs","An expressive voice for happy, sad, angry and surprising moments. It starts about a second later. Works with Luna, Hazel, Ivy, Emma, Leo and George.",self.switch("Real laughs and sighs",prefs.get("feelings"),lambda on:self.save("feelings",on)))
        page.row("Character","How it talks with you. It turns serious when you're upset.",Combo([(c.title(),c) for c in prefs.CHOICES["character"]],prefs.get("character"),lambda v:self.save("character",v)))
        page.group("Sound")
        page.row("Speaking speed","",*self.slider("speed"))
        page.row("Volume of Pilot's voice","Alarms always ring at full volume",*self.slider("volume"))
        page.row("Quiet at night","Speaks more softly between 10 PM and 7 AM",self.switch("Quiet at night",prefs.get("night"),lambda on:self.save("night",on)))
        page.row("Try it","",button("Say something",lambda:self.live.ask("Current voice")))
        return page

    def tone(self, tone):
        self.save("tone",tone)
        self.live.dialogue.style = tone

    def devices(self, kind):
        try:
            import sounddevice as sd
            from live import audio_devices
            names = list(audio_devices(sd,kind))
        except Exception as error:
            logging.warning("Devices unavailable (%s)",type(error).__name__)
            names = []
        saved = prefs.get("mic" if kind=="input" else "speaker")
        return [("Windows default",""),*((n,n) for n in names),*([(saved+" (not connected)",saved)] if saved and saved not in names else [])]

    def microphone(self, name):
        self.save("mic",name)
        self.live.reopen.set()

    def page_listening(self):
        page = Page("Listening")
        page.group("Devices")
        page.row("Microphone","",Combo(self.devices("input"),prefs.get("mic"),self.microphone))
        self.meter = QProgressBar()
        self.meter.setRange(0,100)
        self.meter.setTextVisible(False)
        self.meter.setFixedWidth(190)
        page.row("Microphone level","",self.meter)
        self.heard = hint("")
        page.card.addWidget(self.heard)
        page.card.addSpacing(8)
        page.row("Speakers","",Combo(self.devices("output"),prefs.get("speaker"),lambda n:self.save("speaker",n)))
        page.row("Show my words while I talk","Your words appear next to the robot as you say them. Needs a graphics card, and subtitles turned on.",self.switch("Show my words while I talk",prefs.get("livewords"),lambda on:self.save("livewords",on)))
        page.group("Background noise")
        page.row("Remove background noise","Fans, typing and other people in the distance. Works on this computer.",self.switch("Remove background noise",prefs.get("denoise"),lambda on:self.save("denoise",on)))
        import hearing
        known = hearing.known()
        page.row("Only listen to me","Ignores other people and the TV. It needs about ten seconds of your voice, which stay on this computer." if not known else "Ignores other people and the TV. Your voice sample stays on this computer.",
                 *([self.switch("Only listen to me",prefs.get("myvoice"),lambda on:threading.Thread(target=self.live.whose_voice,args=("mine" if on else "everyone",),daemon=True).start()),button("Delete my voice",lambda:(self.live.whose_voice("forget"),self.rebuild(("Listening",))))] if known else []),
                 button("Learn again" if known else "Learn my voice",lambda:self.live.ask("Learn my voice")))
        page.group("Conversation")
        page.row("Ignore videos and music","While other sound plays on this computer, say “Pilot” first. Pause, stop, next and volume also work without it.",
                 self.switch("Ignore videos and music",prefs.get("guard"),lambda on:self.save("guard",on)))
        page.row("Talking over Pilot","Choose “Harder” if noise cuts it off, or “Easier” if it doesn't stop for you. Clicking the robot always works.",
                 Combo([("Easier","easy"),("Normal","normal"),("Harder","careful"),("Off","off")],prefs.get("interrupt"),lambda v:self.save("interrupt",v)))
        page.row("Wait for me to finish","How long a pause ends your sentence",
                 Combo([("Quick answers","quick"),("Normal","normal"),("Let me think","patient")],prefs.get("pause"),lambda v:self.save("pause",v)))
        return page

    def page_practice(self):
        page = Page("Voice practice","Read sentences aloud, so that you can see how well Pilot hears you. It takes about five minutes, and you can stop at any time. "
                    "Nothing you read is carried out. The recordings stay on this computer.")
        page.group()
        going = self.live.practice
        self.sentence = QLabel(going.sentence if going else "")
        self.sentence.setTextFormat(Qt.PlainText)
        self.sentence.setWordWrap(True)
        self.sentence.setObjectName("title")
        self.sentence.setAlignment(Qt.AlignCenter)
        self.sentence.setContentsMargins(0,28,0,28)
        self.sentence.setAccessibleName("Sentence to read")
        page.card.addWidget(self.sentence)
        self.level = QProgressBar()
        self.level.setRange(0,100)
        self.level.setTextVisible(False)
        self.level.setAccessibleName("Microphone level")
        page.card.addWidget(self.level)
        self.coach = QLabel("")
        self.coach.setTextFormat(Qt.PlainText)
        self.coach.setWordWrap(True)
        self.coach.setAlignment(Qt.AlignCenter)
        self.coach.setContentsMargins(0,10,0,6)
        page.card.addWidget(self.coach)
        line = QHBoxLayout()
        line.setContentsMargins(0,4,0,12)
        line.setSpacing(10)
        line.addStretch(1)
        self.go = button("Start",self.start_practice,True)
        self.leave = button("Skip this one",lambda:self.live.practice and self.live.practice.skip())
        line.addWidget(self.go)
        line.addWidget(self.leave)
        line.addStretch(1)
        page.card.addLayout(line)
        page.group("Your recordings")
        self.score = QLabel("")
        self.score.setTextFormat(Qt.PlainText)
        self.score.setWordWrap(True)
        self.score.setContentsMargins(0,10,0,10)
        page.card.addWidget(self.score)
        self.scored = None
        page.row("Delete my recordings","The practice starts from the beginning after that.",button("Delete",self.drop_practice))
        self.follow_practice()
        return page

    def follow_practice(self):
        going = self.live.practice
        if going and not going.sentence:  # That was the last one.
            self.stop_practice()
            going = None
        muted = self.live.muted.is_set()
        ready = getattr(self.live,"whisper",None) is not None
        show = going.sentence if going else "Ready when you are" if ready else "One moment, the listening model is still loading"
        if self.sentence.text()!=show:
            self.sentence.setText(show)
        text = "The microphone is muted. Double-click the robot to turn it on." if muted else going.message if going else "Sit where you normally sit, and talk the way you normally do."
        if self.coach.text()!=text:
            self.coach.setText(text)
        self.level.setValue(min(100,round((self.live.mic_level**.5)*230)) if going else 0)
        self.go.setText("Stop" if going else "Start")
        self.go.setEnabled(bool(going) or ready and not muted)
        self.leave.setEnabled(bool(going))
        mark = (bool(going),len(going.todo) if going else -1)
        if mark!=self.scored:
            self.scored = mark
            self.score.setText(practice.summary() or "Nothing recorded yet.")

    def start_practice(self):
        self.live.practise(not self.live.practice)
        self.follow_practice()

    def stop_practice(self):
        if self.live.practice:
            self.live.practise(False)

    def drop_practice(self):
        self.stop_practice()
        practice.forget()
        self.rebuild(["Practice"])

    def page_robot(self):
        from companion import SIZES
        robot = self.robot
        page = Page("Robot")
        page.group("Look")
        shown = next((n for n,a in robot.skin_actions.items() if a.isChecked()),"Animated Nova")
        look = Combo([(n,n) for n in robot.skin_actions],shown,robot.pick)
        for i in range(look.count()):
            look.setItemIcon(i,robot.skin_actions[look.itemData(i)].icon())
        page.row("Design","",look)
        page.row("Size","",Combo([(n,s) for n,s in SIZES.items()],robot.width(),robot.change_size))
        page.row("Position","Drag the robot anywhere you like",button("Bottom right",robot.reset))
        page.row("Click through","Mouse clicks go to the app underneath",self.linked("Click through",robot.pass_through))
        page.group("Text beside the robot")
        page.row("Subtitles when it talks","",self.linked("Subtitles",robot.switches["subtitles"]))
        page.row("Show what it heard","",self.linked("Show what it heard",robot.switches["captions"]))
        page.row("Text size","",Combo([("Small",9),("Normal",11),("Large",14),("Very large",18)],prefs.get("subtitle"),lambda v:self.save("subtitle",v)))
        page.row("Show running timers","A small countdown by the robot",self.switch("Show running timers",prefs.get("countdown"),lambda on:self.save("countdown",on)))
        page.group("Tricks")
        page.row("Show me","",*(button(t.title(),lambda t=t:self.live.ask(t)) for t in ("dance","jump","spin","wave")))
        return page

    def page_privacy(self):
        robot = self.robot
        page = Page("Privacy","Speech, conversation and pictures of the screen are processed on this computer.")
        page.group("Internet")
        page.row("Look things up online","Facts, news, research, exchange rates and skills. The topic is sent to sites such as Wikipedia and Google News.",self.linked("Look things up online",robot.switches["online"]))
        page.group("Where Pilot went online today")
        for site, (count,why,last) in sorted(outside.today().items(),key=lambda s:s[1][2],reverse=True)[:20]:
            page.row(site,f"For {why}, "+(f"{count} times, last" if count>1 else "once,")+f" at {last}")
        if not outside.today():
            page.row("Nowhere","Pilot hasn't contacted any website today")
        page.row("Clear this list","Kept for a week, without what was asked. It doesn't cover pages opened in your browser, or tools you connected yourself.",button("Clear",lambda:(outside.clear(),self.rebuild(["Privacy"]))))
        page.group("This computer")
        page.row("Screen questions","Pilot looks only when you ask, and never saves the picture",self.linked("Screen questions",robot.look))
        page.row("Learn about me from chats","Remembers things you say about yourself, and what longer conversations were about",self.linked("Learn about me",robot.switches["learn"]))
        import desk
        def keep(what):
            return lambda on:(desk.do_keep(what,on),None)[1]
        page.row("Clipboard history","Remembers the last twenty texts you copied, until Pilot closes. Password managers are skipped. Say “What did I copy before?”",self.switch("Clipboard history",prefs.get("clips"),keep("clips")))
        page.row("Screen time","Counts how long you use each app, not what you do there. Say “What's my screen time?”",self.switch("Screen time",prefs.get("apptime"),keep("apptime")),button("Erase",desk.do_apptime_drop))
        page.group("Permission")
        page.row("Pilot asks first","Before shutting down, restarting, emptying the recycle bin, opening a website it hasn't opened before, sending an email, running an uninstaller or a connected tool, or erasing what it learned. This can't be turned off.")
        return page

    def page_alerts(self):
        page = Page("Alerts","Pilot can speak up by itself while it's open and not muted.")
        page.group("Daily briefing")
        wanted = prefs.get("briefing")
        at = QTimeEdit(QTime.fromString(wanted or "08:00","HH:mm"))
        at.setDisplayFormat("HH:mm")
        at.setButtonSymbols(QTimeEdit.NoButtons)
        at.setFixedWidth(76)
        at.setEnabled(bool(wanted))
        on = self.switch("Daily briefing",bool(wanted),lambda _:None)
        def keep(*_):
            at.setEnabled(on.isChecked())
            self.save("briefed","")
            self.save("briefing",at.time().toString("HH:mm") if on.isChecked() else "")
        on.toggled.connect(keep)
        at.editingFinished.connect(lambda:on.isChecked() and at.time().toString("HH:mm")!=prefs.get("briefing") and keep())
        page.row("Tell me about my day","Weather, plans and headlines, once a day",at,on)
        page.row("Hear it now","",button("Brief me",lambda:self.live.ask("Brief me")))
        page.group("Ideas of its own")
        page.row("Suggestions","A break, an app you usually open now, or news about things you said you like (that topic is sent to Google News). It asks before doing anything, and stays quiet during full-screen games and films.",
                 Combo([("Off","off"),("Now and then","calm"),("Often","lively")],prefs.get("initiative"),lambda v:self.save("initiative",v)))
        page.row("Hear one now","",button("Any ideas?",lambda:self.live.ask("Any ideas?")))
        page.group("Look after yourself")
        with closing(everyday.db()) as con:
            known = {label for label, in con.execute("SELECT label FROM timers WHERE kind='reminder' AND repeat LIKE 'm%'")}
        for title, every, label in CARE:
            page.row(title,f"Every {everyday.duration(every*60)}, while Pilot is open",self.switch(title,label in known,lambda on,every=every,label=label:self.care(on,every,label)))
        page.group("Battery")
        page.row("Low battery warning","At 15 percent, when it isn't plugged in",self.switch("Low battery warning",prefs.get("battery"),lambda v:self.save("battery",v)))
        return page

    def care(self, on, every, label):
        """A repeating reminder that is one switch instead of a sentence."""
        with closing(everyday.db()) as con:
            con.execute("DELETE FROM timers WHERE kind='reminder' AND label=? AND repeat LIKE 'm%'",(label,))
        if on:
            everyday.schedule("reminder",label,repeat=f"m{every}")
        self.rebuild(["Lists"])

    def page_email(self):
        page = Page("Email","Check, read, answer and tidy up your Gmail by voice. Every email is read to you first and only goes out after your yes.")
        if mail.connected():
            try:
                address = mail.account()[0]
            except mail.Trouble as trouble:
                address = str(trouble)
            page.group("Connected")
            page.row(address,"The sign-in is encrypted and only works on this Windows account",button("Disconnect",self.drop_mail))
            page.row("Check now","",button("Check my email",lambda:self.live.ask("Check my email")))
            page.row("Tell me about new emails","Says who wrote and the subject out loud, so others nearby can hear it",self.switch("Tell me about new emails",prefs.get("mailalerts"),lambda on:self.save("mailalerts",on)))
            return page
        page.group("Connect Gmail")
        page.row("1. Get an app password","Google shows 16 letters made just for Pilot. This needs 2-Step Verification on your Google account. Name it Pilot.",button("Open Google's page",lambda:os.startfile(mail.PASSWORDS),True))
        address, password, said = QLineEdit(placeholderText="you@gmail.com"), QLineEdit(placeholderText="16 letters"), hint("Don't use your normal Google password. You can delete the app password on the same page at any time.")
        address.setFixedWidth(230)
        password.setFixedWidth(230)
        password.setEchoMode(QLineEdit.Password)
        page.row("2. Your Gmail address","",address)
        def connect():
            who, secret = address.text(), password.text()
            password.clear()
            def job():
                answer = mail.connect(who,secret)
                if mail.connected():
                    self.changed.emit("Email")
                return answer
            self.work(said,job)
        password.returnPressed.connect(connect)
        page.row("3. The app password","",password,button("Connect",connect,True))
        page.card.addWidget(said)
        page.card.addSpacing(8)
        return page

    def drop_mail(self):
        if QMessageBox.question(self,"Pilot","Disconnect Gmail? Pilot forgets the sign-in. Your emails stay as they are.")==QMessageBox.Yes:
            mail.disconnect()
            self.rebuild(["Email"])

    def page_smart_home(self):
        page = Page("Smart home","Lamps, plugs, heating, blinds, locks and scenes by voice, through your own Home Assistant. Unlocking and opening doors always needs your yes.")
        if smarthome.connected():
            page.group("Connected")
            page.row("Home Assistant","The token is encrypted and only works on this Windows account",button("Disconnect",self.drop_home))
            page.row("What can I control?","",button("Tell me",lambda:self.live.ask("What devices do I have")))
            page.row("Try saying","Turn on the kitchen lights · Dim the bedroom light to 30 percent · Set the heating to 21 degrees · Which lights are on? · Turn on movie night scene")
            return page
        page.group("Connect Home Assistant")
        page.row("1. Home Assistant","A free program for a small computer or box at home that speaks to more than a thousand brands of devices. You need it running first.",button("Open its website",lambda:os.startfile("https://www.home-assistant.io/installation/")))
        address, token, said = QLineEdit(smarthome.ADDRESS), QLineEdit(placeholderText="Long-lived access token"), hint("Your lamps are controlled over your own network. Nothing goes through the internet.")
        address.setFixedWidth(260)
        token.setFixedWidth(260)
        token.setEchoMode(QLineEdit.Password)
        address.setAccessibleName("Home Assistant address")
        token.setAccessibleName("Access token")
        page.row("2. Its address","The one you see in the browser when you open it",address)
        def connect():
            where, secret = address.text(), token.text()
            token.clear()
            def job():
                answer = smarthome.connect(where,secret)
                if smarthome.connected():
                    self.changed.emit("Smart home")
                return answer
            self.work(said,job)
        token.returnPressed.connect(connect)
        page.row("3. An access token","In Home Assistant, click your name, then Security, then Create token. Name it Pilot and paste it here.",token,button("Connect",connect,True))
        page.card.addWidget(said)
        page.card.addSpacing(8)
        return page

    def drop_home(self):
        if QMessageBox.question(self,"Pilot","Disconnect Home Assistant? Pilot forgets the token. Your devices stay as they are.")==QMessageBox.Yes:
            smarthome.disconnect()
            self.rebuild(["Smart home"])

    def page_phone(self):
        page = Page("Phone","Say “call me” and Pilot rings your phone. You can then ask for anything you would ask here, and the answers come through the phone.")
        if not addons.installed("phone"):
            page.group("First, a small download")
            page.row("cloudflared","A free program by Cloudflare, 55 MB. It lets Twilio reach Pilot, only while a call is going on.",button("Add",lambda:self.add_on("phone")),button("I've added it",lambda:self.rebuild(["Phone"])))
        if phone.connected():
            page.group("Connected")
            page.row("Twilio","The sign-in, your number and the code are encrypted for this Windows account",button("Disconnect",self.drop_phone))
            page.row("Try it","Twilio charges for the call",button("Call me now",lambda:self.live.ask("Call me")))
            page.row("Try saying","Call me · Call me at 5 PM · In 20 minutes call me · Call me and tell me the weather. To end a call, say goodbye.")
        else:
            page.group("Connect Twilio")
            page.row("1. A Twilio account","Get a phone number there that can make calls. In its Voice settings, under Privacy and Security, turn on the AI features. A trial account may only call numbers you have verified there.",button("Open Twilio",lambda:os.startfile("https://console.twilio.com/")))
            said = hint("Pilot only ever calls the one number you enter here.")
            fields = {}
            for key, title, text, example, hidden in (("sid","2. Account SID","On the first page of Twilio's console","AC…",False),("token","3. Auth Token","Right below it. Treat it like a password.","Auth Token",True),
                                                      ("number","4. Your Twilio number","With a plus and the country code","+1 555 010 0000",False),("mine","5. Your own phone","The number Pilot should call","+44 7700 900000",False),
                                                      ("code","6. A code","4 to 8 digits. You type it on the phone before Pilot listens, so nobody else can use a call.","Code",True)):
                field = QLineEdit(placeholderText=example)
                field.setFixedWidth(260)
                field.setAccessibleName(title[3:])
                if hidden:
                    field.setEchoMode(QLineEdit.Password)
                fields[key] = field
                page.row(title,text,field)
            def connect():
                values = [fields[key].text() for key in ("sid","token","number","mine","code")]
                fields["token"].clear()
                fields["code"].clear()
                def job():
                    answer = phone.connect(*values)
                    if phone.connected():
                        self.changed.emit("Phone")
                    return answer
                self.work(said,job)
            page.row("","",button("Connect",connect,True))
            page.card.addWidget(said)
            page.card.addSpacing(8)
        page.group("Good to know")
        page.row("What it costs","Twilio charges your account. In the US this was 7 cents a minute for the conversation in December 2026, and the call itself may cost extra. A call ends after 15 minutes at most, and Pilot calls no more than 20 times a day.")
        page.row("Privacy","Unlike the rest of Pilot, a call goes over the internet. What you both say passes through Twilio and Cloudflare. Pilot still thinks on this computer, which has to be on and awake.")
        return page

    def drop_phone(self):
        if QMessageBox.question(self,"Pilot","Disconnect Twilio? Pilot forgets the token, your number and the code.")==QMessageBox.Yes:
            phone.disconnect()
            self.rebuild(["Phone"])

    def page_addons(self):
        page = Page("Add-ons","Bigger open-source projects that give Pilot more abilities. Each one is a separate download in its own folder, and everything they do stays on this computer.")
        says = {"web":"Go to wikipedia.org and find out how tall the Eiffel Tower is","reader":"Copy the text from this picture","camera":"What am I holding?","cosyvoice":"Use the Cosy voice"}
        for name, (what,size,project,license) in addons.ALL.items():
            if name not in says:
                continue  # It belongs to the Phone page.
            page.group(project)
            if addons.installed(name):
                page.row(what,f"Installed. Say: {says[name]}")
            else:
                page.row(what,f"Not installed, {size}. License: {license}",button("Add",lambda _=False,n=name:self.add_on(n)))
        page.group("Camera")
        page.row("Pilot may use the camera","One picture when you ask for it, looked at on this computer and forgotten right away",self.switch("Pilot may use the camera",prefs.get("camera"),lambda on:self.save("camera",on)))
        page.group("Always built in")
        page.row("Listening","Whisper and Silero VAD hear you, on this computer")
        page.row("Classic voices","Piper speaks with the quick classic voices, such as Amy and Ryan")
        return page

    def add_on(self, name):
        """The download runs in a window of its own, so that its progress can be seen."""
        import subprocess
        import sys
        from pathlib import Path
        subprocess.Popen(["cmd","/c",str(addons.APP/"Add-Features.cmd"),name],cwd=str(addons.APP),creationflags=subprocess.CREATE_NEW_CONSOLE,env={**os.environ,"PILOT_PYTHON":str(Path(sys.executable).with_name("python.exe"))})

    def page_pet(self):
        page = Page("Pet and games")
        page.group("Cat")
        page.row("Cat on the desktop","It strolls along the bottom of the screen, naps when you're away and hides during full-screen games and films",self.switch("Cat on the desktop",prefs.get("pet"),lambda on:self.save("pet",on)))
        name = QLineEdit(prefs.get("petname"))
        name.setMaxLength(20)
        name.setFixedWidth(190)
        def rename():
            wanted = " ".join(name.text().split())
            if prefs.valid("petname",wanted):
                self.save("petname",wanted)
            else:
                name.setText(prefs.get("petname"))
        name.editingFinished.connect(rename)
        page.row("Name","",name)
        page.row("Temper","",Combo([("Calm","calm"),("Playful","lively")],prefs.get("petlife"),lambda v:self.save("petlife",v)))
        page.row("Play","Stroke it with the mouse pointer, or drag it somewhere",*(button(t,lambda a=a:extras.do_pet(a)) for t,a in (("Feed","feed"),("Ball","ball"),("Chase","chase"))))
        page.group("Games")
        for title, text in (("Snake","Arrow keys. Eat the hearts."),("Star Catcher","The cat catches stars. Dodge the rocks."),("Pairs","Find the matching cards."),("Tic-tac-toe","You against Pilot."),("Chess","You against Pilot. It thinks a few moves ahead."),("Solitaire","The card game for one.")):
            page.row(title,text,button("Play",lambda t=title:self.robot.open_games(t)))
        page.row("Quiz","By voice. Also try “Guess the number” and “Rock paper scissors”.",button("Quiz me",lambda:self.live.ask("Quiz me")))
        return page

    def page_lists(self):
        page = Page("Lists, reminders and timers","Add more by voice, or type on the Talk page.")
        found = {}
        for i,name,item in extras.items():
            found.setdefault(name,[]).append((i,item))
        for name, entries in found.items():
            page.group(name.capitalize()+" list")
            for i,item in entries:
                page.row(item,"",button("Remove",lambda i=i:self.erase("lists","DELETE FROM lists WHERE id=?",i)))
        with closing(everyday.db()) as con:
            tasks = con.execute("SELECT id,title,due FROM tasks WHERE done=0 ORDER BY due IS NULL,due,id LIMIT 100").fetchall()
            timers = con.execute("SELECT id,kind,label,due,repeat FROM timers ORDER BY due LIMIT 100").fetchall()
        page.group("Tasks and reminders")
        for i,title,due in tasks:
            page.row(title,time.strftime("%A %d %B, %H:%M",time.localtime(due)) if due else "",button("Done",lambda i=i:self.erase("lists","UPDATE tasks SET done=1 WHERE id=?",i)))
        if not tasks:
            page.row("Nothing here","Try “Remind me at 5 PM to call Emma”")
        page.group("Timers, alarms, plans and repeating reminders")
        for i,kind,label,due,repeat in timers:
            title = everyday._name(kind,label)
            page.row(title[0].upper()+title[1:],(everyday._days(repeat).capitalize()+" " if repeat else "")+time.strftime("%H:%M" if repeat else "%A, %H:%M",time.localtime(due)),
                     button("Cancel",lambda i=i:self.erase("lists","DELETE FROM timers WHERE id=?",i)))
        if not timers:
            page.row("Nothing here","Try “Set a pasta timer for 9 minutes”")
        return page

    def page_tracker(self):
        from datetime import date
        import agenda
        import desk
        import handy
        import tidy
        import tracker
        page = Page("Water, habits, money and more","What Pilot keeps track of for you. It all stays on this computer.")
        page.group("Water")
        had, goal = tracker.water(), prefs.get("water")
        page.row("Today",f"{had:g} of {goal} glasses",button("One more",lambda:(tracker.do_water_add(1),self.rebuild(["Tracker"]))))
        page.row("Goal for a day","",Combo([(f"{n} glasses",n) for n in range(4,17)],goal,lambda n:(self.save("water",n),self.rebuild(["Tracker"]))))
        page.group("Calendar")
        coming = agenda.between(time.time()-3600,time.time()+86400*400)[:20]
        for i,title,start,whole in coming:
            day = date.fromtimestamp(start)
            page.row(title,f"{day:%A, %B} {day.day}"+("" if whole else time.strftime(", %H:%M",time.localtime(start))),button("Remove",lambda i=i:self.erase("tracker","DELETE FROM events WHERE id=?",i)))
        if not coming:
            page.row("Nothing here","Try “Add an event tomorrow at 3 called dentist”. Pilot tells you 15 minutes before.")
        page.group("Sleep, mood and weight")
        for name, said, example in (("Sleep",agenda.do_sleep_read(),"I slept 7 hours"),("Mood",agenda.do_mood_read(),"Log my mood as good"),("Weight",agenda.do_weight_read(),"I weigh 70 kilos")):
            page.row(name,f"Try “{example}”" if said.startswith("Nothing yet") else said)
        page.group("Habits")
        for name in tracker.habits():
            days = tracker.streak(name)
            page.row(name[0].upper()+name[1:],f"{days} day{'s' if days!=1 else ''} in a row",Week(tracker.week(name)),
                     button("Done today",lambda n=name:(tracker.do_habit_done(n),self.rebuild(["Tracker"]))),button("Remove",lambda n=name:(tracker.do_habit_drop(n),self.rebuild(["Tracker"]))))
        if not tracker.habits():
            page.row("Nothing here","Try “Track reading as a habit”")
        page.group("Time")
        page.row("Focus",handy.do_focused(7),button("Focus now",lambda:self.live.ask("Focus for 25 minutes")))
        if prefs.get("apptime"):
            for name, seconds in desk.used(1)[:6]:
                page.row(name,everyday.duration(max(60,round(seconds/60)*60))+" today")
            if not desk.used(1):
                page.row("Screen time","Nothing counted yet today.")
        else:
            page.row("Screen time","Off. You can turn it on under Privacy.",button("Privacy",lambda:self.open("Privacy")))
        page.group("Spending this month")
        spent = tracker.month()
        for i,day,amount,money,what in spent[:30]:
            page.row(f"{amount:,.2f}".removesuffix(".00")+(" "+money if money else "")+(" for "+what if what else ""),f"{date.fromisoformat(day):%A, %B} {int(day[-2:])}",button("Remove",lambda i=i:self.erase("tracker","UPDATE spent SET gone=1 WHERE id=?",i)))
        page.row(tracker.do_spent("this month") if spent else "Nothing here","" if spent else "Try “I spent 12 euros on lunch”")
        page.group("Birthdays")
        for name, when in tracker.coming():
            page.row(name[0].upper()+name[1:],when,button("Remove",lambda n=name:self.erase("tracker","DELETE FROM birthdays WHERE name=?",n)))
        if not tracker.coming():
            page.row("Nothing here","Try “Sarah's birthday is on March 3”. Pilot reminds you in the briefing.")
        page.group("Flashcards")
        for i,front,back in tracker.cards():
            page.row(front,back,button("Remove",lambda i=i:self.erase("tracker","DELETE FROM cards WHERE id=?",i)))
        if not tracker.cards():
            page.row("Nothing here","Try “Make a flashcard, capital of Peru, answer Lima”")
        page.group("Texts to paste")
        for name, text in tracker.snippets():
            page.row(name[0].upper()+name[1:],text[:80]+("…" if len(text)>80 else ""),button("Remove",lambda n=name:self.erase("tracker","DELETE FROM snippets WHERE name=?",n)))
        if not tracker.snippets():
            page.row("Nothing here","Copy a text, then say “Save my clipboard as address”")
        page.group("Saved links")
        for name, address in agenda.links():
            page.row(name,address[:80],button("Open",lambda n=name:agenda.do_link_open(n)),button("Remove",lambda n=name:self.erase("tracker","DELETE FROM links WHERE name=?",n)))
        if not agenda.links():
            page.row("Nothing here","Copy an address, then say “Save this link as recipes”")
        page.group("Window layouts")
        for name in tidy.layouts():
            page.row(name[0].upper()+name[1:],"",button("Use",lambda n=name:self.live.ask(f"Use my {n} layout")),button("Remove",lambda n=name:(tidy.do_layout_drop(n),self.rebuild(["Tracker"]))))
        if not tidy.layouts():
            page.row("Nothing here","Arrange your windows, then say “Save this layout as work”")
        page.group("Your own copy")
        kept = hint("Everything on this page as a text file in your Documents folder.")
        page.row("Save a copy","",button("Save",lambda:self.work(kept,tracker.backup)))
        page.card.addWidget(kept)
        page.card.addSpacing(8)
        return page

    def erase(self, page, query, i):
        with closing(everyday.db()) as con:
            con.execute(query,(i,))
        self.rebuild([page.title()])

    def page_memory(self):
        page = Page("Memory","What Pilot learned from you. It is kept only on this computer.")
        data = learning.load()
        page.group("About you")
        for fact in data["facts"]:
            page.row(fact[0].upper()+fact[1:],"",button("Forget",lambda f=fact:self.forget("facts",f)))
        if not data["facts"]:
            page.row("Nothing yet","Try “Remember that my dog is called Rex”")
        page.group("Commands you taught")
        for phrase, steps in data["commands"].items():
            page.row(f"“{phrase}”",", then ".join(map(str,steps)),button("Forget",lambda p=phrase:self.forget("commands",p)))
        if not data["commands"]:
            page.row("Nothing yet","Try “When I say movie time, open Netflix”")
        page.group("What I misheard")
        for heard, meant in reversed(fixes.known()):
            page.row(meant,f"I heard “{heard}”",button("Forget",lambda h=heard:(fixes.forget(h),self.rebuild(["Memory"]))))
        if not fixes.known():
            page.row("Nothing yet","When I get something wrong, say “That's not what I said”, and then say it again.")
        page.group("What we talked about")
        import recall
        for number, day, summary in recall.talks()[:12]:
            page.row(summary,day,button("Forget",lambda n=number:(recall.forget(n),self.rebuild(["Memory"]))))
        if not recall.talks():
            page.row("Nothing yet","After a longer conversation, Pilot notes what it was about. Turn this off under Privacy, “Learn about me from chats”.")
        page.group("How you say things")
        yours = len(data["heard"])
        page.row(f"{yours} of your own sentences" if yours else "None of your own sentences yet",f"Pilot's small language model was trained on {len(reflex.bank()):,} example sentences, and trains further on yours here on this computer. "
                 f"Since Pilot was started it understood {sum(reflex.COUNTS.values())} sentences by itself, without waiting for the large model.")
        self.copy_rows(page)
        page.group("Everything")
        page.row("Forget everything Pilot learned","This can't be undone. Lists and reminders stay.",button("Forget everything",self.forget_all))
        return page

    def forget(self, kind, entry):
        learning.change(lambda d:d[kind].remove(entry) if kind=="facts" and entry in d[kind] else d[kind].pop(entry,None) if kind=="commands" else None)
        self.rebuild(["Memory"])

    def forget_all(self):
        if QMessageBox.question(self,"Pilot","Erase everything Pilot learned from you, for good?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
            import recall
            learning.forget_everything()
            mind.forget()
            recall.forget()
            fixes.forget()
            self.rebuild(["Memory","General"])

    def page_speed(self):
        page = Page("Speed and games")
        page.group("Graphics memory")
        page.row("Keep the language model ready","Longer means faster answers, shorter leaves more memory for games",
                 Combo([("5 minutes",5),("30 minutes",30),("2 hours",120),("All day",1440)],min((5,30,120,1440),key=lambda n:abs(n-prefs.get("keep"))),lambda v:self.save("keep",v)))
        freed = hint("Quick commands keep working. The next question loads it again.")
        page.row("Gaming mode","",button("Free memory now",lambda:self.work(freed,lambda:pc.run("free memory"))))
        page.card.addWidget(freed)
        page.card.addSpacing(8)
        import commands
        def think(which):
            old = commands._model
            self.save("brain",which)
            commands._model = None
            def change():
                if commands.model()!=old:
                    pc.run("free memory")  # Two models at once wouldn't fit.
            threading.Thread(target=change,daemon=True).start()
        page.row("Language model","Gemma knows more and answers faster, but fills most of a 12 GB card. Qwen leaves about 2 GB more free.",Combo([("Automatic","auto"),("Gemma 4 12B","gemma"),("Qwen 3.5 9B","qwen")],prefs.get("brain"),think))
        page.group("In use")
        whisper = getattr(self.live,"whisper",None)
        page.row("Listening","Still loading" if whisper is None else ("Large model with extra practice, on the graphics card" if getattr(whisper,"doubt",-.4)<-.4 else "Large model on the graphics card") if getattr(getattr(whisper,"model",None),"device","")=="cuda" else "Small model on the processor")
        page.row("Thinking",commands._model or "Not loaded yet")
        return page

    def page_help(self):
        page = Page("What you can say","A few examples. Say them in your own words.")
        search = QLineEdit(placeholderText="Search, for example timer or photo")
        search.setAccessibleName("Search the examples")
        page.box.addWidget(search)
        none = hint("Nothing here has those words. Try asking Pilot anyway.")
        none.hide()
        page.box.addWidget(none)
        groups = []
        for name, phrases in EXAMPLES:
            card = page.group(name)
            label, frame = page.box.itemAt(page.box.count()-2).widget(), card.parentWidget()
            page.box.takeAt(page.box.count()-3)  # The gap above the name would stay when the group is hidden.
            label.setContentsMargins(0,12,0,0)
            rows = []
            for phrase in phrases.split(" · "):
                holder = page.row(phrase,"")
                line = card.itemAt(card.count()-2).widget() if card.count()>1 else None
                rows.append((f"{name} {phrase}".lower(),holder,line))
            groups.append((label,frame,rows))

        def show(text):
            words = text.lower().split()
            anything = False
            for label, frame, rows in groups:
                first = True
                for phrase, holder, line in rows:
                    fits = all(w in phrase for w in words)
                    holder.setVisible(fits)
                    if line:
                        line.setVisible(fits and not first)
                    first = first and not fits
                label.setVisible(not first)
                frame.setVisible(not first)
                anything = anything or not first
            none.setVisible(not anything)

        search.textChanged.connect(show)
        return page
