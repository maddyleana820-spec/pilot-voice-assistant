# Pilot user guide

For Windows 10 and 11 x64. For a short introduction see the [project page](../README.md). All .cmd files are in the **app** folder.

Pilot speaks English with Luna, a soft local Kokoro voice. Six soft voices, five Supertonic voices and all 12 earlier Piper voices are included in setup. Start.cmd opens a floating animated desktop robot with no chat transcript. A second copy will not start while one is running. Classic.cmd opens the original push-to-talk controls. Run one at a time.

## Settings

Right-click the robot and choose **Settings…**, or say “Open your settings”. Every change applies and saves at once, in settings.json and the small files next to it. “Open Windows settings” opens the Windows ones.

- **Talk.** Type to Pilot instead of speaking, even while the microphone is muted. The robot's menu also has **Type to Pilot…**.
- **General.** Your name, city and temperature unit, whether “Pilot” must be said first, how long it keeps listening, start with Windows, and reset.
- **Accessibility.** Text size, high contrast, less movement, simple words, a longer pause while you think, and how to use Pilot without a voice or a mouse.
- **Voice.** Which voice, tone, speaking speed, volume and quiet at night.
- **Listening.** Which microphone and speakers, a live level bar, how easily you can interrupt, how long a pause ends your sentence, noise removal and **Only listen to me**. If a chosen device is unplugged, Pilot uses the Windows default.
- **Robot.** Design, size, position, click through, subtitles and their text size.
- **Media.** Radio, podcasts, audiobooks, calm sounds and the songs you love, without speaking.
- **Privacy.** Internet, the websites Pilot contacted today, screen questions and learning about you.
- **Alerts.** A spoken briefing at a time you choose, and a warning when the battery reaches 15 percent.
- **Lists** and **Memory.** Everything on your lists, reminders, timers, facts and taught commands, each with a button to remove it.
- **Speed.** How long the language model stays in graphics memory, and which models are in use.

## Easier to see, hear and use

- **By voice.** “Make your text bigger”, “Turn on high contrast”, “Keep still”, “Use simple words”. Each can be undone the same way, for example “High contrast off” or “You can move again”.
- **Without a voice.** Ctrl+Alt+T in any app opens the page where you can type. Ctrl+Alt+Space makes Pilot stop and listen.
- **Without a mouse.** In the settings, Tab moves, Space changes, Ctrl+Page Down and Ctrl+Page Up turn pages and Escape closes. Buttons and choices have names for screen readers.
- **Without hearing.** Subtitles show what Pilot says. A ringing alarm or timer also appears on the screen, even when captions are off.

## What goes online

Ask “What did you send online?”, or open the privacy settings. Pilot counts every website it contacts itself, with the reason and the time, for a week. The question you asked is not saved there. Pages it opens in your browser and tools you connected yourself are not counted. The list is in online.json.

## Pilot's own small model

Before the large language model is asked, a small one looks at the sentence. When it is sure, common requests start at once and plain conversation is answered about a third of a second sooner. Anything with numbers, names, several requests or doubt still goes to the large model, which also gets the three most similar example sentences.

The small model was trained on about 6,800 example sentences, most of them written by Gemma. It trains further on your own wording, on this computer, and “That's wrong” takes the last one back. The large models are not retrained. To add your own examples, put lines in training.txt and run .venv\Scripts\python.exe train.py.

## Talking in your own words

You don't need exact commands. “It's way too loud”, “We're out of milk”, “Nudge me in an hour to stretch my legs” or “Get rid of Chrome and put on some Queen” are turned into requests by the language model on this computer. Nothing extra goes online. Every suggestion is checked against what you actually said, so a name, song or list item you never mentioned is refused, and anything that could lose work still asks first.

- **Corrections.** After “Set a timer for 10 minutes”, say “Make it 15” and the old timer is replaced. “And in Rome?”, “eggs too”, “cancel that” and “do that again” also work for about three minutes.
- **Missing details.** “Remind me about the dentist” makes Pilot ask when. Just answer “Tomorrow at nine”.
- **Later.** “In 30 minutes pause the music”, “At 11 PM turn off the screen” or “Every weekday at 8 brief me”. Ask “What's planned?” or say “Cancel all my plans”. Pilot must be open. A plan missed by more than five minutes is only mentioned, never run late.
- **Songs and videos.** “Play Believer by Imagine Dragons” starts the best match on YouTube straight away. “Search YouTube for pasta recipes”, then “Play the second one”. “Next video”, “Wrong one”, “Pause”, “Skip ahead 30 seconds”, “Rewind a minute” and “Full screen” work too. The new video replaces the one Pilot opened before. Add “on Spotify” to search there; then you pick the song.
- **While something plays**, say “Pilot” first, so that a video can't give commands. “Stop”, “Pause”, “Next” and the volume work without it. You can turn this off under Listening.
- **Notes.** “Read my notes”, “Read my notes about the car” and “Delete my last note”. A deleted note stays in the Library folder with “.deleted” after its name.
- **Pilot itself.** “Speak slower”, “Talk louder”, “Turn off subtitles”, “Only respond to your name”, “Be quiet”.

## Gmail

Open Settings, **Email**, and follow the three steps. Pilot uses an app password: 16 letters that Google makes just for Pilot. You need 2-Step Verification on your Google account. Never enter your normal password. The sign-in is encrypted for your Windows account, and you can delete the app password on Google's page at any time.

- “Check my email”, “Anything important in my inbox?”, “Read the email from Sarah”, “Find emails about the invoice”
- “Email Tom saying I'll be late”, “Reply saying thanks”, “Make it shorter”
- “Archive it”, “Star it”, “Mark it as read”, “Delete the email from Tom”. Deleted emails stay in Gmail's trash for 30 days.

Every email is read to you with its address before it goes out, and only a clear yes sends it. Pilot finds addresses in your earlier emails. You can also type one on the Talk page. The text is written and summarized on this PC. What an email says is never treated as a command. New emails are announced with the sender and subject, which others nearby can hear. Turn that off on the Email page.

## Ideas of its own

Pilot speaks up when it has a suggestion: a break after a long stretch, an umbrella, an app you usually open around this time, a task you still have, or news about something you said you like. Yes does it, no keeps that idea away for two weeks. It stays quiet while you talk, when muted, when you're away and during full-screen games and films. Choose Off, Now and then or Often in Settings, **Alerts**, or say “Stop suggesting things”. Ask “Any ideas?” whenever you like.

To notice habits it keeps the apps you open by voice and the time, for three weeks, on this PC. “Forget everything” erases that too. News about things you like sends that topic to Google News.

You can also name a goal, such as “Get me ready to study”, “It's movie time” or “Help me wind down”. Pilot plans up to five steps and does them. It only picks harmless ones: opening apps, music, volume, brightness, timers, reminders and research. It never closes, deletes, sends or shuts down anything by itself.

## The cat and games

A cat called Pixel lives at the bottom of your screen. It strolls, naps when you're away and hides during full-screen games. Stroke it with the pointer, drag it, or right-click it. Say “Feed the cat”, “Throw the ball for the cat”, “Pixel, come here”, “Call the cat Milo” or “Hide the cat”.

Say “Play Snake”, “Play Star Catcher”, “Play Pairs”, “Play chess”, “Play solitaire” or “Play tic-tac-toe”, or play by voice with “Twenty questions” (think of an animal, and Pilot finds out which), “Quiz me”, “Guess the number” and “Rock paper scissors”.

## Feelings

Pilot's voice and face follow what is being said. Good news sounds brighter and quicker, with happy eyes and raised arms. Sad news sounds lower, softer and slower, with drooping eyes. Questions tilt the head. For happy, sad and surprising sentences Pilot uses an expressive voice that can really laugh, chuckle, sigh and gasp. It runs on the processor, sounds like the voice you chose, and starts about a second later than the quick voice used for everything else. It works with Luna, Hazel, Ivy, Emma, Leo and George, and only while the speaking speed is between 90 and 110. Switch it off with **Real laughs and sighs**. Under **Settings, Voice**, **Expression** makes this subtle, natural or strong, and **Character** changes how it talks with you: friendly, playful, sarcastic, coach, calm or pirate. You can also say “Be more playful”, “Talk like a pirate” or “Be yourself”.

Pilot can get angry too. Insult it and it answers back, with orange-red lights, a frown and an angry voice. It stays grumpy for a few minutes, still does what you ask, and forgives you when you say sorry. If someone treated you badly, it is angry on your side. Say “Get angry” to hear it. **Temper** under **Settings, Voice** can be Never angry, Normal or Short-tempered.

## Background noise and your voice

Pilot removes noise from the microphone before it decides whether someone is speaking, and reads unclear sentences twice, keeping the more certain version. Loud voices close to you remain hard.

She works out your words during the short pause at the end, while still listening. A finished command such as “Close Spotify” is carried out sooner. If you stop in the middle, as in “Remind me to…”, she waits longer.

**Extra practice.** If the folder voices\hearing\listening exists, Pilot uses the listening model in it. It is Whisper large-v3-turbo, trained further on about 15,000 recordings of people talking to an assistant ([SLURP](https://github.com/pswietojanski/slurp)) and about 950 made-up commands. On 288 recordings of sentences it never practised, it got 74% completely right instead of 61.5%, and with added noise 51% instead of 32%. Those recordings may include voices it practised with, so expect a smaller gain for yours. Ordinary conversation stayed about the same. The recordings are licensed for non-commercial use (CC BY-NC 4.0), so this model is only on the PC where it was made and not in the download package. Delete the folder to go back to the standard model.

**Only listen to me** ignores other people. Say “Learn my voice” in a quiet room and talk for about ten seconds, or use **Settings, Listening**. Say “Listen to everyone” to turn it off and “Forget my voice” to delete the sample. The sample is stored in voices\hearing\my-voice.wav on this PC and is never sent anywhere. This is for convenience, not a lock: a similar voice can get through, and in loud noise Pilot may miss you.

Noise removal is [DPDFNet](https://github.com/ceva-ip/DPDFNet), the single-voice filter is [VoxLock](https://huggingface.co/arbazsiddiqui/voxlock) and the voice check is CAM++ from [3D-Speaker](https://github.com/modelscope/3D-Speaker). All three are Apache 2.0 and run with [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), Apache 2.0.

## When Pilot hears you wrong

Say **“That's not what I said”**, then say it again. Or say it in one go: “No, I said open Discord”. If Pilot hears it wrong a second time, type it under **Settings, Talk**, where your last spoken request is waiting to be corrected. Pilot remembers the right words and uses them the next time it hears the same thing. This helps most with names, songs and apps.

Some mistakes are never turned into a rule, because the rule could do harm: numbers, opposites such as “on” and “off”, a yes or no, anything about passwords, and words that are a real command or app of their own. Everything that was learned is under **Settings, Memory, What I misheard**, where you can remove it. It is kept in `fixes.json` on this PC.

**Voice practice.** Open **Settings, Practice** and read the 50 short sentences aloud. That takes about five minutes, and you can stop and go on later. Nothing you read is carried out. You see how many sentences Pilot heard right, and it learns from small mistakes straight away. The recordings stay in `voices\practice` on this PC until you press Delete. They can also be used to train the listening model on your voice. That is a separate step and does not happen by itself.

## Conversations and documents

- **What you talked about.** After a longer conversation Pilot notes one sentence about it, and lasting facts you mentioned. Ask “What did we talk about yesterday?”. See or delete the notes under **Settings, Memory**, say “Forget what we talked about”, or switch this off with **Learn about me from chats**.
- **Write a document.** “Write a letter to my landlord about the broken heating” or “Write a report about volcanoes” makes a Word file in Documents, Pilot, and opens it. Check facts before you use it.
- **Ask about a file.** “Summarize the file called budget”, “What does the file lease say about pets?”, “Summarize my latest download”. Works with text, Word and PDF files, not scans, and with roughly the first ten pages.

The conversation notes and documents were inspired by [LobsterAI](https://github.com/netease-youdao/LobsterAI) (MIT). No code was copied from it.

## Writing, stories, languages and your diary

- **Selected text.** Mark text in any app, then say “Fix the grammar of this”, “Make this more polite”, “Make this shorter”, “Translate this to Spanish”, “Summarize this” or “Read this to me”. Pilot replaces the marked text; Ctrl+Z brings the old text back. It copies the text for a moment and then restores what was on your clipboard if that was text; a copied picture or file is not restored. After a change, the new text stays on the clipboard. It doesn't work in command windows, and takes about two pages at most. Read important text again before you send it.
- **Stories.** “Tell me a story about a brave robot”, “Tell me a scary story”, “Tell me another story”.
- **Translation.** “How do you say thank you in French?” Spanish, French, Italian, Portuguese and Hindi are spoken with a native voice. Other languages are shown beside the robot and read the way they roughly sound. Translations come from the local model and can be wrong, especially in less common languages.
- **Diary.** “Dear diary, today I went swimming”, “Read my diary from yesterday”, “Delete my last diary entry”. It is stored unencrypted in tasks.sqlite3 on this PC.
- **Dates.** “How many days until Christmas?”, “How long until March 3rd?”, “How many days until my birthday?”
- **Again and again.** “Remind me every hour to drink water”, “Remind me every 45 minutes to stretch”, “Cancel the reminder to drink water”.

## Everyday helpers

- **Briefing.** “Brief me” reads the weather, today's plans, open tasks and three headlines.
- **Dictation.** Say “Start dictation”, click where the text should go and talk. “New line”, “New paragraph” and “Scratch that” work. “Stop dictation” ends it, and so do two quiet minutes. Everything heard is typed, also other voices nearby.
- **Lists.** “Add milk and eggs to my shopping list”, “What's on my shopping list?”, “Remove milk from my shopping list” or “Clear my packing list”.
- **Sums and units.** “What's 15 percent of 80?”, “20 percent off 50” or “Convert 5 miles to kilometers” are calculated, not guessed.
- **Money and time zones.** “50 dollars in euros” uses European Central Bank rates from [Frankfurter](https://frankfurter.dev/) and sends only the two currencies. “What time is it in Tokyo?” sends the city name to Open-Meteo.
- **Focus and stopwatch.** “Focus for 25 minutes” tells you when to take a break. “Start a stopwatch”, “Check the stopwatch” and “Stop the stopwatch”.
- **Small things.** “Say that again”, “Flip a coin”, “Roll two dice”, “Choose between pizza and pasta”.

## Track, cook, move and play

- **Water, habits, money, birthdays, flashcards.** "I drank a glass of water", "Track reading as a habit", "I spent 12 euros on lunch", "Emma's birthday is on March 3", "Make a flashcard, capital of Peru, answer Lima". Settings has a **Tracker** page with all of it, and a button that saves a copy.
- **Cooking.** "Give me a recipe for pancakes", then "Next step", "Repeat that step", "What are the ingredients?" and "Put the ingredients on my shopping list". Recipes come from TheMealDB. Only the name of the dish is sent.
- **Moving.** "Start a 10 minute workout", "Let's do a stretching break". The **Alerts** page has switches for eye breaks, stretching and water. Stop if anything hurts; this is not medical advice.
- **Calm.** "Play rain sounds for 30 minutes", "Start a breathing exercise". The sounds are made on your computer.
- **Meeting notes.** "Take meeting notes", "Mark that as important", "Pilot, stop the notes", "Summarize my last meeting". Only the text is kept, in Documents. Tell the others first; in many places you need their permission.
- **Recordings.** "Transcribe the recording interview", "Make subtitles for the video holiday".
- **At your desk.** "What color is under my mouse?", "Keep this window on top", "Save this layout as work", "Make a QR code for what I copied", "Tidy up my downloads", "Find duplicate files".
- **Clipboard history and screen time** are off until you turn them on under **Privacy**. The history is only in memory and skips password managers. Screen time notes which app was in front and for how long, never what you did there.
- **Texts and words.** Select text and say "Make this uppercase", "Sort these lines" or "Turn this into bullet points". Ask for spellings, meanings, rhymes, or the word of the day.
- **Out and about.** “Find a restaurant near me”, “When is the next train to Berlin?”, “Get me a taxi”, “Flights to Rome”, “What movies are playing?”, “Events near me”, “Apple stock price” or “How's the traffic?” Pilot opens the right page, which sends your words to that site. Booking, ordering and posting are always up to you.
- **Radio.** “Play the radio”, “Play jazz radio”, “Play BBC Radio 4”, then “Next station”, “What station is this?” or “Stop”. “Play jazz radio for 20 minutes” or “Set a sleep timer for 30 minutes” stops it by itself. The list of stations comes from radio-browser.info, a free directory. The station you play sees your internet address, as any website does.
- **Podcasts and audiobooks.** “Play the podcast Science Friday” or “Play the audiobook Treasure Island”. “Skip ahead 2 minutes”, “Previous episode”, “Next chapter”, “Stop”, and later “Continue my book” from the same place. Podcasts are found with Apple's public podcast list. Books are LibriVox recordings from the Internet Archive, so only older ones that are free for everyone.
- **Your songs.** Say “I love this song” while it plays, then “Play my favorite songs” any time. They are kept as a list on this computer.
- **Chess by voice.** While the chess board is open, say “knight to f3”, “e2 to e4” or “castle”. Pilot tells you its answer. Also “Give me a hint” and “Take that move back”.
- **Games.** Snake, Star Catcher, Pairs, Tic-tac-toe, 2048, Bricks, Four in a Row, Mines, Echo, Chess and Solitaire in a window. Twenty questions, capitals, sums, true or false, riddles, spelling bee, hangman, word chain and a quiz by voice.

- **Sums and planning.** "Solve 2x plus 5 equals 15", "What's the average of 4, 8 and 15?", "Split Anna, Ben, Cara and Dan into two teams", "When it's 5 PM in London, what time is it here?" and "Make a packing list for a beach trip". The time in another city needs the internet.
- **Looking back.** "Good night" tells you when your alarm rings and what's planned for the morning. "How was my week?" sums up water, habits, focus time, spending and screen time.
- **Around the house.** "I put my keys in the drawer", later "Where are my keys?" Also "I parked on level 3". This stays on your computer.
- **Quick answers.** "What's the tip on 48 dollars?", "Split 90 euros between 4 people with 10 percent tip", "What's 255 in binary?", "What's the volume of a box 2 by 3 by 4?"
- **Folders and Windows.** "How big is my downloads folder?", "Create a folder called holiday", "Make a text file called ideas", "Switch to dark mode", "Show me pictures of a red panda" and "Run a speed test". The test downloads a few megabytes from Cloudflare.
- **Pressing things by name.** "Click on sign in", "Press the save button", "What can I click?" in the window in front. Anything that pays, sends, deletes or agrees asks first.
- **A calendar of your own.** "Add an event tomorrow at 3 called dentist", "What's on my calendar this week?", "How many days until my exam?" Pilot speaks up 15 minutes before, and the briefing and "Good night" mention what's on.
- **Sleep, mood and weight.** "I slept 7 hours", "Log my mood as good", "How was my mood this week?" It all stays on your computer.
- **One app's sound.** "Mute Chrome", "Turn down Spotify", "Set Chrome volume to 50".
- **Out and about.** "Directions to the airport", "Find a pharmacy nearby", "What's the bitcoin price?", "Tech news".
- **Saved links.** Copy an address and say "Save this link as recipes", later "Open my recipes link".
- **A Today page.** Calendar, things to do, reminders, water and habits at a glance, with buttons to tick them off. Right-click the robot and choose Today, or say "Open the today page".
- **Routines.** Several things with one sentence, such as "movie time". Make your own on the Routines page, start from six ready ones, or let one run every day at the same time.
- **Sticky notes.** "Make a sticky note, buy milk", "Hide my sticky notes", "Remove the milk sticky note". Drag them where you like.
- **Backup.** "Back up everything you know" saves one file in Documents. Bring it back on the Memory page, also on another computer. Passwords are never in it.
- **Your time.** "I read for 30 minutes", "How much did I read this week?", "How was my week?"
- **Searching a site.** "Search Wikipedia for black holes", "Look for headphones on Amazon", "Show me pictures of Iceland".
- **Just for fun.** Fun facts, truth or dare, and a question for your diary.
- **Changing plans.** "Add 5 minutes to the timer", "Pause the timer", "Move my dentist reminder to 5 PM", "What's on my to do list?" and "Mark buy milk as done".
- **Reminders that wait for an app.** "When I open Chrome, remind me to check my mail."
- **Quiet time.** "Be quiet for an hour" stops ideas, news and mail. Timers, alarms, reminders and battery warnings still come through.
- **Files and pages.** "Delete the file ideas" asks first and uses the recycle bin. "Rename the file ideas to plans", "Copy the file ideas to documents", "Open a new tab", "Scroll to the top", "Print this page", "Record my screen". For Bluetooth, Wi-Fi and airplane mode Pilot opens the right Windows switch.
- **Installed apps first.** "Open Netflix" starts the app if you have it, otherwise the website.
- **Every day.** "Every day at 7 am tell me the weather" now works too, and "Start my morning routine" reads your briefing.
- **Timers on the screen.** A running timer counts down beside the robot. Turn it off in Settings, Robot.
- **Weak charger.** Pilot tells you once when the battery goes down although the laptop is plugged in.

## Control your computer

- **Apps and windows.** “Minimize Discord”, “Switch to Chrome”, “Put Spotify on the left”, “Is Word open?”, “What apps are open?” or “Close Discord”.
- **Games.** “What games do I have?” lists installed Steam games and “Play” with a name starts one. Before playing, say “Gaming mode” and Pilot takes its language model out of graphics memory. Quick commands keep working. The next question loads it again. It also unloads after 30 quiet minutes.
- **Files.** “Open the latest download”, “Open the file called budget”, “What's in my downloads?” or “Move the file taxes to documents”. Programs and scripts are never opened from a folder, and moving never overwrites a file.
- **The computer.** “How much battery is left?”, “How much storage is left?”, “Why is my laptop so slow?”, “What are my PC specs?”, “Set brightness to 60”, “Turn off the screen”, “Put the laptop to sleep”, “Read my clipboard” or “Copy that answer”.
- **These ask first,** because unsaved work or files could be lost: shutting down, restarting and emptying the recycle bin. “Cancel shutdown” works for 20 seconds.
- **Start with Windows.** Say “Start with Windows”, or “Don't start with Windows” to undo it.
- **Fun.** “Dance”, “Jump”, “Do a spin”, “Wave”, “Come here”, “Take a walk” or “Go home”.

## Work in the background

Say “Look into electric cars”, “Research the history of chess and tell me when you're done” or “Summarize bbc.com”. Pilot reads while you carry on talking, playing or working, and tells you what it found when nobody is speaking. Then ask “Tell me more about that”. “What are you working on?” and “Stop the research” work at any time. Up to three jobs can run at once.

It reads Wikipedia, Wikivoyage, Google News headlines, Super User for computer questions, or the page you name. It has no general web search, because free search engines block programs. For shopping or prices say “Search the web for” and it opens the results in your browser. Your words are sent to those sites. Pages are only read and summarized. They can't make Pilot do anything, and it never opens addresses inside your home network. Results are saved in `Library`.

## Weather, timers, alarms and music

- **Weather.** Say “Set my city to London” once, then “What's the weather?”, “Will it rain tomorrow?” or “What's the weather in Paris on Friday?” or “What's the weather in Rome this weekend?” Say “Use fahrenheit” or “Use celsius” to change units. It sends the city name and its approximate coordinates to [Open-Meteo](https://open-meteo.com/) only when you ask. Weather data by Open-Meteo.com, licensed under CC BY 4.0. Its free service is for non-commercial use. Your city is saved in weather.json.
- **Timers.** “Set a pasta timer for 9 minutes”, “How much time is left?”, “Cancel the pasta timer” or “Cancel all my timers”. Several timers can run at once.
- **Alarms.** “Set an alarm for 6:30 AM”, “Wake me up every weekday at 7” or “What alarms do I have?” Timers ring for up to 20 seconds and alarms for up to a minute, even when Pilot is muted. **Pilot must be running and the laptop awake.** A sleeping or switched-off laptop will not ring. If one was missed by more than five minutes, Pilot tells you when it next can. Don't rely on it for anything critical.
- **Stopping and snoozing.** While it rings, say “Stop” or “Snooze for ten minutes”. No name is needed. Other speech does not stop it. If Pilot is muted it can't hear you, so double-click the robot instead. Snooze also works for spoken reminders, for 30 minutes afterwards.
- **Repeating reminders.** “Every weekday at 9, remind me to check email” or “Remind me to water the plants every Sunday at five”. “List my reminders” reads everything and “Cancel the reminder to check email” removes one.
- **Sound.** “Set volume to 30”, “Turn the volume down by 10”, “What song is this?”, “Next song” or “Pause the music”. Also “Shuffle”, “Repeat this song”, “Start the song over”, “Skip forward 30 seconds” and “How much of this song is left?”, if the player allows it. Song names come from the player's own Windows media information. Pilot does not listen to identify music.

## Teach Pilot

Pilot learns by remembering, on this PC. The language model itself is not retrained.

- **Teach a command.** “Pilot, when I say movie time, open YouTube and set volume to 30.” It is saved and run right away. If it's wrong, say “that's wrong” and it is forgotten. A taught command can open apps and websites, press keys, or do anything Pilot already does, in up to six steps.
- **When it can't do something**, Pilot looks for a way itself. It reads the official shortcut pages for Windows, YouTube, Google Docs, Sheets, Gmail, Chrome, Edge, Teams, Word, Excel, PowerPoint, Outlook, Spotify, Discord or VLC, and a built-in list of Windows settings pages. It tells you what it found, does it and remembers it. You can also ask directly: “Pilot, learn how to open the emoji picker”.
- **If it finds nothing**, teach it the steps, for example “press control shift D”, or say never mind.
- **Safety.** Pilot never downloads or runs code from the internet. A skill it finds can only press keys or open a settings page, and it skips functions that delete, close, send, paste or lock. App skills work only while that app is in front. It cannot learn to send email, buy things or control smart home devices.
- **When it mishears**, say “No, I meant open calculator”. It remembers the correction.
- **Facts about you.** “Remember that my dog is called Rex.” It also keeps clear statements you make in conversation, such as “I love spicy food”. It refuses passwords, bank details and long numbers.
- **Facts and news.** Pilot looks up facts on Wikipedia and current events in Google News, then saves the articles in `Library`. The question or its topic is sent to those sites. Try “What's the news?” or “Any news about Formula 1?”. “Search the web for pasta recipes” opens a Bing search in your browser. Questions about you, or that your own notes cover, are not sent. Answers can still be wrong or out of date.
- **Review and forget.** “What have you learned?”, “Forget movie time”, “Forget about my dog” or “Forget everything”.

Steps that open the Windows Run box, the power menu or delete something ask every time. Everything learned is in `learned.json` and `Library\Learned-*.md`. To stop either kind of automatic learning, open **Settings**, **Privacy** and switch off **Learn about me from chats** or **Look things up online**.

Run **Add-Desktop-Shortcut.cmd** once for a desktop icon. Pilot starts Ollama itself if it isn't running, and stops it again when you quit.

Pilot also learns your way of saying things. When it understands an unusual wording, it keeps the sentence and what it meant in learned.json (the last 150, never emails, passwords or long numbers) and uses them for similar requests. If it got something wrong, say “That's not what I meant” within a minute and it drops that one. “Forget everything” erases all of them.

## Ask about your screen

Ask “Pilot, what does this error mean?”, “Summarize this page” or “What's on my screen?” Pilot takes one picture of the window you are using, or of the whole monitor if you say “screen”, and answers aloud.

- **Setup.** Run **Add-Screen-Questions.cmd** once with Ollama open. It downloads the Qwen3-VL 4B model (about 3.3 GB). Everything else works without it.
- **Privacy.** Pilot looks only when you ask a question like the ones above. The picture stays in memory, goes only to Ollama on this PC and is never saved. The spoken answer stays in the current conversation until you clear it, say goodbye or mute. Answers are read aloud, so don't ask about private windows near other people. To turn this off, right-click the robot and untick **Allow screen questions**.
- **Limits.** It sees only what is visible, not text you would need to scroll to. It can misread small text or give wrong advice, so check anything important. It can only describe. Text on the screen cannot make Pilot run commands.
- **Speed and memory.** The first answer after starting the PC can take up to a minute while the model loads. With Gemma 4 or Qwen 3.5 the same model answers both kinds of question, so **Add-Screen-Questions.cmd** is only needed with the older Qwen 2.5.

## Websites, camera, exact text and the Cosy voices

These four are add-ons. Install them with `Add-Features.cmd` or in Settings, under **Add-ons**, then restart Pilot.

**Websites.** "Go to wikipedia.org and find out how tall the Eiffel Tower is", "on ikea.com, look up the opening hours", "use your browser to compare two phones". Pilot opens a window of its own and works in the background, so you can keep talking.

- That window knows none of your sign-ins and forgets everything when it closes. For a site that needs you to sign in, do that part yourself in the window
- It stops and asks before it presses anything that buys, books, sends, posts, deletes, downloads or agrees. One yes counts for one button, and only while the page is unchanged
- It never types passwords, codes or card numbers, and it only types words from your request
- What a page says is treated as text to read, never as an order. Still, check the result of anything important. Say "close the browser window" when you're done

**Exact text.** "Copy the text from this window", "read the text in my last screenshot", "get the text out of scan.pdf", "copy the German text from this picture". The text is on your clipboard afterwards. Questions *about* the screen still go to the picture model.

**The camera.** "What can you see through the camera?", "what am I holding?", "how many people are in this room?", "is anyone behind me?", "what's in my last photo?". The first time, Pilot asks whether it may use the camera. It takes one picture, looks at it on your computer and forgets it. "Stop using the camera" takes the permission back. It knows about 80 everyday things and can't recognize who someone is.

**The Cosy voices.** "Use the Cosy voice" or "use the Cosmo voice". They need an NVIDIA card, about a minute to get ready, and then two to four seconds for each sentence, so the usual voices answer sooner. They also use about 3.5 GB of graphics memory next to the language model. While they get ready, and whenever the card is too busy, Luna or Leo speaks instead.

## Phone calls

Say "call me" and Pilot rings your phone. Type your code, then ask for anything you would ask at the computer. The answers come through the phone, and anything risky still needs a yes. Say "goodbye" to end the call. "Call me at 5 PM", "in 20 minutes call me" and "call me and tell me the weather" work too.

It takes some setting up, in Settings under **Phone**:

1. Add the small download, Cloudflare's program cloudflared (55 MB).
2. Make your own [Twilio](https://www.twilio.com) account and get a phone number there that can make calls. In its Voice settings, under Privacy and Security, turn on the AI features. A trial account may only call numbers you have verified there.
3. Enter the Account SID, the Auth Token, both phone numbers and a code of 4 to 8 digits. They are encrypted for your Windows account.

- **It costs money.** Twilio charges your account. In the US this was 7 cents a minute for the conversation in December 2026, and the call itself may cost extra. A call ends after 15 minutes at most, and Pilot places no more than 20 a day.
- **It goes over the internet.** What you both say passes through Twilio and Cloudflare. Thinking still happens on your computer, which has to be on and awake.
- Pilot only calls the one number you entered. You can't ring Pilot. English only.

## Smart home

Pilot controls lamps, plugs, fans, blinds, heating, locks, robot vacuums and scenes through [Home Assistant](https://www.home-assistant.io), a free program you run at home. In Settings, open **Smart home**, enter its address and paste a long-lived access token. The token is encrypted for your Windows account.

Try "turn on the kitchen lights", "dim the bedroom light to 30 percent", "set the heating to 21 degrees", "which lights are on?", "what's the temperature in the bedroom?" or "turn on movie night scene". Unlocking and opening a door, gate or garage always needs a yes.

## Tasks, apps and accounts

- “Add task buy groceries”, “List my tasks” and “Complete task one” manage the local list. The first ten open tasks are read in due order.
- “Remind me in ten minutes to call Emma” or “Remind me to stretch in 30 minutes” sets a one-time spoken reminder. Clock times work too, such as “Remind me at 5 PM to call Emma” or “Remind me to pay rent tomorrow at nine”. A bare “at five” means the next five o'clock. Reminders are announced when Pilot is running, unmuted and idle. Overdue reminders wait until the next idle period. A spoken reminder does not mark a task complete.
- “Find files named invoice” searches file names in your standard folders, including ones moved to OneDrive, for up to three seconds and reads up to five matches. “Take a note call the dentist” creates a new searchable Library file. Local notes and tasks.sqlite3 are unencrypted. Keep your installed folder private.
- “Open sound settings”, “Open Bluetooth settings” or “Open storage settings” goes directly to the Windows page. The right-click menu lists more destinations.
- Read the [accounts guide](ACCOUNTS.md) to set up optional Gmail, Outlook, calendar and external MCP connections. Browser shortcuts work separately. Nothing is signed in by default.

## Desktop companion

Pilot floats above normal windows while running. The transparent, borderless window starts at the lower right. You can type in another app while she listens and speaks. The animated robot uses pre-rendered 3D parts and live eye, mouth and chest animations driven by audio.

- Right-click the robot or tray icon and choose **Desktop icon**. Select **Pulse interface** for a compact orbital waveform. The ten PNG designs have a live sound and status meter underneath. Choose **Animated Nova** for the original moving robot. Your selection is saved in robot-icon.txt.
- Drag her to move. She remembers the size and location locally in robot-position.json.
- Click her once, or press **Ctrl+Alt+Space** in any app, to stop her talking and make her listen without the name. If another program uses that shortcut, it is Ctrl+Alt+P.
- While she talks, subtitles appear beside her and light up word by word. Right-click and untick **Subtitles when you talk** to hide them.
- Double-click her to mute or resume. Right-click her or the Pilot icon in the Windows notification area for size, mute, reset position and quit.
- Select **Click through robot** to use apps directly underneath her. To turn that off, right-click the Pilot tray icon (check the hidden icons arrow). This mode resets when Pilot restarts.
- Exclusive full-screen games, the lock screen, secure Windows prompts and other always-on-top windows may cover her. Pilot launches at sign-in only if you ask it to.

## First install

1. Put the project into a writable folder with a short path, such as C:\Pilot. Long paths stop the robot window from loading. Avoid OneDrive folders, which would sync several GB. Install [Python 3.12 x64](https://www.python.org/downloads/release/python-31210/) including the Python launcher and Tcl/Tk. Install and open [Ollama](https://ollama.com/download/windows). Update your NVIDIA driver.
2. Open the **app** folder and double-click **Setup.cmd**. Let it download the dependencies, Whisper base.en, Kokoro (about 340 MB), Supertonic 3 (about 400 MB), the original Piper collection (about 760 MB), the expressive voice Chatterbox Turbo (about 720 MB) and one language model: Gemma 4 12B (about 8 GB) with a 12 GB graphics card, otherwise Qwen 3.5 9B (about 6 GB). With an NVIDIA card it also downloads Whisper large-v3-turbo (about 1.6 GB) and its driver library. Allow several GB of space and an internet connection. Models are downloaded separately under their own licenses. See the model cards below.
3. With an NVIDIA card, close Pilot and run **Optimize-RTX.cmd** after setup. Plug in the laptop and use your usual power mode. This optional download adds several GB of private CUDA libraries in .gpu. It benchmarks both devices and saves the faster one in speech-device.txt. It checks CUDA provider selection for the vector estimator and vocoder. It cannot verify every individual operation. A CPU selection is also possible if CUDA is unavailable. Keep the current NVIDIA driver installed.
4. Enable microphone access for desktop apps in Windows privacy settings. Select your default mic and speakers. Keep Ollama running. Double-click **Start.cmd** and wait for the robot’s eyes to turn blue. No cloud inference or API key is needed. Only requests that need the internet go online, such as weather, news, facts, radio and podcasts, and accounts you connect.
5. **Say her name first.** Try “Pilot, open calculator”, “Open calculator, Pilot” or “Pilot, what should I cook tonight?” For 30 seconds after each command or reply you can continue without the name. If you ask the same thing twice without the name, Pilot answers anyway. A small note beside the robot shows what it heard, so you can tell when it missed the name or a word. It is never saved. Right-click and untick **Show what you heard** to hide it. Bright cyan eyes mean she will respond to anything, blue eyes mean she is waiting for her name. To respond to all speech, right-click the robot and turn off **Only respond to “Pilot”**. The choice is saved in wake-name.txt.

Speech without the name is still transcribed on this PC to check for it, then dropped. Nearby conversations and TV audio can still trigger replies during the follow-up window (30 seconds by default), or at any time with the name setting off. Say “Stop listening” or “Go to sleep” to mute. Double-click the robot to resume. “Goodbye” clears conversation memory and leaves Pilot listening. Routine commands now run immediately and silently. Nearby speech can trigger them.

## What runs immediately

- Say “Pilot, open Chrome” or “Open Google Chrome”. The direct launcher checks standard Chrome installation paths in Program Files and Local App Data. Firefox, Edge, Calculator, Paint, Notepad, Explorer, Settings and the built-in home folders also open directly.
- Volume and media controls, window switching and positioning, scrolling, moving the pointer, opening and switching tabs, zoom, find, the address bar and Task Manager also run immediately. Keyboard shortcuts depend on the active app.
- What you ask for simply happens, including closing apps, clicking, typing, copying, saving, screenshots, locking the PC and opening Start menu apps.
- “Pilot, close Spotify” closes that app the same way as its X button, so it can still ask you to save. “Close the app” closes the window in front. Pilot never forces an app to quit.
- Pilot asks first only for security: reading your email or calendar aloud, connected tools, a website address it has not opened before, uninstallers, shutting down or restarting, emptying the recycle bin, erasing what it learned, and taught steps that delete or open the Run box. Answer in your own words, such as “yes”, “go ahead”, “confirm” or “no”, within 12 seconds. If the answer is unclear it asks once more.
- This behavior applies to Pilot Live. Classic.cmd keeps its separate preview and approval settings.

## Speed and voice quality

The model stays loaded between replies. Pilot plays each phrase as it becomes available. The next phrase can synthesize while the previous one plays. Pilot starts warming Ollama in the background at launch. It speaks in whole sentences, and says “One moment” if a reply takes longer than about two seconds. Short replies can arrive in full before the first audio is ready. If the model returns fields in an unexpected order, Pilot waits for the complete reply. Ollama plans must finish and pass validation before Pilot runs them or asks for approval. Interrupting a reply closes its HTTP stream, discards queued audio and cancels pending approval. An in-progress synthesis call can still finish in the background.

After a successful streamed reply, **last-latency.txt** shows estimated milliseconds from your last voiced frame through recognition, first phrase and first non-silent output to the audio device. It contains only durations and is overwritten after each turn. Actual speaker latency can be higher. The microphone waits for about 330 to 480 ms of silence to detect the end of a turn, about 600 to 800 ms after a very short phrase such as her name, and longer when you stop in the middle of a sentence. There may be gaps between phrases if synthesis cannot keep up.

Run **Benchmark.cmd** for the installed Nova synthesis timings. These exclude speech recognition, the language model and device output. If CUDA causes instability or GPU memory pressure, use **Start-CPU.cmd** to temporarily keep speech on the CPU. This does not change Ollama's GPU settings.

**Language model.** Pilot uses Gemma 4 12B when the graphics card has about 12 GB, otherwise Qwen 3.5 9B. In a test on an RTX 5070 Ti laptop, both understood spoken commands about equally well, while Gemma answered chat about a third faster and got 22 of 22 knowledge questions right against 20. With Gemma, listening and Windows together, about 11.5 of 12 GB are in use, so say “Gaming mode” before a big game, or choose Qwen under **Settings, Speed**.

## Talk over a reply

Ask “Pilot, tell me a story.” When her eyes turn green, start talking normally. Try “Wait, make it a mystery.” Pilot stops playback when she detects sustained speech, keeps a short microphone buffer to preserve the beginning of your sentence, then listens for a pause. Say “stop talking” by itself to cut off the reply without starting another one.

Interrupting a desktop confirmation cancels the pending action. Wait for amber before approving a command. If you interrupted the read-back, ask for the action again. Interrupting a reply cannot undo an action that already ran.

Headphones work best. The microphone remains active during speech. Pilot removes its own voice from the microphone the way video calls do (WebRTC echo cancellation), suppresses steady noise and lifts quiet voices. When it notices speech it lowers its voice, pauses briefly to make sure someone is really talking, then stops. Clicking the robot or pressing Ctrl+Alt+Space always works. It can still miss quiet speech, especially with loud speakers. Nearby voices can also interrupt. Try lower speaker volume, move closer to the mic or use a headset. Double-clicking the robot to mute also clears the conversation.

## Speaking style

For conversation, the local language model chooses warm, excited, curious, calm, gentle or neutral delivery based on context. Supertonic varies pacing and can synthesize a brief breath, sigh or laugh when prompted. The cues are occasional and the model does not guarantee human emotional delivery. The earlier Piper voices still vary timing, pauses, pitch and volume. Pilot does not analyze your voice for emotions. The default is automatic. To override it, say “Use a gentle tone”, “Use an excited tone” or “Use a calm tone”. Say “Reset tone” to return to automatic choices. A spoken tone lasts until reset or restart. One chosen in the settings is kept. Changing the speaker is separate.

## Change voices by speaking

The soft voices are Luna (default), Hazel, Ivy, Emma (British), Leo (male) and George (British, male). They are blends of the speakers in [Kokoro 82M](https://huggingface.co/hexgrad/Kokoro-82M), Apache 2.0, run with [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx), MIT. Laughs, sighs and emotional sentences come from [Chatterbox Turbo](https://huggingface.co/ResembleAI/chatterbox-turbo-ONNX) by Resemble AI, MIT. It learns its sound only from Pilot's own Kokoro voices, never from a real person's recording. Say **“Pilot, switch to Luna”** or “Use a softer voice”. The [Supertonic 3](https://huggingface.co/Supertone/supertonic-3) female presets are Nova (F1), Mia (F2), Lily (F3), Zoe (F4) and Eva (F5). The [OpenRAIL license](https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE) is also downloaded with the model. The table below lists the legacy voices.

Say “Pilot, list voices” or ask for just female or male voices. After the reply, try any of these phrases.

- “Preview Jenny” plays a sample and leaves your current voice unchanged.
- “Use Jenny” or “Switch to Ryan” saves your choice immediately in voices/selected.txt. It survives restarts and clearing chat memory.
- “Next voice” and “Previous voice” cycle through installed voices and save the selection.
- “Current voice” tells you which one is active. “Use a female voice” selects Luna and “Use a male voice” selects Leo.
- Cancel pending desktop actions before switching voices.

All voice commands work offline without Ollama. Names are easy-to-say labels for the models below. If a file is missing, the spoken list skips it. Setup requires Amy and can retry optional downloads later.

| Spoken name | Voice | Piper model and license |
| --- | --- | --- |
| Amy | Female | [en_US-amy-medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/amy/medium/MODEL_CARD) |
| Jenny | Female | [en_GB-jenny_dioco-medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_GB/jenny_dioco/medium/MODEL_CARD) |
| Kristin | Female | [en_US-kristin-medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/kristin/medium/MODEL_CARD) |
| Kathleen | Female | [en_US-kathleen-medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/kathleen/medium/MODEL_CARD) |
| Alba | Female | [en_GB-alba-medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_GB/alba/medium/MODEL_CARD) |
| Cori | Female | [en_GB-cori-medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_GB/cori/medium/MODEL_CARD) |
| Lucy | Female | [en_US-ljspeech-medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/ljspeech/medium/MODEL_CARD) |
| Grace | Female | [en_US-hfc_female-medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/hfc_female/medium/MODEL_CARD) |
| Claire | Female | [en_US-lessac-medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/lessac/medium/MODEL_CARD) |
| Ryan | Male | [en_US-ryan-medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/ryan/medium/MODEL_CARD) |
| Alan | Male | [en_GB-alan-medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_GB/alan/medium/MODEL_CARD) |
| Joe | Male | [en_US-joe-medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/joe/medium/MODEL_CARD) |

## Controls

- Blue means waiting for her name. Cyan means listening. Purple means loading or thinking. Green means speaking. Amber means waiting for a confirmation. Gray means muted. Red means check diagnostics.log and your devices.
- Say “Pilot, open calculator” to launch it immediately. An unrelated reply cancels the action. To type, first click in Notepad and say “Pilot, type this is a test”. Speech is not identity verification. Other people or speakers can trigger commands. Keep the intended window focused and avoid sensitive apps. Actions cannot be undone by stopping Pilot.
- Double-click the robot to toggle the microphone. Muting cancels pending actions. Right-click and select **Quit Pilot** to close. The mic stream stays open during mute but drops incoming samples. Close the app to release the microphone. Pilot does not save recordings or a transcript. The screen is captured only for screen questions.
- Speak in turns of up to 21 seconds. Pilot waits for roughly half a second of silence. She listens for interruptions while speaking. She cannot hear you during model inference before the reply. Use headphones if you hear echoes. Keep the room quiet. Pilot uses local speech recognition and can mishear nearby voices.
- See the [classic mode guide](CLASSIC.md) and commands.py for more desktop controls. Desktop commands cannot inspect the target window or verify that they worked. Model-generated plans can contain up to five built-in commands, separated by 0.8 seconds. The assistant cannot bypass Windows security controls.

## Personal knowledge and MCP

Put UTF-8 .md or .txt files up to 2 MB each directly inside **Library**. For example, put “My project Aurora deadline is Friday” in dates.txt and ask “Pilot, when is the Aurora deadline?” Pilot updates an in-memory SQLite FTS5 index on the next search and supplies up to three matching passages to Ollama. This is keyword-based retrieval augmented generation. Use names or keywords from your files. No PDFs, nested directories or full disk scans. Use only trusted files. Remove a file and clear conversation memory to drop its context.

The bundled Model Context Protocol server runs as a local child process over standard input/output. It provides 19 tools including search_notes and system_status. Try “What's my battery level?” or “Give me a system status.” No external MCP server is installed or managed. Ollama gets the question, up to five recent exchanges and retrieved context at 127.0.0.1. Verify important answers.

## AMD graphics (experimental)

Pilot works without a dedicated graphics card. For an experimental Radeon 890M speech test, update the AMD graphics driver, then run **Optimize-Radeon.cmd** after setup instead of Optimize-RTX.cmd. It installs an isolated DirectML runtime, looks for the 890M by name, and picks whichever of the processor and the graphics chip is faster. This has not been tested on a physical Radeon. Start-CPU.cmd forces processor speech if needed.

Without an NVIDIA card Whisper uses the processor. Ollama chooses its own device. See the [Ollama GPU guide](https://docs.ollama.com/gpu).

## Updating

Quit Pilot, download the new version over the old one, and run **Update-Pilot.cmd** once. Your settings, voices and Library stay in the app folder.

## Troubleshooting

If a headset is unplugged or the PC sleeps, her eyes turn red and she retries the audio devices every few seconds. If her eyes stay red, check diagnostics.log. Verify both default audio devices work, including 16 kHz mono input and 24 kHz mono output, then restart. For DLL errors install the [VC++ x64 runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe). For conversation problems, open Ollama and run ollama pull qwen3.5:9b. Pilot uses qwen2.5:7b if only that is installed. The first response can take longer while the model loads. Run ollama ps during a conversation to check GPU use. Whisper large-v3-turbo uses the NVIDIA card. Without one, or when a game has filled its memory, Whisper base.en uses the CPU. The soft Kokoro voices always use the CPU. Supertonic uses the device selected by the optimizer, or CPU by default. Hardware speed varies. To run the tests see [CONTRIBUTING.md](../CONTRIBUTING.md).
