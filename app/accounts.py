"""Read-only, opt-in mail and calendar integrations. Sign-in happens in a browser."""
from pathlib import Path
from datetime import datetime, timedelta
import os
import json
import outside

BASE=Path(__file__).resolve().parent
GOOGLE=["https://www.googleapis.com/auth/gmail.metadata","https://www.googleapis.com/auth/calendar.events.readonly"]
MICROSOFT=["Mail.ReadBasic","Calendars.ReadBasic"]


def store(name, value=None):
    import win32crypt
    path=Path(os.environ["LOCALAPPDATA"])/"NovaPilot"/(name+".bin")
    if value is None:
        if not path.is_file():
            return ""
        return win32crypt.CryptUnprotectData(path.read_bytes(),None,None,None,1)[1].decode()
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes(win32crypt.CryptProtectData(value.encode(),"Pilot",None,None,None,1))


def google(connect=False):
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    if connect:
        flow=InstalledAppFlow.from_client_secrets_file(str(BASE/"google-client.json"),GOOGLE)
        creds=flow.run_local_server(host="localhost",port=0,prompt="consent",open_browser=True)
    else:
        cache=store("google")
        if not cache:
            return None
        creds=Credentials.from_authorized_user_info(json.loads(cache),GOOGLE)
        if creds.valid:
            return creds.token
        creds.refresh(Request())
    store("google",creds.to_json())
    return creds.token


def microsoft(connect=False):
    import msal
    cache=msal.SerializableTokenCache()
    if not connect:
        saved=store("microsoft")
        if not saved:
            return None
        cache.deserialize(saved)
    app=msal.PublicClientApplication((BASE/"microsoft-client.txt").read_text().strip(),
                                     token_cache=cache,enable_broker_on_windows=False)
    if connect:
        result=app.acquire_token_interactive(scopes=MICROSOFT,prompt="select_account")
    else:
        accounts=app.get_accounts()
        result=app.acquire_token_silent(MICROSOFT,account=accounts[0]) if accounts else None
    if not result or not result.get("access_token"):
        return None
    if cache.has_state_changed:
        store("microsoft",cache.serialize())
    return result["access_token"]


def brief(provider: str, category: str) -> str:
    """Read up to five unread inbox subjects or today's remaining calendar events."""
    import requests
    if provider not in ("google","microsoft") or category not in ("inbox","calendar"):
        return "Unsupported provider or category."
    try:
        is_google=provider=="google"
        token=google() if is_google else microsoft()
        if not token:
            return "Open Connect Accounts on your laptop to connect "+provider+"."
        def fetch(url,**params):
            outside.note(url)
            r=requests.get(url,headers={"Authorization":"Bearer "+token},params=params,
                           timeout=6,allow_redirects=False)
            r.raise_for_status()
            return r.json()
        graph="https://graph.microsoft.com/v1.0/me/"
        if category=="inbox":
            if is_google:
                base="https://gmail.googleapis.com/gmail/v1/users/me/messages"
                ids=fetch(base,labelIds=["INBOX","UNREAD"],maxResults=5).get("messages",[])
                subjects=[]
                for obj in ids:
                    headers=fetch(base+"/"+obj["id"],format="metadata",metadataHeaders="Subject")["payload"]["headers"]
                    subjects.append(next((h['value'] for h in headers if h['name'].lower()=="subject"),"Untitled"))
            else:
                rows=fetch(graph+"mailFolders/inbox/messages",**{"$filter":"isRead eq false","$select":"subject","$top":5})
                subjects=[m.get("subject") or "Untitled" for m in rows["value"]]
            return "Unread subjects. "+". ".join(s[:120] for s in subjects) if subjects else "No unread inbox messages."
        now=datetime.now().astimezone()
        end=(now+timedelta(days=1)).replace(hour=0,minute=0,second=0,microsecond=0)
        if is_google:
            rows=fetch("https://www.googleapis.com/calendar/v3/calendars/primary/events",
                       timeMin=now.isoformat(),timeMax=end.isoformat(),maxResults=5,singleEvents="true",orderBy="startTime")
            events=[(e['start'].get('dateTime'),e.get("summary","Busy")) for e in rows.get("items",[])]
        else:
            rows=fetch(graph+"calendarView",startDateTime=now.isoformat(),endDateTime=end.isoformat(),
                       **{"$select":"subject,start,isAllDay","$orderby":"start/dateTime","$top":5})
            events=[(None if e["isAllDay"] else e["start"]["dateTime"]+"Z",e.get("subject") or "Busy") for e in rows["value"]]
        return ". ".join((datetime.fromisoformat(dt).astimezone().strftime("%H:%M") if dt else "All day")+" "+title[:120] for dt,title in events) or "No remaining events today."
    except Exception:
        return "Account request failed. Check your connection and permissions in Connect Accounts."


if __name__=="__main__":
    print("Pilot accounts | Read-only inbox subjects and calendar")
    print("1. Google    2. Microsoft    3. Forget Google    4. Forget Microsoft")
    choice=input("Choose a number: ").strip()
    if choice in ("1","2","3","4"):
        name="google" if choice in ("1","3") else "microsoft"
        if choice in ("3","4"):
            store(name,"")
            print("Local sign-in cleared. Revoke access in the provider's settings as well.")
        else:
            try:
                token=(google if name=="google" else microsoft)(True)
                print("Connected." if token else "No sign-in. Check docs/ACCOUNTS.md.")
            except Exception as error:
                print("Could not connect.",type(error).__name__,"See docs/ACCOUNTS.md for registration steps.")
