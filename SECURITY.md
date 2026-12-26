# Security

## Report a problem

Please report security problems privately, through **Security, Report a vulnerability** on the [project page](https://github.com/maddyleana820-spec/pilot-voice-assistant/security). Don't open a public issue. Only the newest version is supported.

## What to know before you use Pilot

- **Speech is not a password.** Anyone near the microphone, and sometimes a video, can give commands. "Only listen to me" helps, but it is a convenience and not a lock.
- **Pilot acts with your Windows permissions.** It asks first for risky things, such as sending email, shutting down, opening a new website or erasing data.
- **Your data is stored unencrypted** in the `app` folder: lists, notes, diary, memories and practice recordings. Keep that folder private. Email sign-ins are encrypted for your Windows account.
- **Text from outside is not trusted.** Web pages, emails and the screen are read and summarized, and are not treated as commands.
- **Phone calls open a way in, only during a call.** Twilio reaches Pilot through a Cloudflare tunnel at a random address that works once. Pilot also checks that it is the call it just placed, and listens to nothing until your code was typed. Whoever has your unlocked phone and the code can use Pilot. Twilio's request signature is not checked.
- **Tool servers** you add in `connections.json` can do whatever your account can do. Add only ones you trust.
