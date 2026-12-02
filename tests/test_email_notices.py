import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
import email_notices
from monitor import Notice, section_for, notice_field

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
