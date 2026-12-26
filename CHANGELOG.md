# Changelog

## Coming next

- **Pilot can call your phone** through your own Twilio account: "call me", "call me at 5 PM", "call me and tell me the weather". You type a code first, then ask for anything as usual. Tried with a stand-in for Twilio through a real tunnel, not yet with a real call
- With only one language model installed, Pilot uses that one, whatever the setting says

## 1.3.0 (26 December 2026)

Four bigger open-source projects as add-ons, each in its own folder and its own process, and a smart home connection.

- **Websites** with Playwright MCP: "go to wikipedia.org and find out how tall the Eiffel Tower is". It works in a browser window of its own, stops before buying, sending or agreeing to anything, and never types passwords
- **Exact text from pictures** with PaddleOCR: "copy the text from this window", "read the text in my last screenshot"
- **The camera** with Ultralytics YOLO: "what am I holding?", "is anyone behind me?". One picture when asked, after you allowed it, forgotten right away
- **More expressive voices** with CosyVoice 3: "use the Cosy voice". They learned their sound from Pilot's own computer voices. They sound livelier but start two to four seconds later
- **Lamps, plugs, heating, locks and scenes** through your own Home Assistant. Unlocking and opening doors needs a yes
- Two new settings pages, Smart home and Add-ons, and `Add-Features.cmd` to install the add-ons
- "Unlock the front door" no longer trips Pilot up
- A half-finished "search for" no longer searches YouTube for the word "for"

- "Add call the plumber to my to do list" makes a task, not a new list called "do"

## 1.2.1 (26 December 2026)

- "Stop the music" only ever stops. Before, it could start a paused song
- Honest, instant answers about itself: its name, who made it, and that it can't make phone calls or draw
- "Put Chrome on the left and Word on the right" moves both windows
- About 55 everyday wordings get a direct answer instead of waiting for the language model, such as "it's too loud", "my laptop is slow", "skip this one", "tell me my day" and "add eggs to the list"

## 1.2.0 (26 December 2026)

- A Today page: calendar, to-do list, reminders, water and habits at a glance
- A Routines page: make, change, run and schedule your own, or start from six ready ones
- Sticky notes on the desktop, made by voice
- One file with everything Pilot knows, for a backup or a new computer
- A short welcome at the first start
- A calendar on your own computer, with a spoken note 15 minutes before each event
- A log of sleep, mood and weight
- The volume of a single app, such as "mute Chrome"
- Directions, places nearby, coin prices and news about a topic
- Saved links, new Office documents, keys pressed several times
- A log of your time, and "How was my week?"
- Searching Wikipedia, Amazon, Reddit and other sites directly
- Fun facts, truth or dare, and questions for your diary
- A command said twice, such as "zoom in twice", and more words for tabs, full screen and browsing data
- Wind, UV and weather for the weekend or the whole week
- "Close everything except Chrome", always after a question
- Requests in many more words: when a sentence isn't understood, Pilot tries it again in plainer words before it asks the language model. On 1,900 real spoken requests, twice as many now get a direct answer
- Your words appear next to the robot while you're still talking (Settings, Listening; needs a graphics card)
- The small language model learned 17 new kinds of requests from 470 more sentences
- Chess against Pilot and Solitaire in the games window; twenty questions by voice, where Pilot finds the animal you think of
- Say your chess moves (“knight to f3”), and Pilot says its own; ask for a hint or take a move back
- Places nearby, trains, flights, taxis, food, films, events and shares open on the right page; booking stays with you
- Internet radio without another app: “Play jazz radio”, “Play BBC Radio 4”, “Next station”
- A Media page for radio, podcasts and books, and a sleep timer
- Podcasts and free audiobooks that remember your place: “Play the podcast Science Friday”, “Continue my book”
- The small request model knows 131 kinds of request, and news, traffic and events can be asked for in many more ways
- Ask about a list: “Is milk on my shopping list?”, “How many things are on it?”; more ways to ask about your schedule and what to wear
- Favorite songs: “I love this song”, then “Play my favorite songs”
- An honest answer when asked to switch lamps or machines it isn't connected to
- Shuffle, repeat, start over, jump forward or back, and how much of a song is left
- Weather for the week or weekend in any city, and live traffic on a map
- Names of other assistants before a request are ignored
- Reminders in any order: "remind me on Friday at 3 PM to call Emma", "remind me tomorrow evening to water the plants"
- Alarms on a weekday, and cancelling one by its time
- Calendar: "am I busy on Friday", "next week", "this month", "cancel my meeting tomorrow", "clear my calendar" (asks first)
- Lists: "what lists do I have", "start a packing list", "remove the last item"
- Time: the difference between two places, "when it's 10 PM here, what time is it in Tokyo", "how long until 8 PM", days left in the year
- "Mute for ten minutes", jokes and little songs
- Faster: understanding a sentence no longer rebuilds its patterns each time
- About 80 kinds of sentences that did the wrong thing now do the right one, found by sending all 8,800 training sentences through Pilot. Examples: "open the downloads folder", "check the weather for me", "kill the timer", "cancel the 7 am alarm"

## 1.1.0 (26 December 2026)

New:

- Meeting notes with a summary and tasks, written-out recordings, and subtitles for videos
- A tracker for water, habits, spending, birthdays, flashcards, focus and screen time
- Recipes read out step by step, workouts, stretching breaks and a breathing exercise
- Rain, waves and other calm sounds, and a metronome, all made on the computer
- Five more games in the window and seven by voice
- QR codes, distances, loans, Morse code, word meanings, rhymes, quotes and a word of the day
- Clipboard history and screen time, both off until you turn them on
- Changing selected text: capital letters, sorting, numbering, bullet points
- Window layouts, keeping a window on top, tidying Downloads and finding duplicate files
- Equations, averages, random teams, times in other cities and packing lists
- "Good night" and "How was my week?"
- Running timers count down beside the robot
- A warning when the charger is too weak for the laptop
- "Where are my keys?", tips and bills, number systems, shapes, folder sizes, new folders, dark mode, a speed test and pictures
- The weather, or almost anything else, every day at a set time
- Pressing buttons, links and boxes in any window by their name
- Pausing, extending and shortening timers, moving reminders, ticking off tasks by name
- Reminders that wait until you open an app, and quiet time for as long as you say
- Deleting a file into the recycle bin, always after a question
- A search box on the Help page
- Renaming and copying files, printing, private windows, screen recording, and more websites
- Switches for eye breaks, stretching and water reminders

Better:

- An installed app opens before its website
- The small language model knows 81 kinds of request (it was 32)

## 1.0.0 (25 December 2026)

First public release.

- Voice control of apps, windows, sound, files and media
- Conversation with a local language model, with several voices and expressive speech
- Lists, reminders, timers, alarms, briefings, dictation and documents
- Gmail, weather, news, research in the background and questions about the screen
- Learning from corrections, and a voice practice page
- Accessibility settings, subtitles, a desktop cat and small games
