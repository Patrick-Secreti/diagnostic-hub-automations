"""Daily private Discord brief; do not persist channel analytics to Git."""
import os, json, re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import AuthorizedSession
import requests
from delivery_receipt import confirmed

def main():
    token = json.loads(os.environ["YOUTUBE_ANALYTICS_TOKEN_JSON"])
    session = AuthorizedSession(Credentials.from_authorized_user_info(token))
    def get(url, **params):
        r = session.get(url, params=params, timeout=30)
        if not r.ok:
            try:
                reason = r.json().get("error", {}).get("status", "unknown")
            except ValueError:
                reason = "unknown"
            raise RuntimeError(f"Google API HTTP {r.status_code}: {reason}")
        return r.json()
    def data(resource, **params):
        return get("https://www.googleapis.com/youtube/v3/" + resource, **params)
    def report(start, end, metrics, **params):
        d = get("https://youtubeanalytics.googleapis.com/v2/reports", ids="channel==MINE", startDate=str(start), endDate=str(end), metrics=metrics, **params)
        keys = [h["name"] for h in d.get("columnHeaders", [])]
        return [dict(zip(keys, r)) for r in d.get("rows", [])]
    def optional(label, fn):
        try:
            return fn()
        except Exception as e:
            print(label + " unavailable:", type(e).__name__, str(e)[:100] if isinstance(e, RuntimeError) else "")
            return None
    def fmt(n):
        return f"{n:,.0f}"
    def hrs(n):
        return f"{n/60:,.1f} h"
    def dur(n):
        s = round(n)
        return f"{s//60}m {s%60:02d}s"
    def clean(s):
        return re.sub(r"([\\*_~`|<>\[\]])", r"\\\1", str(s))[:130]
    channel = data("channels", part="snippet,statistics,contentDetails", mine="true")["items"]
    if len(channel) != 1:
        raise RuntimeError("Expected exactly one authorized channel")
    ch = channel[0]
    stats = ch["statistics"]
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    end = today - timedelta(days=1)
    metrics = "views,estimatedMinutesWatched,averageViewDuration,subscribersGained,subscribersLost,comments"
    daily = report(end-timedelta(days=40), end, metrics, dimensions="day", sort="day")
    if not daily:
        raise RuntimeError("No dated analytics rows available")
    from datetime import date
    last = date.fromisoformat(daily[-1]["day"])
    start = last-timedelta(days=27)
    recent = daily[-1]
    fields = []
    def field(name, value, inline=False):
        fields.append({"name":name,"value":value or "Unavailable","inline":inline})
    subs = stats.get("subscriberCount") if not stats.get("hiddenSubscriberCount") else None
    field("Subscribers (rounded)", fmt(int(subs)) if subs is not None else "Unavailable", True)
    field("Lifetime views",fmt(int(stats["viewCount"])),True)
    change = recent["subscribersGained"]-recent["subscribersLost"]
    field("Latest reporting day", f"Views: **{fmt(recent['views'])}** | Net subs: **{change:+,}**\nComments: **{fmt(recent['comments'])}** | All watch time: **{hrs(recent['estimatedMinutesWatched'])}**")
    types = optional("Content breakdown",lambda:report(start,last,metrics,dimensions="day,creatorContentType",sort="day"))
    if types is not None:
        vod = [r for r in types if r["creatorContentType"]=="VIDEO_ON_DEMAND"]
        def total(days, key, rows=vod):
            return sum(r[key] for r in rows if date.fromisoformat(r["day"])>=last-timedelta(days=days-1))
        v7=total(7,"views")
        avg = sum(r["views"]*r["averageViewDuration"] for r in vod if date.fromisoformat(r["day"])>=last-timedelta(days=6))/v7 if v7 else None
        shorts = [r for r in types if r["creatorContentType"]=="SHORTS"]
        field("Long-form watch time · videos only", f"Latest day: **{hrs(total(1,'estimatedMinutesWatched'))}**\n7 days: **{hrs(total(7,'estimatedMinutesWatched'))}** | 28 days: **{hrs(total(28,'estimatedMinutesWatched'))}**\n7-day avg view duration: **{dur(avg) if avg is not None else 'N/A'}**\nLatest day views: {fmt(total(1,'views'))} videos / {fmt(total(1,'views',shorts))} Shorts")
        vals=[sum(r["estimatedMinutesWatched"] for r in vod if r["day"]==str(last-timedelta(days=i))) for i in range(6,-1,-1)]
        peak=max(vals) or 1
        bars="▁▂▃▄▅▆▇█"
        field("7-day video watch trend","".join(bars[min(7,int(v/peak*7))] for v in vals)+"  ·  "+" / ".join(f"{v/60:.1f}" for v in vals)+" h")
    else:
        field("Long-form watch time","Unavailable — content-type report failed")
    rev=optional("Revenue",lambda:report(start,last,"estimatedRevenue",dimensions="day",currency="USD",sort="day"))
    if rev:
        field("Estimated revenue · USD",f"${rev[-1]['estimatedRevenue']:,.2f} on {rev[-1]['day']}\n${sum(r['estimatedRevenue'] for r in rev):,.2f} over available days since {start}",True)
    else:
        field("Estimated revenue","Unavailable / no reported data",True)
    top=optional("Top videos",lambda:report(last-timedelta(days=6),last,"views,estimatedMinutesWatched",dimensions="video,creatorContentType",sort="-estimatedMinutesWatched",maxResults=50))
    if top is not None:
        top=[r for r in top if r["creatorContentType"]=="VIDEO_ON_DEMAND"][:3]
        ids=[r["video"] for r in top]
        names=optional("Video titles",lambda:data("videos",part="snippet",id=",".join(ids)).get("items",[])) if ids else []
        titles={v["id"]:v["snippet"]["title"] for v in (names or [])}
        field("Top regular videos · 7 days, by watch time","\n".join(f"{i+1}. [{clean(titles.get(r['video'],r['video']))}](https://www.youtube.com/watch?v={r['video']}) — {hrs(r['estimatedMinutesWatched'])}, {fmt(r['views'])} views" for i,r in enumerate(top)) or "No videos in returned ranking")
    traffic=optional("Traffic sources",lambda:report(last-timedelta(days=6),last,"views",dimensions="insightTrafficSourceType",sort="-views"))
    if traffic:
        labels={"YT_SEARCH":"YouTube Search","RELATED_VIDEO":"Suggested videos","EXT_URL":"External links","NO_LINK_OTHER":"Direct / unknown","YT_OTHER_PAGE":"Other YouTube pages","SUBSCRIBER":"Browse / subscriptions","SHORTS":"Shorts"}
        denominator=sum(r["views"] for r in traffic)
        field("Traffic sources · 7 days (reported views)","\n".join(f"{labels.get(r['insightTrafficSourceType'],r['insightTrafficSourceType'].replace('_',' ').title())}: {r['views']/denominator:.0%}" for r in traffic[:5]) if denominator else "No views")
    field("Reporting notes","Analytics dates use Pacific time. Latest available day may lag. Video watch time excludes Shorts and live streams; not the monetization eligibility counter.")
    embed={"title":ch["snippet"]["title"]+" | Morning Brief","color":15022389,"fields":fields,"footer":{"text":"Analytics through "+str(last)+" · channel totals current at check"}}
    hook=os.environ["YOUTUBE_ACTIVITY_DISCORD_WEBHOOK_URL"]
    try:
        r=requests.post(hook,params={"wait":"true"},json={"allowed_mentions":{"parse":[]},"embeds":[embed]},timeout=30)
        if not r.ok or not r.json().get("id"):
            raise RuntimeError("Discord report rejected")
    except Exception:
        raise RuntimeError("Discord report delivery failed") from None
    confirmed()
    print("Morning brief delivered")
if __name__=="__main__":
    main()
