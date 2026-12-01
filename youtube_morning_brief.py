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
    change = recent["subscribersGained"]-recent["subscribersLost"]
    field("CHANNEL SIZE", f"**{fmt(int(subs)) if subs is not None else 'N/A'}** subscribers\n**{fmt(int(stats['viewCount']))}** lifetime views", True)
    field("LATEST DAY", f"**{fmt(recent['views'])}** views\n**{change:+,}** net subscribers", True)
    field("ENGAGEMENT", f"**{hrs(recent['estimatedMinutesWatched'])}** total watch time  ·  **{fmt(recent['comments'])}** comments")
    if len(daily)>1 and daily[-2]["day"]==str(last-timedelta(days=1)) and daily[-2]["views"]:
        pct=(recent["views"]/daily[-2]["views"]-1)*100
        field("VIEW MOMENTUM",f"**{pct:+.1f}%** vs preceding day", True)
    types = optional("Content breakdown",lambda:report(start,last,"views,estimatedMinutesWatched,averageViewDuration",dimensions="day,creatorContentType",sort="day"))
    if types:
        for r in types:
            r["creatorContentType"]=str(r.get("creatorContentType","")).upper()
        print("Content type categories:", sorted({r["creatorContentType"] for r in types}))
    vod = [r for r in (types or []) if r["creatorContentType"] in ("VIDEOONDEMAND","VIDEO_ON_DEMAND")]
    shorts = [r for r in (types or []) if r["creatorContentType"]=="SHORTS"]
    def total(days,key,rows):
        return sum(r[key] for r in rows if date.fromisoformat(r["day"])>=last-timedelta(days=days-1))
    if vod:
        v7=total(7,"views",vod)
        avg=total(7,"estimatedMinutesWatched",vod)*60/v7 if v7 else None
        dates={r["day"] for r in vod}
        def watch(days):
            return hrs(total(days,"estimatedMinutesWatched",vod)) if any(date.fromisoformat(d)>=last-timedelta(days=days-1) for d in dates) else "N/A"
        field("LONG-FORM WATCH TIME",f"Latest day: **{watch(1)}**\n7 days: **{watch(7)}**  ·  28 days: **{watch(28)}**\nAvg view duration (7d): **{dur(avg) if avg is not None else 'N/A'}**")
        vals=[sum(r["estimatedMinutesWatched"] for r in vod if r["day"]==str(last-timedelta(days=i))) if str(last-timedelta(days=i)) in dates else None for i in range(6,-1,-1)]
        peak=max([v for v in vals if v is not None]+[1])
        bars="▁▂▃▄▅▆▇█"
        field("7-DAY WATCH TREND","".join("·" if v is None else bars[min(7,int(v/peak*7))] for v in vals)+"\n"+"  /  ".join("—" if v is None else f"{v/60:.1f}" for v in vals)+" h")
    else:
        field("LONG-FORM WATCH TIME","Not available from content-type report; no zero estimate assumed.")
    if shorts and any(r["day"]==str(last) for r in shorts):
        field("SHORTS VIEWS",f"**{fmt(total(1,'views',shorts))}** latest day",True)
    lifetime_start = max(date.fromisoformat(ch["snippet"]["publishedAt"][:10]), date(2005, 2, 14))
    lifetime = optional("Lifetime content watch time",lambda:report(lifetime_start,last,"estimatedMinutesWatched",dimensions="creatorContentType"))
    lifetime_vod = [r for r in (lifetime or []) if str(r.get("creatorContentType","")).upper() in ("VIDEOONDEMAND","VIDEO_ON_DEMAND")]
    field("LIFETIME LONG-FORM WATCH TIME",f"**{hrs(sum(r['estimatedMinutesWatched'] for r in lifetime_vod))}**" if lifetime_vod else "Unavailable")
    top=optional("Top videos",lambda:report(last-timedelta(days=6),last,"views,estimatedMinutesWatched",dimensions="video",filters="creatorContentType==VIDEOONDEMAND",sort="-estimatedMinutesWatched",maxResults=3))
    if top is not None:
        top=top[:3]
        ids=[r["video"] for r in top]
        names=optional("Video titles",lambda:data("videos",part="snippet",id=",".join(ids)).get("items",[])) if ids else []
        titles={v["id"]:v["snippet"]["title"] for v in (names or [])}
        field("TOP LONG-FORM VIDEOS · 7D","\n".join(f"{i+1}. [{clean(titles.get(r['video'],r['video']))}](https://www.youtube.com/watch?v={r['video']}) — {hrs(r['estimatedMinutesWatched'])}, {fmt(r['views'])} views" for i,r in enumerate(top)) or "No videos in returned ranking")
    else:
        field("TOP LONG-FORM VIDEOS · 7D","Unavailable")
    traffic=optional("Traffic sources",lambda:report(last-timedelta(days=6),last,"views",dimensions="insightTrafficSourceType",sort="-views"))
    if traffic:
        labels={"YT_SEARCH":"YouTube Search","RELATED_VIDEO":"Suggested videos","EXT_URL":"External links","NO_LINK_OTHER":"Direct / unknown","YT_OTHER_PAGE":"Other YouTube pages","YT_CHANNEL":"Channel pages","SUBSCRIBER":"Browse / subscriptions","SHORTS":"Shorts"}
        denominator=sum(r["views"] for r in traffic)
        field("TRAFFIC SOURCES · 7D","\n".join(f"{labels.get(r['insightTrafficSourceType'],r['insightTrafficSourceType'].replace('_',' ').title())}  **{r['views']/denominator:.0%}**" for r in traffic[:5]) if denominator else "No views")
    by_name = {f["name"]: f for f in fields}
    def item(name, value, inline=False):
        return {"name":name,"value":value,"inline":inline}
    def growth(days):
        rows=[r for r in daily if date.fromisoformat(r["day"])>=last-timedelta(days=days-1)]
        if len({r["day"] for r in rows}) != days:
            return "N/A"
        return f"{sum(r['subscribersGained']-r['subscribersLost'] for r in rows):+,}"
    momentum = ""
    if len(daily)>1 and daily[-2]["day"]==str(last-timedelta(days=1)) and daily[-2]["views"]:
        momentum = f"\n{(recent['views']/daily[-2]['views']-1)*100:+.1f}% vs prior day"
    overview = [
        item("Subscribers",f"**{fmt(int(subs)) if subs is not None else 'N/A'}**\n{change:+,} latest day",True),
        item("Daily views",f"**{fmt(recent['views'])}**"+momentum,True),
        item("Net subscriber growth",f"7 days: **{growth(7)}**  ·  28 days: **{growth(28)}**"),
        item("Channel totals",f"**{fmt(int(stats['viewCount']))}** lifetime views\n**{hrs(recent['estimatedMinutesWatched'])}** daily watch time · **{fmt(recent['comments'])}** comments")
    ]
    content = [item("Lifetime watch hours",by_name["LIFETIME LONG-FORM WATCH TIME"]["value"])]
    if vod:
        for days,name in [(1,"Daily"),(7,"7 days"),(28,"28 days")]:
            content.append(item(name,f"**{watch(days)}**",True))
        content.append(item("Average view duration · 7D",f"**{dur(avg) if avg is not None else 'N/A'}**",True))
        content.append(item("Daily long-form views",f"**{fmt(total(1,'views',vod))}**" if str(last) in dates else "N/A",True))
        content.append(item("Daily watch hours · last 7 days","  ·  ".join("—" if v is None else f"{v/60:.1f}" for v in vals)))
    else:
        content.append(item("Watch time","Unavailable from content-type report"))
    if top:
        content.append(by_name["TOP LONG-FORM VIDEOS · 7D"])
    else:
        content.append(item("Top videos · 7D","Unavailable" if top is None else "No ranked videos returned"))
    shorts_fields=[]
    if shorts and any(r["day"]==str(last) for r in shorts):
        sv=total(1,"views",shorts)
        shorts_fields=[item("Daily views",f"**{fmt(sv)}**",True),item("Share of daily views",f"**{sv/recent['views']:.1%}**" if recent["views"] else "N/A",True)]
    else:
        shorts_fields=[item("Daily views","Unavailable")]
    discovery=[]
    if traffic and denominator:
        for row in traffic[:5]:
            share=row["views"]/denominator
            label=labels.get(row["insightTrafficSourceType"],row["insightTrafficSourceType"].replace("_"," ").title())
            discovery.append(item(label,f"**{share:.1%}**",True))
    else:
        discovery=[item("Traffic sources","Unavailable")]
    embeds = [
        {"title":ch["snippet"]["title"]+" | Morning Brief","color":0xED4245,"description":last.strftime("%A, %B %d, %Y")+" · Latest available analytics","fields":overview},
        {"title":"Long-Form Performance","color":0x5795DC,"fields":content,"footer":{"text":"Regular-video analytics; excludes Shorts/live. Not eligibility watch hours."}},
        {"title":"Shorts Performance","color":0xA78BFA,"fields":shorts_fields},
        {"title":"Audience & Discovery · 7D","color":0x45AE80,"fields":discovery,"description":"[Open YouTube Studio](https://studio.youtube.com/)","footer":{"text":"Echo · Pacific reporting dates · Subscriber total rounded"}}
    ]
    hook=os.environ["YOUTUBE_ACTIVITY_DISCORD_WEBHOOK_URL"]
    try:
        r=requests.post(hook,params={"wait":"true"},json={"allowed_mentions":{"parse":[]},"embeds":embeds},timeout=30)
        if not r.ok or not r.json().get("id"):
            raise RuntimeError("Discord report rejected")
    except Exception:
        raise RuntimeError("Discord report delivery failed") from None
    confirmed()
    print("Morning brief delivered")
if __name__=="__main__":
    main()
