import json
import tempfile
import unittest
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
import email_notices
from monitor import Notice, changes, section_for, notice_field

def entry(subject, body="", source="NASTF", date="2026-12-02T15:00:00Z"):
    return {"id":"PRIVATE_GMAIL_ID", "subject":subject, "body":body, "source":source, "date":date}

class EmailNoticeTests(unittest.TestCase):
    def test_honda_safe_output(self):
        result = email_notices.classify(entry("Honda Website Purchasing Down", "HDS sales have been temporarily suspended. Private person private@example.com https://private.test/secret"))
        self.assertEqual(result["oem"], "Honda")
        self.assertEqual(result["status"], "reported")
        rendered = json.dumps(notice_field(Notice(**result), "New", None))
        self.assertNotIn("private", rendered.lower())
        self.assertNotIn("PRIVATE_GMAIL_ID", rendered)
        self.assertEqual(section_for(Notice(**result)), "OEM Service Alerts")
    def test_partial_restoration_not_full(self):
        result = email_notices.classify(entry("Nissan Consult III Back Online", "mostly operational, excluding the QX30"))
        self.assertEqual(result["status"], "partial restoration")
        self.assertIn("QX30", result["description"])
        self.assertFalse(result["resolved"])
    def test_recurring_maintenance(self):
        result = email_notices.classify(entry("Scheduled Hyundai and Genesis Maintenance", "between 8PM and 10PM PT (11 PM and 1AM ET) every Tuesday evening"))
        self.assertIn("Tuesday", result["description"])
    def test_witech_fallback(self):
        message = entry("[fcawitech status] Incident resolved", source="wiTECH")
        self.assertIsNone(email_notices.classify(message))
        self.assertEqual(email_notices.classify(message,witech_fallback=True)["status"],"resolved")
    def test_skip_nonincident(self):
        self.assertIsNone(email_notices.classify(entry("NASTF board election")))
        self.assertIsNone(email_notices.classify(entry("[fcawitech status] Confirm your subscription",source="wiTECH",)))
    def test_stale_and_superseded(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"data.json"
            now = datetime.now(timezone.utc)
            data = {"updated":now.isoformat(),"alerts":[
                entry("Toyota Techinfo Purchase Issues",date="2026-12-01T15:00:00Z"),
                entry("Toyota Techinfo's Payment Process Has Been Restored"),
            ]}
            path.write_text(json.dumps(data))
            notices = email_notices.notices_from_export(path,Notice)
            self.assertEqual(len(notices),1)
            self.assertEqual(notices[0].status,"resolved")
            data["updated"] = (now-timedelta(hours=2)).isoformat()
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                email_notices.read_export(path,now)

    def test_toyota_supra_scope(self):
        result = email_notices.classify(entry("Toyota Ista Server Maintenance",
            "Reprogramming activities on model year 2020-2026 Toyota Supra are unavailable. "
            "Toyota ISTA should remain operational for other diagnostic activities. "
            "The server maintenance is expected to be completed to support normal operation on Monday, December 14."))
        self.assertEqual(result["service"], "Supra ISTA reprogramming")
        for fact in ("2020–2026", "December 14", "other", "diagnostic"):
            self.assertIn(fact.lower(), result["description"].lower())
        self.assertNotIn("purchasing", result["service"])

    def test_hyundai_key_pin_scope(self):
        result = email_notices.classify(entry("Hyundai Key and PIN code System Outage",
            "The Hyundai IT team is actively working on a resolution. "
            "Please note, you are receiving this message because you selected Toyota as an interest."))
        self.assertEqual(result["service"], "Key / PIN code system")
        self.assertIn("No restoration ETA", result["description"])
        self.assertEqual(result["status"], "reported")

    def test_unknown_service_does_not_invent_scope(self):
        result = email_notices.classify(entry("Toyota Server Outage"))
        self.assertEqual(result["service"], "Service scope not confirmed")


    def test_honda_download_manager_incident(self):
        result = email_notices.classify(entry("Honda i-HDS Issue",
            "Honda Download Manager (HDM) is unavailable. Users cannot download or install i-HDS software. "
            "Previously installed i-HDS diagnostic and reprogramming applications will continue to work normally. "
            "Honda suspended i-HDS, VSP and Key Code subscription sales.",
            date="2026-12-19T01:27:00Z"))
        self.assertEqual(result["published"], "2026-12-18")
        self.assertEqual(result["service"], "Honda Download Manager / subscriptions")
        self.assertEqual(result["category"], "Service alert")
        self.assertIn("Existing i-HDS", result["description"])
        self.assertIn("VSP and key-code", result["description"])
        self.assertIn(":purchase:2026-12-18:", result["identifier"])

    def test_reopened_dated_email_is_new_after_restoration(self):
        state = {"seen": {}}
        old = Notice(**email_notices.classify(entry("Honda Website Purchasing Down",
            "HDS sales have been temporarily suspended.", date="2026-11-25T15:00:00Z")))
        restored = Notice(**email_notices.classify(entry("Honda TechInfo Back Online",
            "Subscriptions can be purchased.", date="2026-12-04T15:00:00Z")))
        new = Notice(**email_notices.classify(entry("Honda Website Purchasing Down",
            "HDS sales have been temporarily suspended.", date="2026-12-18T15:00:00Z")))
        self.assertEqual(len(changes([old], state, date(2026, 11, 25))), 1)
        self.assertEqual(len(changes([restored], state, date(2026, 12, 4))), 1)
        self.assertEqual(changes([new], state, date(2026, 12, 18))[0][1], "New")
        self.assertEqual(changes([new], state, date(2026, 12, 19)), [])

    def test_recover_previously_suppressed_email_once(self):
        new = Notice(**email_notices.classify(entry("Honda Website Purchasing Down",
            "HDS sales have been temporarily suspended.", date="2026-12-18T15:00:00Z")))
        state = {"seen": {new.key: new.revision}, "archive": {
            new.key: {"first_seen": "", "material": new.material_revision}
        }}
        self.assertEqual(changes([new], state, date(2026, 12, 19))[0][1], "New")
        self.assertEqual(changes([new], state, date(2026, 12, 19)), [])

    def test_old_suppressed_email_not_backfilled(self):
        old = Notice(**email_notices.classify(entry("Honda Website Purchasing Down",
            "HDS sales have been temporarily suspended.", date="2026-11-25T15:00:00Z")))
        state = {"seen": {old.key: old.revision}}
        self.assertEqual(changes([old], state, date(2026, 12, 19)), [])
