# Accounts, social apps and tool servers

No account is automatically connected. Your browser handles sign-in. Never share passwords, login codes, app registration files, access tokens or the installed project directory.

## Browser apps

Right-click the floating companion and choose **Accounts and apps**, or say “Open Instagram messages”, “Open WhatsApp”, “Open Google Drive”, “Open Outlook”, “Open LinkedIn” or “Open Discord”. These shortcuts open the official site using the default browser's session. Pilot cannot see the page, read your posts or send messages through this feature. Review and send content in the browser yourself. See services.py for all destinations.

## Private inbox and calendar summaries

The optional connections read up to five unread inbox subject lines or up to five remaining calendar events today. Apart from Gmail with an app password, they do not send mail or edit events. A request goes to the provider after voice confirmation. Results go directly to local speech synthesis. Anyone near the microphone could say “confirm” or hear a result, so use headphones and mute Pilot in shared spaces.

### Gmail with an app password

This is the easy way and can also write emails. See Gmail in the [user guide](USER-GUIDE.md). The steps below are only needed for the Google calendar.

### Google

1. In [Google Cloud Console](https://console.cloud.google.com/), create or select your own project. Enable the Gmail API and Google Calendar API. Configure the Google Auth Platform consent screen and add yourself as a test user if required.
2. Create an OAuth client of type **Desktop app** in [Clients](https://console.cloud.google.com/auth/clients). Download its JSON and save as google-client.json beside Start.cmd. Keep this file private.
3. Run Connect-Accounts.cmd and choose 1. Sign in to your chosen Google account and approve Gmail metadata and read-only calendar events. Google testing-mode authorizations may expire.
4. Say “Read my Gmail” or “Check my Google calendar” and confirm when prompted.

### Microsoft

1. In [Microsoft Entra](https://entra.microsoft.com/), create an app registration that supports organizational and personal Microsoft accounts. Add a mobile and desktop redirect URI of http://localhost and enable public client flows. Add delegated Microsoft Graph permissions Mail.ReadBasic and Calendars.ReadBasic. Organization policies may require administrator consent.
2. Save the **Application (client) ID** alone as microsoft-client.txt beside Start.cmd. No client secret is needed.
3. Run Connect-Accounts.cmd and choose 2. Review scopes, then sign in through Microsoft.
4. Say “Check my Outlook inbox” or “Read my Microsoft calendar” and confirm when prompted.

One account per provider is supported. The login cache uses Windows user encryption (DPAPI) in %LOCALAPPDATA%\NovaPilot. Use Connect-Accounts.cmd options 3 or 4 to clear the local sign-in. Also revoke Pilot's authorization in Google or Microsoft account settings to remove provider-side access.

## Local MCP tools

Pilot starts knowledge.py as a local stdio MCP server. It exposes search_notes, system_status, add_task, list_tasks, complete_task, save_note, find_files, brief and the weather, timer, alarm and volume tools in everyday.py. Another MCP client can launch the server using the absolute path to .venv\Scripts\python.exe and the absolute path to knowledge.py as its single argument. Only grant this to trusted clients. Speech confirmations are enforced by Pilot Live. Other clients must enforce their own approvals.

To add a trusted local stdio server, copy connections.example.json to connections.json. Test “Run connection project notes”, then “confirm”. To extend the file, add a lowercase spoken name and set program to an absolute executable path or @python for Pilot's Python. Set args to the program's fixed startup arguments, tool to the exact MCP name, and arguments to its fixed JSON inputs. Connect the server to its own services using the server's documented sign-in flow. Do not store tokens in the file. Pilot passes only the MCP client's standard environment variables.

Review each configured executable and tool yourself. A server runs with your Windows permissions and can contact external services. Use low-risk read-only shortcuts. Anyone in earshot can request and confirm an alias. Pilot cannot verify a third-party server's behavior or undo its effects. Pilot starts a new session per request, checks the tool exists, and reads up to 800 characters of its text result. It does not install servers automatically.
