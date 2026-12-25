import csv
import json
import statistics
import unittest
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "analysis"
GROUPS = {"calm": 12, "general": 116, "challenge": 7, "experiment": 34, "survival": 19}


def rows(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class MoodProfilesTests(unittest.TestCase):
    def test_distinct_programs_across_five_profiles(self):
        self.assertTrue((ROOT / "levels/video.csv").is_file())
        levels = rows("levels/video.csv")
        self.assertEqual(Counter(r["profile"] for r in levels), GROUPS)
        self.assertEqual(len({r["id"] for r in levels}), sum(GROUPS.values()))
        for group, count in GROUPS.items():
            self.assertTrue((ROOT / "moods" / (group + ".md")).is_file())
            evidence = rows(f"evidence/{group}.csv")
            self.assertEqual(len(evidence), count)
            self.assertEqual({r["id"] for r in evidence}, {r["id"] for r in levels if r["profile"] == group})
            for row in evidence:
                self.assertNotIn("channel", row)
                self.assertNotIn("title", row)
                self.assertLess(float(row["second_s"]), float(row["duration_s"]))

    def test_level_means_give_each_channel_equal_weight(self):
        path = ROOT / "levels/average.json"
        self.assertTrue(path.is_file())
        summary = json.loads(path.read_text(encoding="utf-8"))
        data = rows("levels/video.csv")
        for metric, record in summary["metrics"].items():
            means = []
            for group in GROUPS:
                vals = [float(r[metric]) for r in data if r["profile"] == group and r[metric]]
                self.assertEqual(record["by_profile"][group]["videos"], len(vals))
                if vals:
                    means.append(statistics.mean(vals))
                    self.assertAlmostEqual(record["by_profile"][group]["mean"], means[-1], places=2)
            self.assertEqual(len(means), 5)
            self.assertAlmostEqual(record["mean"], statistics.mean(means), places=2)
        self.assertTrue({"mix_lufs", "music_est_dbfs", "voice_est_dbfs", "reference_dbfs", "event_mix_dbfs"}
                        <= summary["metrics"].keys())

    def test_gain_plot_uses_six_consecutive_matches(self):
        self.assertTrue((ROOT / "levels/risen.png").is_file())
        clips = sorted((row for row in rows("evidence/music.csv")
                        if row["id"] == "general-051" and row["track"] == "Risen"
                        and 1148.8 <= float(row["start_s"]) < 1154.8), key=lambda r: float(r["start_s"]))
        self.assertEqual(len(clips), 6)
        self.assertEqual([round(float(r["start_s"]) - 1148.8314, 3) for r in clips], list(range(6)))
        gains = [float(r["reference_gain_db"]) for r in clips]
        pairs = [statistics.mean(gains[n:n+2]) for n in (0, 2, 4)]
        self.assertAlmostEqual(pairs[1] - pairs[0], -2.59, places=2)
        self.assertAlmostEqual(pairs[2] - pairs[1], 2.36, places=2)

    def test_timed_evidence_is_local_to_the_profile(self):
        self.assertTrue((ROOT / "evidence/music.csv").is_file())
        data = {r["id"]: r for r in rows("levels/video.csv")}
        for name in ("music", "sfx"):
            for row in rows(f"evidence/{name}.csv"):
                source = data[row["id"]]
                self.assertEqual(row["profile"], source["profile"])
                self.assertTrue(0 <= float(row["start_s"]) < float(source["duration_s"]))
                self.assertTrue(row["basis"])


if __name__ == "__main__":
    unittest.main()
