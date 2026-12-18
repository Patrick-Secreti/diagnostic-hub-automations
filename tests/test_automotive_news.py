import unittest
from datetime import date
import automotive_news as news

class NewsTests(unittest.TestCase):
    def item(self, **changes):
        return dict({"title":"NASTF changes key programming requirements",
                     "url":"https://nastf.org/news/requirements",
                     "published":"2026-11-24", "summary":"New security credential rules.",
                     "why":"Check credential requirements before programming.",
                     "source_type":"AI web search / cited"}, **changes)

    def test_filter_dates_and_domains(self):
        today=date(2026,11,24)
        self.assertTrue(news.eligible(self.item(), today))
        for changes in ({"published":"2026-11-01"}, {"published":"2026-11-25"},
                        {"url":"https://nastf.org.example.com/news"},
                        {"title":"New car sales figures", "summary":"Sales rose"},
                        {"url":"https://nastf.org/"}):
            self.assertFalse(news.eligible(self.item(**changes), today))

    def test_deduplication(self):
        today=date(2026,11,24)
        first=self.item()
        duplicate=self.item(url=first["url"]+"?utm_source=foo")
        self.assertEqual(len(news.select([first, duplicate], {}, today)), 1)
        self.assertEqual(news.select([first], {news.canonical(first["url"]):today.isoformat()}, today), [])

    def test_discord_mentions_disabled(self):
        self.assertEqual(news.message(self.item())["allowed_mentions"], {"parse":[]})

    def test_homepage_notice_and_link(self):
        today = date(2026,11,24)
        page = news.BeautifulSoup("""<div class="announcement-banner">
        <h2>New J2534 diagnostic software release</h2>
        <p>The updated programming software is now available for independent repairers.</p>
        <a href="/news/j2534-release">Read the diagnostic software release notes</a>
        </div>""", "html.parser")
        items, leads = news.homepage_findings(page, "https://nastf.org/", today)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["date_label"], "Observed (publication unknown)")
        self.assertTrue(any(x["url"] == "https://nastf.org/news/j2534-release" for x in leads))
        self.assertEqual(news.select(items, {news.item_key(items[0]):today.isoformat()}, today), [])

    def test_homepage_outage_stays_in_oem_channel(self):
        page = news.BeautifulSoup('<div class="alert">CONSULT diagnostic services have been restored after the outage.</div>', "html.parser")
        items, _ = news.homepage_findings(page, "https://www.nissan-techinfo.com/", date(2026,11,24))
        self.assertEqual(items, [])

    def test_full_article_relevance(self):
        today = date(2026,11,24)
        item = self.item(title="Manufacturer announces new requirements",
                         summary="Changes take effect this month.",
                         relevance_text="The requirements apply to module programming.")
        self.assertTrue(news.eligible(item,today))

    def test_official_technical_update(self):
        today = date(2026,11,24)
        item = self.item(title="Mazda — Version 145.01 now available",
                         summary="Install the latest version.",
                         official_technical=True)
        self.assertTrue(news.eligible(item,today))
        self.assertEqual(news.rejection(dict(item,published="2026-10-01"),today),"older than 14 days")

    def test_remaining_daily_limit(self):
        today = date(2026,11,24)
        items = [self.item(), self.item(title="ADAS calibration update",
                                       url="https://nastf.org/news/calibration")]
        self.assertEqual(len(news.select(items,{},today,limit=1)),1)
        self.assertEqual(news.select(items,{},today,limit=0),[])

    def test_relevant_industry_updates(self):
        today = date(2026,12,2)
        for title in (
            "ASE now offers Flex Test for remote certifications, recertifications",
            "NHTSA pushes back new-car AEB requirement by 2 years",
            "Hyundai warns against aftermarket, recycled parts in collision repairs",
            "NexDrive partners with VoltScore on EV battery health reporting",
        ):
            item = self.item(title=title, published="2026-12-01", summary="")
            self.assertTrue(news.eligible(item,today),title)
        self.assertFalse(news.eligible(self.item(title="Auto finance advice",summary="",published="2026-12-01"),today))

    def test_skip_non_article_search_and_session_urls(self):
        for url in (
            "https://kb.fcawitech.com/search.php?keywords=flash",
            "https://launchtechusa.com/category/news-announcements/",
            "https://techinfo.toyota.com/portal/ti%3BTISESSIONID%3Dexample",
            "https://techinfo.toyota.com/portal?sessionid=example",
        ):
            self.assertFalse(news.article_lead(url),url)
        self.assertTrue(news.article_lead("https://kb.fcawitech.com/article/flash-programming-123.html"))

    def test_server_alerts_stay_out_of_news(self):
        today = date(2026,12,2)
        for title in ("Honda website down", "FDRS scheduled maintenance", "SPS2 services have been restored"):
            self.assertEqual(news.rejection(self.item(title=title,published="2026-12-02"),today),"outage channel only")

    def test_expanded_source_queries_and_restrictions(self):
        all_hosts = {host for query in news.GROUPS for host in news.search_domains(query)}
        for host in ("newsroom.mahle.com", "energy.gov", "ntsb.gov", "dol.gov", "ase.com", "autel.com", "snapon.com"):
            self.assertIn(host, all_hosts)
        self.assertTrue(news.article_lead("https://newsroom.mahle.com/press/en/press-releases/battery-tester"))
        self.assertFalse(news.allowed("https://newsroom.mahle.com/press/en/media-images/"))
        self.assertFalse(news.allowed("https://www.repairerdrivennews.com/news/article"))
        self.assertFalse(news.allowed("https://picoauto.com/library/product-news/article"))
        self.assertEqual(news.search_domains("(site:ase.com OR site:techinfo.toyota.com) -site:support.nastf.org"), ["ase.com"])

    def test_expanded_technical_topics(self):
        today = date(2026, 12, 17)
        for title in (
            "New automotive oscilloscope with waveform analysis",
            "DoIP and CAN FD tool coverage expanded",
            "New insulation resistance tester for hybrid technicians",
            "Electric vehicle technician training program announced",
            "Traction battery testing course now available",
            "New automotive technician apprenticeship program",
            "MAHLE introduces new A/C service equipment",
        ):
            self.assertTrue(news.eligible(self.item(title=title, published="2026-12-16", summary=""), today), title)
        self.assertFalse(news.eligible(self.item(title="Electric vehicle sales rise", published="2026-12-16", summary=""), today))
        self.assertFalse(news.eligible(self.item(title="Battery production plant to expand", published="2026-12-16", summary="battery testing"), today))
        self.assertFalse(news.eligible(self.item(title="New insulation tester", published="2026-11-20", summary=""), today))
        self.assertEqual(news.select([self.item(title="EV battery testing", published="2026-12-16", summary="")],
                                     {news.canonical(self.item()["url"]): "2026-12-16"}, today), [])
