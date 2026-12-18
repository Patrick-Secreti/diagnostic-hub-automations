# Content and source compliance policy

Owner: The Diagnostic Hub project maintainer. Adopted December 3, 2026. US-oriented operational standard, not a legal opinion or a certification of compliance.

## Publishing standard

Report independently verified facts in original language. Attribute each external report, link to the original and distinguish publication date, observation date, and current verified status. Do not treat public accessibility, RSS availability, search indexing, robots.txt or attribution as a license. Copyright and contractual/API restrictions are separate. No fixed excerpt length guarantees fair use.

- OEM monitor: publish service name, factual status, dates, affected functions and source link; never publish manual pages, copied notice bodies, proprietary workarounds or raw emails. Distinguish official status from technician reports; failed collection does not establish outage or recovery.
- Automotive news: source link, short identifying headline and original topic classification; no copied article excerpts, photographs, full articles or paywall circumvention. Original factual summaries may be introduced after verification and source review.
- ASE practice: original questions only; no actual exam items, recalled questions, copied study guides or official branding implying endorsement. Keep unofficial-practice disclaimer, independent technical review for live generation, and truthful reserve-question labeling.
- Diagnostic challenge: original simulated scenarios; no copied case studies or unverified vehicle-specific specifications. Clearly label simulated cases.
- YouTube notifications: link to original activity; do not reproduce viewer comments or subscriber names. Keep notifications and authorized analytics private to the owner or expressly approved agents; review Google API storage, deletion, privacy, attribution and derived-data requirements separately.
- Earnings calendar: paused by default; do not enable Finnhub distribution until written permission covers intended audience, data, channel and commercial use.
- Real-world cases and waveforms: publish only material the project has rights to use, including employer/customer permission where necessary. Remove VINs, plates, names, addresses, credentials, security codes and other identifying details. No OEM diagrams, service-manual screenshots, third-party scan reports or photos without appropriate rights. Document test conditions and distinguish observations from conclusions.

## Source acceptance and change control

For each source record the exact URL and access method, terms URL and review date, permission evidence, permitted storage, display and commercial scope, attribution, limits, reviewer and next review date. Statuses: approved (documented scope), provisional (currently enabled, permission not verified), paused (no automated collection), or manual/link-only (no automated collection). Existing provisional sources are not certified or approved; prioritize their review, and suspend where restrictions conflict or permission is needed. New automated sources require review before activation. Review again before monetization, scope changes, or changed terms, and at least quarterly.

Respect applicable robots directives and API limits; never bypass authentication, paywalls, CAPTCHA, access denial or rate limits. Use authorized APIs or licensed feeds where available. Store minimum factual metadata and deduplication hashes, not source prose. Public repository branches, run logs and artifacts are publication surfaces too. Do not upload raw source text or private data to public state. Existing OEM state snapshots and queued deliveries require separate remediation; this document does not change code or purge history.

## Source register — configuration snapshot

The table below records current configuration, not a grant of permission. No blanket approval of enabled OEM sources is asserted. The exact endpoints in sources.json are authoritative for direct collectors.

| Source | Endpoint / method | Status | Evidence / reason |
| --- | --- | --- | --- |
| Motorcraft Service | [html](https://www.motorcraftservice.com/) | Enabled — permission review open | No written permission recorded |
| Motorcraft software | [html](https://www.motorcraftservice.com/FreeResources/Software) | Enabled — permission review open | No written permission recorded |
| ACDelco TDS | [html](https://www.acdelcotds.com/) | Enabled — permission review open | No written permission recorded |
| GM TechLink | [html](https://gm-techlink.com/) | Enabled — permission review open | No written permission recorded |
| TechAuthority | [html](https://www.techauthority.com/) | Enabled — permission review open | No written permission recorded |
| wiTECH aftermarket knowledge base | [html](https://kb.fcawitech.com/) | Enabled — permission review open | No written permission recorded |
| wiTECH news | [html](https://kb.fcawitech.com/news.php) | Enabled — permission review open | No written permission recorded |
| wiTECH official service status | [statuspage](https://fcawitech.statuspage.io/api/v2/summary.json) | Enabled — permission review open | No written permission recorded |
| wiTECH incidents | [incidents](https://fcawitech.statuspage.io/api/v2/incidents.json) | Enabled — permission review open | No written permission recorded |
| wiTECH upcoming maintenance | [scheduled_maintenances](https://fcawitech.statuspage.io/api/v2/scheduled-maintenances/upcoming.json) | Enabled — permission review open | No written permission recorded |
| wiTECH maintenance history | [scheduled_maintenances](https://fcawitech.statuspage.io/api/v2/scheduled-maintenances.json) | Enabled — permission review open | No written permission recorded |
| Honda ServiceExpress | [html](https://techinfo.honda.com/rjanisis/logon.aspx) | Enabled — permission review open | No written permission recorded |
| Honda J2534 information | [portal](https://techinfo.honda.com/rjanisis/pubs/web/RJAAI001_J2534.htm) | Enabled — permission review open | No written permission recorded |
| Toyota TIS | [html](https://techinfo.toyota.com/) | Paused | Paused pending automated access and redistribution permission review. |
| Nissan TechInfo | [portal](https://www.nissan-techinfo.com/) | Enabled — permission review open | No written permission recorded |
| Hyundai TechInfo | [html](https://www.hyundaitechinfo.com/) | Enabled — permission review open | No written permission recorded |
| Kia Global Information System | [html](https://kiatechinfo.snapon.com/) | Enabled — permission review open | No written permission recorded |
| BMW Technical Information | [html](https://bmwtechinfo.bmwgroup.com/) | Enabled — permission review open | No written permission recorded |
| StarTekInfo | [html](https://www.startekinfo.com/) | Enabled — permission review open | No written permission recorded |
| VW erWin newsletter | [html](https://vw-us.erwin-store.com/erwin/showNewsletter.do) | Enabled — permission review open | No written permission recorded |
| VW erWin diagnostics | [html](https://vw-us.erwin-store.com/erwin/showCheckRequirements.do) | Enabled — permission review open | No written permission recorded |
| Audi erWin newsletter | [html](https://audi-us.erwin-store.com/erwin/showNewsletter.do) | Enabled — permission review open | No written permission recorded |
| Audi erWin diagnostics | [html](https://audi-us.erwin-store.com/erwin/showCheckRequirements.do) | Enabled — permission review open | No written permission recorded |
| Subaru STIS | [html](https://techinfo.subaru.com/stis/) | Enabled — permission review open | No written permission recorded |
| Mazda Service Info | [html](https://www.mazdaserviceinfo.com/) | Enabled — permission review open | No written permission recorded |
| Mazda IDS releases | [html](https://www.mazdaserviceinfo.com/ids-software) | Enabled — permission review open | No written permission recorded |
| Mazda MDARS | [html](https://www.mazdaserviceinfo.com/mdars-software) | Enabled — permission review open | No written permission recorded |
| Volvo VIDA | [portal](https://www.volvotechinfo.com/vida) | Enabled — permission review open | No written permission recorded |
| JLR TOPIx | [topix](https://topix.landrover.jlrext.com/topix/systemstatus/index) | Enabled — permission review open | No written permission recorded |
| Ford FDRS support | [html](https://www.motorcraftservice.com/Diagnostic/HelmSupport?categoryId=244&channelId=31&country=USA&language=EN-US) | Enabled — permission review open | No written permission recorded |
| Honda / Acura TechInfo | [html](https://techinfo.honda.com/) | Enabled — permission review open | No written permission recorded |
| GM TechLink RSS | [rss](https://gm-techlink.com/?feed=rss2) | Enabled — permission review open | No written permission recorded |
| Mazda PCM reflashing releases | [html](https://www.mazdaserviceinfo.com/pcm-reflashing) | Enabled — permission review open | No written permission recorded |
| Volkswagen erWin | [html](https://vw-us.erwin-store.com/) | Enabled — permission review open | No written permission recorded |
| Audi erWin | [html](https://audi-us.erwin-store.com/) | Enabled — permission review open | No written permission recorded |
| Volvo Tech Info | [html](https://www.volvotechinfo.com/) | Enabled — permission review open | No written permission recorded |
| Mitsubishi Tech Info public landing page | [html](https://mitsubishitechinfo.com/epacarb/home.jsp) | Paused | No written permission recorded |
| Mitsubishi diagnostic and ECU programming tools | [html](https://mitsubishitechinfo.com/epacarb/specialtools.jsp) | Paused | No written permission recorded |
| Ross-Tech Forum public RSS | [community](https://forums.ross-tech.com/index.php?forums/-/index.rss) | Enabled — permission review open | No written permission recorded |
| FORScan Forum public Atom | [community](https://forum.forscan.org/app.php/feed) | Enabled — permission review open | No written permission recorded |
| Diagnostic Network public discussions candidate | [community](https://diag.net/discussions) | Paused | Terms prohibit automated access and systematic retrieval without written permission. |
| Honda / Acura known tool issues | [portal](https://techinfo.honda.com/rjanisis/pubs/web/resource_Tools_KnownIssues.htm) | Enabled — permission review open | No written permission recorded |
| Honda / Acura public service notices | [portal](https://techinfo.honda.com/rjanisis/RJAAI001_logon_content.asp) | Enabled — permission review open | No written permission recorded |
| wiTECH unresolved incidents | [incidents](https://fcawitech.statuspage.io/api/v2/incidents/unresolved.json) | Enabled — permission review open | No written permission recorded |
| wiTECH aftermarket release notes | [html](https://kb.fcawitech.com/category/witech-2-0-public-articles-aftermarket/release-notes/345/) | Enabled — permission review open | No written permission recorded |
| Diagnostic Network Programming public Atom API | [community](https://diag.net/api/v1/messages?o=atom&to=23) | Enabled — permission review open | [Reference](https://docs.diag.net/#get-messages); scope not established |
| Repairer Driven News public RSS | [industry](https://www.repairerdrivennews.com/feed/) | Paused | Paused pending automated access and redistribution permission review. |
| iATN forums candidate | [community](https://www.iatn.net/forums) | Paused | Terms restrict automated retrieval for persistent storage or offsite reading. |
| Vehicle Service Pros candidate | [industry](https://www.vehicleservicepros.com/) | Paused | Publisher terms restrict automated access and collection. |
| AftermarketNews Service and Repair candidate | [industry](https://www.aftermarketnews.com/category/service-and-repair/) | Paused | Category was readable but the RSS feed and published terms returned HTTP 403. |
| GIT North America support | [html](https://support.gitauto.com/hc/en-us/categories/360004845154-Authorized-Service-Center) | Enabled — permission review open | No written permission recorded |
| Porsche PCSS / TSI | [html](https://pcss-tsi.porsche.com/landing/static/US/start) | Enabled — permission review open | No written permission recorded |
| XENTRY public portal | [html](https://xentry.mercedes-benz.com/) | Enabled — permission review open | No written permission recorded |

Additional collection paths:

| Source / category | Status | Notes |
| --- | --- | --- |
| News search allowlist and OEM supplemental research | Provisional | See automotive_news.py and research.py; every domain requires separate review, including NASTF, Auto Care Association, OEM newsrooms, tool vendors, government sites and DysruptionHub. Federal government-authored content may be public domain; third-party material is not automatically so. |
| Motor, AutoServiceWorld, AutoBody News, BodyShop Business, Ratchet+Wrench, AftermarketNews, Vehicle Service Pros, Repairer Driven News | Paused | Conservative restriction pending individual terms/permission review; not a finding that every publisher prohibits use. |
| NASTF / wiTECH private email alerts | Provisional, factual templates only | Review sender confidentiality and permitted use; never forward original email. |
| YouTube Data / Analytics APIs | Provisional, private owner use only | Verify destination permissions and full developer-policy compliance. |
| Finnhub earnings API | Paused | Written approval required under project policy; script guard is not a license. |
| Project-created educational material | Approved editorial category | Originality, accuracy and third-party rights still checked per item. |

## News source expansion — reviewed December 17, 2026

Automotive News adds targeted search discovery (not bulk collection) for tooling and workshop releases, battery diagnostics/EV service and safety, technical training, certifications, and repair-relevant OEM announcements. Existing provisional tool and training domains remain provisional; expanded queries are subject to the same original-page verification and robots rules. The original-publisher restrictions remain enabled. Discord displays only short identifying titles, original topic labels, publication dates, source attribution and links; no images, manuals, exam items, copied article prose, or marketing copy. State stores URL/title hashes and delivery dates. Automation uses the existing bounded public request route, with no authentication or access bypass, at most four article verification requests per hostname per run and at most 48 total. The five-post daily cap and 14-day age limit are unchanged.

| Source / discovery scope | Terms and evidence reviewed | Status and limits |
| --- | --- | --- |
| [MAHLE newsroom press releases](https://newsroom.mahle.com/press/en/press-releases/) | [Terms of use](https://newsroom.mahle.com/press/en/terms-of-use/) expressly allow press material for editorial presentation on social media / editorial reporting | Provisional — use only public English press-release articles for factual link-based editorial coverage, never reuse source prose or media; automated access scope not expressly granted, obey robots and no bypass. |
| [U.S. Department of Energy news](https://www.energy.gov/) | [Web policies](https://www.energy.gov/web-policies) allow distribution of government-authored public-domain information with attribution; third-party material excluded | Reviewed — government-authored public announcements only, EV servicing, training, and diagnostics; original link and minimal metadata only. |
| [National Transportation Safety Board news](https://www.ntsb.gov/news/press-releases/Pages/default.aspx) | [Website policies](https://www.ntsb.gov/about/policies/pages/policies.aspx) identify government-authored text as public domain, with third-party exceptions | Reviewed — public safety announcements relevant to automotive service and EV systems only, no third-party material, imagery or accident sensationalism. |
| [U.S. Department of Labor news](https://www.dol.gov/newsroom) | [Public domain notice](https://beta.dol.gov/about/notices/website-content-and-publication-practices/public-domain-copyright-trademarks-patents) allows public-domain government materials with no endorsement implication | Reviewed — automotive technician training and apprenticeship announcements only; no third-party material or logos. |
| [Pico Automotive](https://www.picoauto.com/library/), [TEXA](https://www.texa.com/news/), [Midtronics](https://www.midtronics.com/blog/category/press-releases/), [Hunter](https://www.hunter.com/media-center/), [Autel US](https://autel.us/) | [Pico copyright notice](https://www.picoauto.com/about/legal-information), [TEXA legal info](https://www.texa.com/legal-info/), [Midtronics terms](https://www.midtronics.com/terms-and-conditions/), [Hunter terms](https://www.hunter.com/terms-of-use), [Autel US terms](https://autel.us/terms-conditions/) | Manual/link-only — restrictive or unclear automated/commercial reuse scope; no new automatic collection from these hosts until scope review/permission. |

Reviewer: Diagnostic Hub automation maintenance, December 17, 2026. Next review by March 17, 2027 or earlier if terms or destination scope change. These are limited editorial source reviews, not a blanket legal clearance or commercial license.

## Complaint and correction procedure

Maintain a private contact route for rights holders through the server administrators. On a credible complaint, promptly pause the affected source or post, preserve minimal private evidence, review rights and scope, remove or correct content where appropriate, and document the decision. Escalate disputed claims or commercial licensing questions to counsel. Never promise zero claims or assert fair use automatically. Review historical Discord posts, public state branches and queued deliveries separately; deletion from current files does not erase Git history.

## Release checklist

Before releasing a new automation: verify source rights and destination permissions; review generated payload and persistent state; test in non-publishing mode; confirm attribution and date semantics; test duplicates, failure and access-denial behavior; check cost and rollback. Record results. Workflow success proves execution, not rights clearance.

## References

- US Copyright Office: https://www.copyright.gov/help/faq/faq-protect.html
- US Copyright Office, statutory provisions: https://www.copyright.gov/title17/92chap1.html
- YouTube API developer policies: https://developers.google.com/youtube/terms/developer-policies
- YouTube compliance guide: https://developers.google.com/youtube/terms/developer-policies-guide
- Finnhub terms (verify applicable plan and written agreement): https://finnhub.io/terms-of-service
- Repository controls: [sources](../sources.json), [monitor](../monitor.py), [news](../automotive_news.py), [research](../research.py), [operations](OPERATIONS.md).
