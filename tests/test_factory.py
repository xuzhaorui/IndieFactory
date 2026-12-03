import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from lib import collect, config, dossiers, report, scoring, yaml_lite  # noqa: E402
from lib.store import Store  # noqa: E402

RUBRIC = yaml_lite.load(ROOT / "config" / "scoring.yaml")


def make_dossier() -> dict:
    dossier = dossiers.build(
        name="Mood Journal",
        url="https://example.com/mood",
        source="producthunt",
        tagline="AI mood journal",
        category="ai-emotion",
        today="2026-12-03",
    )
    dossier["product"]["pricing"] = [
        {"model": "subscription", "price": 9, "currency": "USD", "period": "month"}
    ]
    dossier["product"]["evidence"] = [
        {
            "kind": "pricing-page",
            "url": "https://example.com/pricing",
            "quote": "$9/month, 4k paying users",
            "observed_at": "2026-12-03",
            "strength": "strong",
        }
    ]
    dossier["china"]["demand_signals"] = [
        {"platform": "xiaohongshu", "url": f"https://xhs/{i}", "quote": "求推荐情绪日记", "observed_at": "2026-12-03"}
        for i in range(3)
    ]
    dossier["china"]["competitors"] = [
        {"name": "竞品A", "url": "https://a.example", "pricing": "免费+会员", "gap": "无 AI 情绪分析"},
        {"name": "竞品B", "url": "https://b.example", "pricing": "9.9 元/月", "gap": "无周期报告"},
    ]
    dossier["score"]["dimensions"] = {
        key: {"score": 90, "reason": "见产品证据与国内调研"}
        for key in RUBRIC["weights"]
    }
    return dossier


class YamlLiteTest(unittest.TestCase):
    def test_nested_maps_lists_and_comments(self):
        data = yaml_lite.loads(
            """
# header
version: "1"
weights:
  a: 60
  b: 40
items:
  - name: x   # trailing comment
    score: 1
    tags: [a, b]
  - plain
flags: []
"""
        )
        self.assertEqual(data["version"], "1")
        self.assertEqual(data["weights"], {"a": 60, "b": 40})
        self.assertEqual(data["items"][0], {"name": "x", "score": 1, "tags": ["a", "b"]})
        self.assertEqual(data["items"][1], "plain")
        self.assertEqual(data["flags"], [])

    def test_hash_inside_quotes_is_kept(self):
        self.assertEqual(yaml_lite.loads('x: "a # b"')["x"], "a # b")

    def test_tab_indentation_rejected(self):
        with self.assertRaises(yaml_lite.YamlError):
            yaml_lite.loads("a:\n\tb: 1")

    def test_real_configs_parse(self):
        for name in ("scoring.yaml", "sources.yaml", "projects.yaml"):
            self.assertIsInstance(yaml_lite.load(ROOT / "config" / name), dict)


class ScoringTest(unittest.TestCase):
    def test_qualified_dossier_is_candidate(self):
        result = scoring.evaluate(make_dossier(), RUBRIC)
        self.assertEqual(result["blockers"], [])
        self.assertAlmostEqual(result["total"], 90.0)
        self.assertEqual(result["verdict"], "candidate")

    def test_missing_paid_evidence_blocks(self):
        dossier = make_dossier()
        dossier["product"]["evidence"] = []
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertEqual(result["verdict"], "pending")
        self.assertIn("gate:overseas_paid_proof:no-qualified-evidence", result["blockers"])

    def test_weak_evidence_does_not_pass_gate(self):
        dossier = make_dossier()
        dossier["product"]["evidence"][0]["strength"] = "weak"
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertEqual(result["verdict"], "pending")

    def test_missing_dimension_blocks_and_skips_total(self):
        dossier = make_dossier()
        del dossier["score"]["dimensions"]["margin"]
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIsNone(result["total"])
        self.assertIn("dimension:margin:missing", result["blockers"])

    def test_dimension_without_reason_blocks(self):
        dossier = make_dossier()
        dossier["score"]["dimensions"]["retention"]["reason"] = " "
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("dimension:retention:no-reason", result["blockers"])

    def test_competitor_without_gap_blocks(self):
        dossier = make_dossier()
        dossier["china"]["competitors"][0]["gap"] = ""
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("gate:competition:missing-gap:竞品A", result["blockers"])

    def test_unknown_pricing_blocks(self):
        dossier = make_dossier()
        dossier["product"]["pricing"] = []
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("gate:pricing:unknown", result["blockers"])

    def test_thresholds_select_watch_and_reject(self):
        watch = make_dossier()
        watch["score"]["dimensions"] = {k: {"score": 65, "reason": "ok"} for k in RUBRIC["weights"]}
        self.assertEqual(scoring.evaluate(watch, RUBRIC)["verdict"], "watch")

        reject = make_dossier()
        reject["score"]["dimensions"] = {k: {"score": 40, "reason": "ok"} for k in RUBRIC["weights"]}
        self.assertEqual(scoring.evaluate(reject, RUBRIC)["verdict"], "reject")


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        shutil.copytree(ROOT / "config", self.root / "config")
        self.store = Store(self.root)
        self.store.ensure()

    def tearDown(self):
        self.tmp.cleanup()

    def test_set_and_add_dot_paths(self):
        dossier = dossiers.new_dossier(
            self.store, name="Test", url="https://t.example", source="manual", today="2026-12-03"
        )
        dossiers.set_path(dossier, "product.tagline", "hi")
        dossiers.add_path(dossier, "china.competitors", {"name": "c", "url": "u", "pricing": "p", "gap": "g"})
        self.store.save(dossier)
        loaded = self.store.load(dossier["id"])
        self.assertEqual(loaded["product"]["tagline"], "hi")
        self.assertEqual(len(loaded["china"]["competitors"]), 1)


class CollectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        shutil.copytree(ROOT / "config", self.root / "config")
        self.store = Store(self.root)
        self.store.ensure()
        self.inbox = self.root / "data" / "inbox"
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.export = self.inbox / "export.json"
        self.export.write_text(
            json.dumps(
                [
                    {"name": "Mood Journal", "url": "https://example.com/mood?ref=ph", "tagline": "AI mood journal"},
                    {"name": "Resume Fixer", "url": "https://example.com/resume", "tagline": "fix my resume"},
                ]
            ),
            encoding="utf-8",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_manual_import_normalizes_and_classifies(self):
        result = collect.collect(self.store, source="manual", today="2026-12-03")
        self.assertEqual(len(result["created"]), 2)
        categories = {d["product"]["category"] for d in self.store.dossiers()}
        self.assertEqual(categories, {"ai-emotion", "ai-resume"})
        self.assertTrue(all(d["stage"] == "discovered" for d in self.store.dossiers()))

    def test_invalid_record_aborts_without_writing(self):
        self.export.write_text(
            json.dumps([{"name": "Bad", "url": "", "tagline": "no url"}]), encoding="utf-8"
        )
        with self.assertRaises(collect.CollectError):
            collect.collect(self.store, source="manual", today="2026-12-03")
        self.assertEqual(self.store.dossiers(), [])

    def test_second_run_skips_duplicates(self):
        first = collect.collect(self.store, source="manual", today="2026-12-03")
        self.assertEqual(len(first["created"]), 2)
        second = collect.collect(self.store, source="manual", today="2026-12-04")
        self.assertEqual(second["created"], [])
        self.assertEqual(len(second["skipped"]), 2)
        self.assertEqual(second["skipped"][0]["reason"], "duplicate")
        batch = json.loads((self.store.opps / "2026-12-03.json").read_text())
        self.assertEqual(batch["ids"], first["created"])

    def test_same_url_with_tracking_query_is_duplicate(self):
        self.export.write_text(
            json.dumps([{"name": "Mood Journal Two", "url": "https://www.example.com/mood/", "tagline": "x"}]),
            encoding="utf-8",
        )
        collect.collect(self.store, source="manual", today="2026-12-03")
        other = collect.collect(self.store, source="manual", today="2026-12-04")
        # 名字不同但规范化 URL 相同 -> 按 URL 去重
        self.assertEqual(other["created"], [])

    def test_score_and_views_on_empty_evidence(self):
        collect.collect(self.store, source="manual", today="2026-12-03")
        rows = scoring.score_all(self.store, RUBRIC, "2026-12-03")
        self.assertEqual(rows[0]["verdict"], "pending")
        report.write_views(self.store, rows, "2026-12-03")
        self.assertTrue((self.store.metrics / "ranking-2026-12-03.md").exists())
        self.assertEqual(json.loads((self.store.data / "validated" / "index.json").read_text())["items"], [])
        self.assertEqual(config.validate(self.store), [])
        for dossier in self.store.dossiers():
            self.assertEqual(dossiers.validate(dossier), [])


if __name__ == "__main__":
    unittest.main()
