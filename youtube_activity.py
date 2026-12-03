"""Poll recent YouTube activity. Persist only keyed fingerprints, never user data."""
import os, json, hmac, hashlib, urllib.parse, urllib.request
import requests
from pathlib import Path
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import AuthorizedSession
from delivery_receipt import confirmed

def main():
    token = json.loads(os.environ["YOUTUBE_TOKEN_JSON"])
    session = AuthorizedSession(Credentials.from_authorized_user_info(token, ["https://www.googleapis.com/auth/youtube.readonly"]))
    hook = os.environ["YOUTUBE_ACTIVITY_DISCORD_WEBHOOK_URL"]
    key = token["client_secret"].encode()
    path = Path(os.environ["STATE_PATH"])
    def api(resource, **params):
        if resource == "commentThreads":
            response = requests.get("https://www.googleapis.com/youtube/v3/" + resource, params=params, headers={"X-Goog-Api-Key": os.environ["YOUTUBE_API_KEY"]}, timeout=30)
        else:
            response = session.get("https://www.googleapis.com/youtube/v3/" + resource, params=params, timeout=30)
        if not response.ok:
            try:
                error = response.json().get("error", {})
                reasons = [x.get("reason", "unknown") for x in error.get("errors", [])]
                reason = ",".join(str(x) for x in reasons) or str(error.get("status", "unknown"))
                reason = "".join(ch for ch in reason if ch.isalnum() or ch in "_,-")[:200]
            except (ValueError, TypeError, AttributeError):
                reason = "unknown"
            raise RuntimeError(f"YouTube {resource} HTTP {response.status_code}: {reason}")
        return response.json()
    def pages(resource, **params):
        for _ in range(5):
            result = api(resource, **params)
            yield from result.get("items", [])
            if not result.get("nextPageToken"):
                break
            params["pageToken"] = result["nextPageToken"]
    channel = api("channels", part="snippet,statistics", mine="true").get("items", [])
    if len(channel) != 1:
        raise RuntimeError("Expected one authorized YouTube channel")
    cid = channel[0]["id"]
    print("Authorized channel:", channel[0]["snippet"]["title"])
    events = []
    for item in pages("commentThreads", part="snippet", allThreadsRelatedToChannelId=cid, order="time", textFormat="plainText", maxResults=100):
        c = item["snippet"]["topLevelComment"]
        s = c["snippet"]
        if s.get("authorChannelId", {}).get("value") == cid:
            continue
        vid = item["snippet"].get("videoId")
        link = "https://www.youtube.com/watch?" + urllib.parse.urlencode({"v":vid,"lc":c["id"]}) if vid else "https://studio.youtube.com/channel/" + cid + "/comments"
        events.append(("comment:"+c["id"], "New comment", "A new comment is available on YouTube. Open the original to read and reply.", link, 3447003))
    for item in pages("subscriptions", part="subscriberSnippet", myRecentSubscribers="true", maxResults=50):
        s = item.get("subscriberSnippet", {})
        events.append(("sub:"+item["id"], "New public subscriber", "A new public subscription was detected. See YouTube Studio for details.", "https://studio.youtube.com/", 3066993))
    def fingerprint(value):
        return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()
    def save(seen):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"seen": sorted(seen)}, separators=(",",":")))
    if not path.exists():
        save({fingerprint(e[0]) for e in events})
        print("Initial baseline established; no historical notifications sent.")
        return
    seen = set(json.loads(path.read_text())["seen"])
    sent = 0
    for event_id, title, description, link, color in reversed(events):
        fid = fingerprint(event_id)
        if fid in seen:
            continue
        payload = {"allowed_mentions":{"parse":[]},"embeds":[{"title":title,"description":description,"url":link,"color":color,"footer":{"text":"Source: YouTube · Channel owner notification"}}]}
        req = urllib.request.Request(hook + ("&" if "?" in hook else "?") + "wait=true", data=json.dumps(payload).encode(), headers={"Content-Type":"application/json","User-Agent":"DiagnosticHub/1.0"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=20) as response:
                if not json.load(response).get("id"):
                    raise RuntimeError("Missing Discord receipt")
        except Exception:
            raise RuntimeError("Discord notification delivery failed") from None
        seen.add(fid)
        save(seen)
        confirmed()
        sent += 1
    print("New notifications delivered:", sent)

if __name__ == "__main__":
    main()
