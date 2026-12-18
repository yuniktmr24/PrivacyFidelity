import unittest
from metrics import score

class MetricsTest(unittest.TestCase):
    def test_counts_and_abstention(self):
        rows = [dict(case_id=str(i), expected=e, predicted=p) for i,(e,p) in enumerate([
            ("contradicted","contradicted"),("consistent","consistent"),
            ("consistent","contradicted"),("contradicted","consistent"),
            ("contradicted","inconclusive"),("consistent","inconclusive")])]
        result = score(rows)
        self.assertEqual(result["tp"], 1)
        self.assertEqual(result["tn"], 1)
        self.assertEqual(result["fp"], 1)
        self.assertEqual(result["fn"], 1)
        self.assertEqual(result["coverage"], 4/6)
        self.assertEqual(result["recall_resolved"], 1/2)
        self.assertEqual(result["recall_all_positives"], 1/3)

    def test_undefined(self):
        self.assertIsNone(score([])["precision_resolved"])
        self.assertIsNone(score([])["coverage"])

    def test_invalid_duplicate(self):
        row = dict(case_id="a", expected="consistent", predicted="consistent")
        with self.assertRaises(ValueError):
            score([row, row])
        with self.assertRaises(ValueError):
            score([dict(row, predicted="unknown")])

if __name__ == "__main__":
    unittest.main()
