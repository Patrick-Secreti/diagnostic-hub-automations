"""Convert private OEM email exports into narrowly scoped public-safe facts.

Never emit raw bodies, subjects, Gmail IDs, personal links or email addresses.
Only fixed manufacturer/service labels and allowlisted factual templates can
enter the public delivery history. Unknown messages require private review.
"""
import json
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

BRANDS = [
    (r"hyundai|genesis", "Hyundai / Genesis", "TechInfo", "https://www.hyundaitechinfo.com/"),
    (r"\bhonda\b|\bacura\b|\bhds\b", "Honda", "HDS / subscription purchasing", "https://techinfo.honda.com/"),
    (r"\btoyota\b|\blexus\b", "Toyota", "TIS / subscription purchasing", "https://techinfo.toyota.com/"),
    (r"\bnissan\b|\binfiniti\b|consult", "Nissan", "CONSULT-III Plus", "https://www.nissan-techinfo.com/"),
    (r"\bford\b|fdrs|motorcraft", "Ford", "FDRS / Motorcraft", "https://www.motorcraftservice.com/"),
    (r"\bgm\b|acdelco|sps2?|techline", "GM", "SPS2 / Techline Connect", "https://www.acdelcotds.com/"),
    (r"witech|stellantis|mopar", "Chrysler / Stellantis", "wiTECH", "https://fcawitech.statuspage.io/"),
    (r"\bbmw\b|\bmini\b|\bista\b", "BMW", "ISTA / TechInfo", "https://bmwtechinfo.bmwgroup.com/"),
    (r"mercedes|xentry", "Mercedes-Benz", "XENTRY", "https://xentry.mercedes-benz.com/"),
    (r"volkswagen|\baudi\b|\bodis\b", "Volkswagen / Audi", "ODIS / erWin", "https://vw-us.erwin-store.com/"),
    (r"\bkia\b", "Kia", "KDS / TechInfo", "https://kiatechinfo.snapon.com/"),
    (r"subaru|\bssm[45]\b", "Subaru", "SSM / STIS", "https://techinfo.subaru.com/stis/"),
    (r"mazda|mdars", "Mazda", "MDARS / Service Info", "https://www.mazdaserviceinfo.com/"),
    (r"volvo|\bvida\b", "Volvo", "VIDA", "https://www.volvotechinfo.com/"),
    (r"jaguar|land rover|topix", "JLR", "TOPIx", "https://topix.landrover.jlrext.com/topix/systemstatus/index"),
    (r"porsche|pcss", "Porsche", "PCSS / TSI", "https://pcss-tsi.porsche.com/landing/static/US/start"),
]


def read_export(path, now=None):
    now = now or datetime.now(timezone.utc)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    updated = datetime.fromisoformat(data["updated"].replace("Z", "+00:00"))
    if not timedelta(minutes=-5) <= now - updated <= timedelta(hours=1):
        raise ValueError("stale email export")
    if not isinstance(data["alerts"], list) or len(data["alerts"]) > 1000:
        raise ValueError("invalid email export")
    return data["alerts"]


def classify(entry, *, witech_fallback=False):
    if not isinstance(entry, dict) or entry.get("source") not in {"NASTF", "wiTECH"}:
        return None
    subject = str(entry.get("subject", ""))[:500]
    body = str(entry.get("body", ""))[:6000]
    if re.search(r"confirm your subscription|newsletter|election|webinar", subject, re.I):
        return None
    match = next((b for b in BRANDS if re.search(b[0], subject, re.I)), None)
    if entry["source"] == "wiTECH":
        # Only use email if direct status retrieval was unsuccessful.
        if not witech_fallback or not re.search(r"fcawitech", subject, re.I):
            return None
        if not re.search(r"outage|incident|maintenance|disruption|resolved|degraded|investigating|identified", subject, re.I):
            return None
        match = next(b for b in BRANDS if b[1] == "Chrysler / Stellantis")
    if not match:
        return None
    _, oem, service, url = match
    body = re.split(r"Please note, you are receiving|\[Unsubscribe\]", body, maxsplit=1, flags=re.I)[0]
    text = subject + " " + body
    purchase = bool(re.search(r"purchas|payment|credit card|subscription sales|HDS sales", text, re.I))
    partial = bool(re.search(r"excluding|except for|partially restored|mostly operational", text, re.I))
    restored = bool(re.search(r"restored|back online|resolved|working again|now fixed|mostly operational|completed", subject, re.I))
    maintenance = bool(re.search(r"maintenance", subject, re.I))
    disruption = bool(re.search(r"outage|down\b|offline|issues?|unavailable|suspend|disruption|incident|degraded|investigating|identified", subject, re.I))
    if not (restored or maintenance or disruption):
        return None
    # A manufacturer identifies the portal, not the affected function.
    service = "Service scope not confirmed"
    if entry["source"] == "wiTECH":
        service = "wiTECH"
    elif oem == "Toyota" and re.search(r"\bista\b", text, re.I):
        service = "ISTA"
    elif oem == "Hyundai / Genesis" and re.search(r"\bkey\b", text, re.I) and re.search(r"\bpin\b", text, re.I):
        service = "Key / PIN code system"
    elif purchase:
        service = {"Toyota": "TIS / subscription purchasing", "Honda": "HDS / subscription purchasing"}.get(oem, "Subscription purchasing")
    elif oem == "Nissan" and re.search(r"consult", text, re.I):
        service = "CONSULT-III Plus"
    else:
        for token in ("FDRS", "Motorcraft", "SPS2", "Techline Connect", "ISTA", "XENTRY", "ODIS", "KDS", "SSM4", "SSM5", "MDARS", "VIDA", "TOPIx", "PCSS", "Techstream", "TIS", "HDS", "TechInfo"):
            if re.search(r"\b" + re.escape(token) + r"\b", subject, re.I):
                service = token
                break
    if oem == "Honda" and re.search(r"Honda Download Manager|\bHDM\b", text, re.I) and disruption and not restored:
        service = "Honda Download Manager / subscriptions"
        title = "Honda i-HDS download service disruption"
        description = "NASTF reported a disruption affecting Honda Download Manager."
        if re.search(r"cannot download or install", text, re.I):
            description += " New i-HDS downloads and installations are unavailable."
        if re.search(r"previously installed.{0,150}continue to work normally", text, re.I):
            description += " Existing i-HDS diagnostic and programming installations remain operational."
        if purchase and re.search(r"suspend", text, re.I):
            description += " Subscription sales are temporarily suspended."
            if re.search(r"\bVSP\b", text, re.I) and re.search(r"key code", text, re.I):
                description += " This includes i-HDS, VSP and key-code subscriptions."
        category, status = "Service alert", "reported"
    elif oem == "Toyota" and service == "ISTA" and re.search(r"reprogram", text, re.I) and re.search(r"\bsupra\b", text, re.I) and maintenance and not restored:
        service = "Supra ISTA reprogramming"
        title = "Supra reprogramming unavailable"
        description = "NASTF relayed Toyota's report that Supra ISTA reprogramming is unavailable during server maintenance."
        years = re.search(r"\b(20\d{2})\s*[-–—]\s*(20\d{2})\b", text)
        if years:
            description += f" Affected model years: {years[1]}–{years[2]}."
        if re.search(r"should remain operational for other diagnostic activities", text, re.I):
            description += " Other ISTA diagnostic functions are expected to remain available."
        eta = re.search(r"expected to be completed[^.]{0,150}?\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})\b", text, re.I)
        if eta and 1 <= int(eta[2]) <= 31:
            description += f" Expected restoration: {eta[1].title()} {int(eta[2])}."
        category, status = "Scheduled maintenance", "scheduled"
    elif oem == "Hyundai / Genesis" and service == "Key / PIN code system" and disruption and not restored:
        title = "Key / PIN code system outage"
        description = "NASTF reported that Hyundai's key and PIN code system is unavailable."
        if re.search(r"working on a resolution", text, re.I):
            description += " Hyundai is working to restore access."
        if not re.search(r"\b(?:ETA|estimated|expected|by|until)\b", body, re.I):
            description += " No restoration ETA was provided."
        category, status = "Service alert", "reported"
    elif oem == "Nissan" and restored and partial and re.search(r"\bQX30\b", text, re.I):
        title = "CONSULT services partially restored"
        description = "NASTF relayed Nissan's report that CONSULT III was mostly operational, excluding QX30."
        category, status = "Known issue", "partial restoration"
    elif restored and partial:
        title = "Partial service restoration reported"
        description = "NASTF reported partial restoration; some functions remain affected. Check the OEM portal for scope."
        category, status = "Known issue", "partial restoration"
    elif restored:
        title = "Subscription purchasing restored" if purchase else "Service restoration reported"
        description = "NASTF reported that purchasing was restored." if purchase else "NASTF reported restoration of the affected service."
        category, status = "Resolved outage", "resolved"
    elif maintenance:
        title = "Scheduled maintenance"
        description = "NASTF reported scheduled maintenance; service availability may be affected."
        if oem == "Hyundai / Genesis" and re.search(r"every Tuesday", text, re.I) and re.search(r"8\s*PM.{0,25}10\s*PM\s*PT", text, re.I):
            service = "TechInfo"
            description = "NASTF reported recurring Tuesday maintenance from 8–10 PM Pacific (11 PM–1 AM Eastern). TechInfo usability may be intermittent."
        category, status = "Scheduled maintenance", "scheduled"
    else:
        title = "Subscription purchasing issue" if purchase else "Service disruption reported"
        description = "NASTF reported a problem purchasing subscriptions." if purchase else "NASTF reported a disruption affecting the named OEM service."
        category, status = "Service alert", "reported"
        if oem == "Honda" and re.search(r"HDS sales have been temporarily suspended", text, re.I):
            description = "NASTF relayed Honda's report that HDS sales were temporarily suspended."
    if service == "Service scope not confirmed":
        description += " Specific affected functionality was not confirmed."
    if entry["source"] == "wiTECH":
        description = description.replace("NASTF", "wiTECH status email")
    try:
        stamp = datetime.fromisoformat(entry["date"].replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            raise ValueError("email timestamp requires timezone")
        published = stamp.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    except (ValueError, TypeError, KeyError, AttributeError):
        return None
    # Stable public-safe incident identifier. Do not persist Gmail message IDs.
    scope = "purchase" if purchase else ("honda-download-manager" if service == "Honda Download Manager / subscriptions" else service.lower().replace(" ", "-"))
    return dict(oem=oem, service=service, url=url, title=title, description=description,
                category=category, status=status, published=published,
                resolved=published if status == "resolved" else "",
                identifier=f"{entry['source']}:{oem}:{scope}:{published}:{status}",
                evidence="NASTF Email Notice" if entry["source"] == "NASTF" else "wiTECH Email Notice", critical=not maintenance)


def notices_from_export(path, notice_type, *, witech_fallback=False):
    entries = read_export(path)
    found = {}
    for entry in entries:
        result = classify(entry, witech_fallback=witech_fallback)
        if result:
            key = (result["oem"], result["service"], result["category"], result["status"])
            previous = found.get(key)
            if previous is None or result["published"] >= previous["published"]:
                found[key] = result
    # A newer restoration supersedes the corresponding older purchasing outage.
    for k, item in list(found.items()):
        if item["status"] != "reported":
            continue
        if any(other["oem"] == item["oem"] and other["service"] == item["service"]
               and other["status"] == "resolved" and other["published"] >= item["published"]
               and other["identifier"].split(":")[-3] == item["identifier"].split(":")[-3]
               for other in found.values()):
            del found[k]
    return [notice_type(**item) for item in found.values()]
