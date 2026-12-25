"""Fixed browser destinations and Windows Settings pages."""
SITES={
 "gmail":"https://mail.google.com/", "google calendar":"https://calendar.google.com/",
 "google drive":"https://drive.google.com/", "google docs":"https://docs.google.com/",
 "google sheets":"https://sheets.google.com/", "google meet":"https://meet.google.com/",
 "outlook":"https://outlook.live.com/mail/","outlook calendar":"https://outlook.live.com/calendar/",
 "one drive":"https://onedrive.live.com/", "teams":"https://teams.microsoft.com/",
 "instagram":"https://www.instagram.com/", "instagram messages":"https://www.instagram.com/direct/inbox/",
 "whatsapp":"https://web.whatsapp.com/", "telegram":"https://web.telegram.org/",
 "facebook":"https://www.facebook.com/", "messenger":"https://www.messenger.com/",
 "linkedin":"https://www.linkedin.com/", "discord":"https://discord.com/app",
 "slack":"https://app.slack.com/", "reddit":"https://www.reddit.com/",
 "twitter":"https://x.com/", "threads":"https://www.threads.com/", "youtube":"https://www.youtube.com/",
 "github":"https://github.com/", "notion":"https://www.notion.so/", "trello":"https://trello.com/",
 "spotify":"https://open.spotify.com/", "tik tok":"https://www.tiktok.com/", "dropbox":"https://www.dropbox.com/",
 "netflix":"https://www.netflix.com/","prime video":"https://www.primevideo.com/","amazon":"https://www.amazon.com/","google":"https://www.google.com/","google maps":"https://www.google.com/maps","maps":"https://www.google.com/maps",
 "google photos":"https://photos.google.com/","google translate":"https://translate.google.com/","wikipedia":"https://www.wikipedia.org/","pinterest":"https://www.pinterest.com/","twitch":"https://www.twitch.tv/","canva":"https://www.canva.com/",
 "youtube music":"https://music.youtube.com/","snapchat":"https://web.snapchat.com/","chat gpt":"https://chatgpt.com/","claude":"https://claude.ai/","google classroom":"https://classroom.google.com/","khan academy":"https://www.khanacademy.org/","duolingo":"https://www.duolingo.com/"
}
SETTINGS={name+" settings":"ms-settings:"+page for name,page in {
 "display":"display","sound":"sound","bluetooth":"bluetooth","wifi":"network-wifi",
 "network":"network","power":"powersleep","battery":"batterysaver","storage":"storagesense",
 "apps":"appsfeatures","privacy":"privacy","camera":"privacy-webcam","microphone":"privacy-microphone",
 "update":"windowsupdate","notifications":"notifications","personalization":"personalization",
 "mouse":"mousetouchpad","accessibility":"easeofaccess","accounts":"yourinfo"}.items()}
