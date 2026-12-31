import unittest
from unittest.mock import patch, Mock
import ase_question as ase

class ASETests(unittest.TestCase):
    def record(self):
        return {"date":"2026-11-24","number":1,"category":["A6","Electrical/Electronic Systems"],
                "question":{"stem":"A 5 V reference returns when a sensor is disconnected. What is the likely cause?",
                            "topic":"Reference voltage","options":["Open ground","Shorted sensor","Open fuse","Open signal"],
                            "answer":"B","explanation":"An internal short can pull down the shared reference."}}

    def test_question_hides_answer(self):
        p=ase.question_payload(self.record())
        self.assertNotIn("Correct answer",str(p))
        self.assertNotIn("internal short",str(p))
        self.assertNotIn("poll",p)
        poll=ase.poll_payload(self.record())
        self.assertEqual(len(poll["poll"]["answers"]),4)
        self.assertNotIn("embeds",poll)
        self.assertIn("#001",poll["poll"]["question"]["text"])
        self.assertEqual(p["allowed_mentions"],{"parse":[]})

    def test_answer_matches_saved_question(self):
        p=ase.answer_payload(self.record())
        self.assertIn("B. Shorted sensor",p["embeds"][0]["description"])

    def test_validation(self):
        q=self.record()["question"]
        self.assertEqual(ase.validate(q),q)
        with self.assertRaises(ValueError):
            ase.validate(dict(q,options=["same"]*4))

    @patch("ase_question.api")
    def test_blind_review_disagreement(self,api):
        api.side_effect=[self.record()["question"],{"valid":True,"answer":"A"}]
        with self.assertRaises(ValueError):
            ase.generate_once(ase.CATEGORIES[0],[])
        self.assertEqual(api.call_count,2)

    @patch("ase_question.requests.post")
    def test_delivery_requires_message_id(self,post):
        post.return_value=Mock(status_code=200)
        post.return_value.json.return_value={"id":"123"}
        self.assertEqual(ase.deliver("https://example.com",{}),"123")
        post.return_value.json.return_value={}
        with self.assertRaises(ValueError):
            ase.deliver("https://example.com",{})

    @patch("ase_question.api")
    def test_regenerates_after_review_rejection(self,api):
        q=self.record()["question"]
        api.side_effect=[q,{"valid":False,"answer":"A","reason":"Ambiguous conditions"},
                         q,{"valid":True,"answer":"B","reason":"Clear"},{"valid":True,"reason":"Sound"}]
        self.assertEqual(ase.generate(ase.CATEGORIES[0],[]),q)
        self.assertEqual(api.call_count,5)

    @patch("ase_question.api")
    def test_never_delivers_unverified_question(self,api):
        q=self.record()["question"]
        api.side_effect=[q,{"valid":False,"answer":"A","reason":"Ambiguous"}]*3
        with self.assertRaisesRegex(ValueError,"after three attempts"):
            ase.generate(ase.CATEGORIES[0],[])
        self.assertEqual(api.call_count,6)

    def test_weak_distractors(self):
        q = self.record()["question"]
        with self.assertRaisesRegex(ValueError,"Weak distractors"):
            ase.validate(dict(q,options=["Replace sensor","Replace PCM","Test circuit","Check ground"]))

    @patch("ase_question.api")
    def test_rejects_invalid_explanation_even_if_answer_matches(self,api):
        q=self.record()["question"]
        api.side_effect=[q,{"valid":True,"answer":"B"},{"valid":False,"reason":"Unsupported causal claim"}]
        with self.assertRaisesRegex(ValueError,"Independent answer review failed"):
            ase.generate_once(ase.CATEGORIES[0],[])
        self.assertEqual(api.call_count,3)

    @patch("ase_question.api")
    def test_accepts_only_after_both_reviews(self,api):
        q=self.record()["question"]
        api.side_effect=[q,{"valid":True,"answer":"B"},{"valid":True,"reason":"Sound"}]
        self.assertEqual(ase.generate_once(ase.CATEGORIES[0],[]),q)
        self.assertEqual(api.call_count,3)

    def test_reserve_bank_all_categories(self):
        for category in ase.CATEGORIES:
            history = []
            for _ in range(len(ase.RESERVE[category[0]])):
                item = ase.reserve_question(category, history)
                self.assertFalse(ase.novelty_conflict(item, history))
                history.append({"question":item})
            with self.assertRaisesRegex(ValueError, "No unused reserve"):
                ase.reserve_question(category, history)

    @patch("ase_question.generate", side_effect=ValueError("No question passed technical review"))
    def test_daily_falls_back_without_reusing_questions(self, generate):
        category = ase.CATEGORIES[0]
        first, method = ase.daily_question(category, [])
        self.assertEqual(method, "Original reserve question")
        second, method = ase.daily_question(category, [{"question": first}])
        self.assertNotEqual(first, second)

    @patch("ase_question.generate")
    def test_daily_prefers_live_reviewed_question(self, generate):
        q = self.record()["question"]
        generate.return_value = q
        self.assertEqual(ase.daily_question(ase.CATEGORIES[0], []), (q, "Independent AI review"))

    @patch("ase_question.generate", side_effect=ase.requests.exceptions.Timeout())
    def test_api_timeout_fallback(self, generate):
        q, method = ase.daily_question(ase.CATEGORIES[0], [])
        self.assertEqual(method, "Original reserve question")
        self.assertEqual(ase.validate(q), q)

    def test_reserve_answer_footer_is_honest(self):
        r = self.record()
        r["review_method"] = "Original reserve question"
        self.assertIn("Original reserve question", ase.answer_payload(r)["embeds"][0]["footer"]["text"])
        self.assertNotIn("Independent AI review", ase.answer_payload(r)["embeds"][0]["footer"]["text"])

    def test_rejects_reworded_fuel_trim_concept_across_categories(self):
        old = dict(self.record()["question"], topic="Fuel trim operating conditions",
                   stem="At hot idle, STFT and LTFT are positive. At 2500 rpm no load, both normalize. What fault fits?")
        newer = dict(old, topic="Bank-specific mixture correction",
                     stem="At warm idle bank 1 fuel trims are high; at 3000 rpm they return near zero. Which cause is most likely?")
        history = [{"category":ase.CATEGORIES[1], "question":old}]
        self.assertIn("diagnostic concept", ase.novelty_conflict(newer, history))
        self.assertIn("recent topic", ase.novelty_conflict(dict(newer, topic=old["topic"]), history))
        different = dict(newer, topic="Oxygen sensor heater circuit",
                         stem="A warmed oxygen sensor responds slowly and heater current is zero. Which circuit test is appropriate?")
        self.assertFalse(ase.novelty_conflict(different, history))

    @patch("ase_question.api")
    def test_semantic_review_rejects_same_reasoning_despite_different_words(self, api):
        q = self.record()["question"]
        old = dict(q, topic="Sensor supply rail fault",
                   stem="Several transducers lose their common supply. Isolating one branch restores normal operation.")
        history = [{"question":old, "category":ase.CATEGORIES[0]}]
        self.assertFalse(ase.novelty_conflict(q, history))
        api.side_effect = [q, {"valid":True,"answer":"B"},
                           {"valid":True,"novel":False,"reason":"Same shared reference short isolation"}]
        with self.assertRaisesRegex(ValueError,"independent novelty review rejected"):
            ase.generate_once(ase.CATEGORIES[1], history)
        self.assertIn(old["stem"], api.call_args_list[-1].args[0])

    @patch("ase_question.api")
    def test_semantic_review_accepts_distinct_concept(self, api):
        q = self.record()["question"]
        old = ase.RESERVE["A8"][0]
        api.side_effect = [q, {"valid":True,"answer":"B"},
                           {"valid":True,"novel":True,"reason":"Distinct diagnostic task"}]
        self.assertEqual(ase.generate_once(ase.CATEGORIES[0], [{"question":old}]),q)

    def test_reserve_skips_concept_even_when_stem_differs(self):
        old = dict(ase.RESERVE["A8"][0], stem="At idle fuel trims are +25%; at 2500 rpm no load they fall to +2%.")
        reserve = ase.reserve_question(ase.CATEGORIES[1], [{"question":old}])
        self.assertNotEqual(reserve["topic"], old["topic"])
        self.assertFalse(ase.novelty_conflict(reserve, [{"question":old}]))

    def test_l3_expanded_reserve_short_and_novel_after_originals_used(self):
        category = ase.CATEGORIES[3]
        added = ase.L3_ADDITIONAL_RESERVE
        self.assertGreaterEqual(len(added), 16)
        history = [{"question": q} for q in ase.RESERVE["L3"] if q not in added]
        for expected in added:
            q = ase.reserve_question(category, history)
            self.assertEqual(q, expected)
            self.assertLessEqual(len(q["stem"].split()), 50)
            self.assertFalse(ase.novelty_conflict(q, history))
            self.assertEqual(ase.validate(q), q)
            history.append({"question": q})
        with self.assertRaisesRegex(ValueError, "No unused reserve"):
            ase.reserve_question(category, history)


    def test_refilled_reserve_banks_are_short_and_distinct(self):
        for code, added in ase.ADDITIONAL_RESERVES.items():
            self.assertGreaterEqual(len(added), 6)
            category = next(c for c in ase.CATEGORIES if c[0] == code)
            history = [{"question": q} for q in ase.RESERVE[code] if q not in added]
            for expected in added:
                self.assertEqual(ase.reserve_question(category, history), expected)
                self.assertLessEqual(len(expected["stem"].split()), 50)
                self.assertEqual(ase.validate(expected), expected)
                history.append({"question": expected})
            self.assertEqual(ase.eligible_reserve_counts(history)[code], 0)
            with self.assertRaisesRegex(ValueError, "No unused reserve"):
                ase.reserve_question(category, history)

    def test_reserve_answer_order_not_a_repeating_cycle(self):
        for items in [ase.L3_ADDITIONAL_RESERVE, *ase.ADDITIONAL_RESERVES.values()]:
            keys = [q["answer"] for q in items]
            self.assertNotEqual(keys, ["ABCD"[i % 4] for i in range(len(keys))])
            self.assertFalse(all((ord(b)-ord(a)) % 4 == 1 for a, b in zip(keys, keys[1:])))
        self.assertEqual(sorted(q["answer"] for q in ase.L3_ADDITIONAL_RESERVE), list("AAAABBBBCCCCDDDD"))

    def test_l4_reserve_survives_legacy_exhaustion(self):
        category = ase.CATEGORIES[4]
        radar, camera, ultrasonic = ase.RESERVE["L4"][:3]
        reworded = dict(camera, topic="Camera thrust angle prerequisite",
                         stem="Camera learning is refused with rear thrust angle outside the stated specification.")
        history = [{"question": q} for q in (radar, reworded, ultrasonic)]
        self.assertEqual(ase.eligible_reserve_counts(history)["L4"], len(ase.ADDITIONAL_RESERVES["L4"]))
        with patch("ase_question.generate", side_effect=ValueError("No approved question")):
            q, method = ase.daily_question(category, history)
        self.assertIn(q, ase.ADDITIONAL_RESERVES["L4"])
        self.assertEqual(method, "Original reserve question")

    def test_rejects_repeated_commanded_egr_flow_concept(self):
        old = dict(ase.RESERVE["L1"][2], topic="EGR flow monitor interpretation",
                   stem="An active test commands the EGR valve to open and the MAP response indicates flow.")
        self.assertIn("diagnostic concept", ase.novelty_conflict(ase.RESERVE["L1"][2], [{"question": old}]))
