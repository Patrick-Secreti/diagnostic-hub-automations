import unittest
from datetime import datetime, timezone
from monitor import Notice, server_notice, server_only

NOW = datetime(2026,12,2,21,0,tzinfo=timezone.utc)
class ServerFilterTests(unittest.TestCase):
    def test_historical_honda_library(self):
        n = Notice("Honda","Known issue","J2534 Error 57","Unable to start programming","https://techinfo.honda.com/rjanisis/pubs/web/resource_Tools_KnownIssues.htm",observed="2026-12-02")
        self.assertFalse(server_notice(n,NOW))
    def test_nonserver_software(self):
        n = Notice("Honda","Known issue","Unable to print graphs","HDS cannot print graphs","https://techinfo.honda.com/")
        self.assertFalse(server_notice(n,NOW))
    def test_expired_jlr(self):
        n = Notice("JLR","Known issue","GCM System Update","GCM will be unavailable between 11:00am - 12:00pm (UK Time) on Wednesday 2nd December 2026.","https://example.org",identifier="topix:gcm",active=True)
        self.assertFalse(server_notice(n,NOW))
    def test_current_sota(self):
        n = Notice("JLR","Known issue","SOTA notice","We are currently experiencing issues with the SOTA servers.","https://example.org",identifier="topix:sota",active=True)
        self.assertTrue(server_notice(n,NOW))
    def test_email(self):
        n = Notice("Honda","Service alert","Subscription purchasing issue","HDS sales temporarily suspended","https://techinfo.honda.com/",evidence="NASTF Email Notice")
        self.assertTrue(server_notice(n,NOW))
    def test_history_pruning(self):
        from dataclasses import asdict
        n = Notice("JLR","Known issue","SRO issue","SRO displays no text","https://example.org",identifier="topix:sro",active=True)
        state = {"incident_history":{n.key:asdict(n)}}
        self.assertEqual(server_only([n],state,NOW),[])
        self.assertEqual(state["incident_history"],{})
