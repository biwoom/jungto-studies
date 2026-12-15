"""Synthetic regression tests for edition_review. No corpus or network required."""

import hashlib
import json
import unittest
from copy import deepcopy
from unicodedata import normalize

if __package__:
    from .edition_review import audit, recall
else:
    from edition_review import audit, recall


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def edition(stage, translation):
    """Two different sentences share a word. The small note belongs to the second."""
    return {
        "unit": "demo",
        "cycle": "trial",
        "source": "fixture",
        "stage": stage,
        "rows": [
            {"id": "a", "layer": "본문", "address": "x1",
             "original": "白犬·過橋。", "ko": translation},
            {"id": "b", "layer": "본문", "address": "x2",
             "original": "白犬眠。", "ko": "흰 개가 잔다."},
            {"id": "n", "layer": "소자", "address": "x3",
             "original": "庭中", "ko": "뜰에서", "parent": "b", "anchor": "眠", "offset": 3},
        ],
        "notes": [{
            "id": "n", "segment": "n", "body": "뜰에서", "source": "x3",
            "points": [{"segment": "b", "start": 5, "end": 7, "anchor": "잔다",
                        "order": 0, "text_sha256": digest("흰 개가 잔다.")}],
        }],
    }


class EditionReviewTest(unittest.TestCase):
    def setUp(self):
        self.d1 = edition("D1", "흰 개가 다리를 건넜다.")
        self.base = edition("D2", "흰 개는 다리를 건넜다.")
        self.d2 = edition("D2", "흰 개가 다리를 건넌다.")
        self.review = {
            "a": {"basis": "시제 검토", "source": "x1", "terms": ["白犬", "白犬"],
                  "hold": "시점 확인"},
            "b": {"basis": "주어 확인", "source": "x2", "terms": ["白犬"]},
            "n": {"basis": "장소를 풀이한 주", "source": "x3"},
        }

    def report(self):
        return audit(self.d1, self.d2, self.review, base=self.base)

    def test_pending_and_previous_translation_are_independent(self):
        report = self.report()
        old = self.base["rows"][0]["ko"]
        current = self.d2["rows"][0]["ko"]
        for translation in (None, old, current, self.d1["rows"][0]["ko"]):
            with self.subTest(translation=translation):
                hits = list(recall(report, "白犬過橋", translation))
                exact = [hit for hit in hits if hit["match"] == "동일 검색형"]
                self.assertEqual(len(exact), 1)
                self.assertEqual(exact[0]["case"]["segment"], "a")
                self.assertIn("미결 구절 재출현", exact[0]["warnings"])
                self.assertEqual("이전 역문 재출현" in exact[0]["warnings"], translation == old)
        self.assertEqual(report["assets"][0]["status"], "미결")

    def test_repeated_word_does_not_apply_a_change_in_another_context(self):
        report = self.report()
        self.assertFalse(report["auto_adopt"])
        self.assertEqual(report["watch"]["白犬"], ["a", "b"])
        old = self.base["rows"][0]["ko"]
        hits = list(recall(report, "白犬走。", old))
        self.assertEqual([h["match"] for h in hits], ["어휘 중첩", "어휘 중첩"])
        self.assertEqual([h["warnings"] for h in hits], [["다른 문맥의 미결 어휘"], []])
        self.assertEqual([h["case"]["d2"] for h in hits], ["흰 개가 다리를 건넌다.", "흰 개가 잔다."])
        self.assertEqual(list(recall(report, "花開。", old)), [])

    def test_punctuation_search_preserves_original_and_unicode(self):
        # NFC folds the CJK compatibility ideograph; the source must stay distinct.
        raw = "\uf90a·木。"
        self.assertNotEqual(normalize("NFC", raw), raw)
        for e in (self.d1, self.base, self.d2):
            e["rows"][0]["original"] = raw
        self.review["a"]["terms"] = []
        report = self.report()
        hit, = recall(report, " " + raw.replace("·", "").rstrip("。") + " ")
        self.assertEqual(hit["case"]["original"], raw)
        self.assertEqual(hit["case"]["original_sha256"], digest(raw))
        self.assertEqual(list(recall(report, normalize("NFC", raw))), [])
        with self.assertRaisesRegex(ValueError, "빈 검색어"):
            list(recall(report, " ·。 "))

    def test_audit_and_recall_leave_fixed_inputs_unchanged(self):
        inputs = (self.d1, self.base, self.d2, self.review)
        frozen = deepcopy(inputs)
        expected = [digest(json.dumps(x, ensure_ascii=False, sort_keys=True)) for x in frozen]
        report = self.report()
        self.assertEqual(report["inputs"], expected)
        before_search = deepcopy(report)
        list(recall(report, "白犬過橋", self.base["rows"][0]["ko"]))
        self.assertEqual(report, before_search)
        self.assertEqual(inputs, frozen)
        self.assertEqual(self.report(), report)
        self.assertEqual(list(report["rows"]), ["a", "b", "n"])
        self.assertIn("주석 귀속", report["rows"]["n"]["flags"])
        self.assertEqual(report["notes"]["n"]["kind"], "유지")

    def test_missing_reordered_and_duplicate_rows_are_rejected(self):
        for name in ("d1", "base", "d2"):
            for fault in ("missing", "reordered", "duplicate"):
                with self.subTest(edition=name, fault=fault):
                    editions = {"d1": self.d1, "base": self.base, "d2": self.d2}
                    editions[name] = deepcopy(editions[name])
                    rows = editions[name]["rows"]
                    if fault == "missing":
                        rows.pop()
                    elif fault == "reordered":
                        rows.reverse()
                    else:
                        rows.append(deepcopy(rows[0]))
                    with self.assertRaisesRegex(ValueError, "순서|ID 중복"):
                        audit(review=self.review, **editions)
        del self.review["b"]
        with self.assertRaisesRegex(ValueError, "검토 누락"):
            self.report()

    def test_changes_to_source_or_coordinates_are_rejected(self):
        for key, bad in (("original", "門外"), ("address", "x8"), ("layer", "본문"),
                         ("anchor", "犬"), ("offset", 4)):
            with self.subTest(field=key):
                base = deepcopy(self.base)
                base["rows"][2][key] = bad
                with self.assertRaisesRegex(ValueError, "원전·좌표 변경 " + key):
                    audit(self.d1, self.d2, self.review, base=base)

    def test_note_connection_and_placement_are_validated(self):
        for key, bad in (("start", 4), ("end", 9), ("anchor", "깬다"),
                         ("text_sha256", digest("다른 역문")), ("segment", "absent")):
            with self.subTest(point=key):
                d2 = deepcopy(self.d2)
                d2["notes"][0]["points"][0][key] = bad
                with self.assertRaisesRegex(ValueError, "부착"):
                    audit(self.d1, d2, self.review, base=self.base)
        for key, bad in (("body", "딴 주석"), ("segment", "a"), ("source", "")):
            with self.subTest(note=key):
                d2 = deepcopy(self.d2)
                d2["notes"][0][key] = bad
                with self.assertRaisesRegex(ValueError, "연결 오류|출처 누락"):
                    audit(self.d1, d2, self.review, base=self.base)
        detached = deepcopy(self.d2)
        detached["rows"][2]["parent"] = "a"
        with self.assertRaisesRegex(ValueError, "원서주 연결 오류"):
            audit(self.d1, detached, self.review, base=self.base)
        points = self.d2["notes"][0]["points"]
        points.append(deepcopy(points[0]))
        with self.assertRaisesRegex(ValueError, "부착 순번 중복"):
            self.report()

    def test_valid_note_change_prompts_recheck_on_same_source(self):
        self.d2["rows"][2]["ko"] = self.d2["notes"][0]["body"] = "뜰 안에서"
        report = self.report()
        self.assertEqual(report["notes"]["n"]["kind"], "본문 수정")
        self.assertEqual(report["rows"]["n"]["affected"], ["n"])
        hit, = recall(report, "庭中")
        self.assertIn("주석 부착·귀속 재확인", hit["warnings"])

    def test_no_unrelated_single_character_or_unreviewed_asset(self):
        self.review["a"]["terms"] = ["白"]
        self.assertEqual(list(recall(self.report(), "白花開")), [])
        with self.assertRaises(ValueError):
            list(recall(dict(self.report(), auto_adopt=True), "白犬過橋"))
        with self.assertRaises(ValueError):
            audit(self.d1, self.d2, self.review, dict(self.base, stage="D3"))
        for rec in (self.d1, self.d2, self.base):
            del rec["rows"][0]["address"]
        with self.assertRaises(ValueError):
            self.report()

    def test_damaged_text_wrong_terms_and_mixed_editions_are_rejected(self):
        for text in ("흰\ufffd 개", "흰\x00 개"):
            with self.subTest(translation=text):
                d2 = deepcopy(self.d2)
                d2["rows"][0]["ko"] = text
                with self.assertRaisesRegex(ValueError, "글자 손상"):
                    audit(self.d1, d2, self.review, base=self.base)
        review = deepcopy(self.review)
        review["a"]["terms"] = ["黑貓"]
        with self.assertRaisesRegex(ValueError, "어휘 원형 불일치"):
            audit(self.d1, self.d2, review, base=self.base)
        for key in ("unit", "cycle", "source"):
            with self.subTest(metadata=key):
                d2 = deepcopy(self.d2)
                d2[key] = "other"
                with self.assertRaisesRegex(ValueError, "전사판·주기 혼합"):
                    audit(self.d1, d2, self.review, base=self.base)

    def test_default_base_and_placeholder_review(self):
        report = audit(self.d1, self.d2, self.review)
        self.assertEqual(report["assets"][0]["prior"], self.d1["rows"][0]["ko"])
        self.review["b"]["basis"] = " TODO "
        with self.assertRaisesRegex(ValueError, "미검토"):
            self.report()


if __name__ == "__main__":
    unittest.main()
