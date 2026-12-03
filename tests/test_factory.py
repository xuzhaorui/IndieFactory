import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from lib import collect, config, dossiers, econ, pipeline, report, scoring, yaml_lite  # noqa: E402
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
            "kind": "revenue",
            "tier": "A",
            "url": "https://example.com/thread/1",
            "quote": "three independent users say they pay $9/month",
            "observed_at": "2026-12-03",
            "revenue": {
                "mrr_usd": 3000,
                "cycle": "month",
                "source": "founder thread",
                "trend": "growing",
                "core_feature": True,
            },
        }
    ]
    dossier["china"]["demand_signals"] = [
        {"platform": "xiaohongshu", "url": "https://xhs.example/1", "quote": "求推荐情绪日记", "observed_at": "2026-12-03", "intent": "high"},
        {"platform": "wechat-search", "url": "https://wx.example/2", "quote": "情绪日记小程序 好用吗", "observed_at": "2026-12-03", "intent": "medium"},
        {"platform": "douyin", "url": "https://dy.example/3", "quote": "怎么测自己的情绪周期", "observed_at": "2026-12-03", "intent": "high"},
    ]
    dossier["china"]["willingness_to_pay"] = [
        {"url": "https://xhs.example/4", "quote": "9块9可以接受", "observed_at": "2026-12-03"},
        {"url": "https://xhs.example/5", "quote": "愿意买年费，只要报告准", "observed_at": "2026-12-03"},
    ]
    dossier["china"]["competitors"] = [
        {"name": "竞品A", "url": "https://a.example", "pricing": "免费+19.9元/月", "gap": "只记录，不做归因"},
        {"name": "竞品B", "url": "https://b.example", "pricing": "订阅制", "gap": "通用音频，无个人分析"},
    ]
    dossier["china"]["localization"] = {"wedge": "三句话归因", "paywall": "免费3次/周", "distribution": "小红书+搜一搜"}
    dossier["china"]["compliance"] = {"status": "ok", "note": "工具类，不做医疗诊断"}
    dossier["unit_economics"].update(
        {
            "price_cny": 9.9,
            "paid_rate": 0.02,
            "ai_cost_cny_per_active_month": 0.05,
            "monthly_active_assumption": 1000,
        }
    )
    dossier["score"]["dimensions"] = {
        "china_demand": {"score": 90, "reason": "三平台原声", "citations": ["https://xhs.example/1"]},
        "acquisition": {"score": 90, "reason": "话题现成", "citations": ["https://xhs.example/4"]},
        "margin": {"score": 90, "reason": "单位经济为正", "citations": ["https://example.com/thread/1"]},
        "overseas_paid_proof": {"score": 90, "reason": "多名用户自述付费", "citations": ["https://example.com/thread/1"]},
        "dev_cost": {"score": 90, "reason": "单页一次调用", "citations": ["https://a.example"]},
        "retention": {"score": 90, "reason": "每周记录", "citations": ["https://b.example"]},
    }
    return dossier


class YamlLiteTest(unittest.TestCase):
    def test_nested_maps_lists_and_comments(self):
        data = yaml_lite.loads(
            """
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
        self.assertEqual(data["weights"], {"a": 60, "b": 40})
        self.assertEqual(data["items"][0], {"name": "x", "score": 1, "tags": ["a", "b"]})
        self.assertEqual(data["items"][1], "plain")
        self.assertEqual(data["flags"], [])

    def test_tab_indentation_rejected(self):
        with self.assertRaises(yaml_lite.YamlError):
            yaml_lite.loads("a:\n\tb: 1")

    def test_real_configs_parse(self):
        for name in ("scoring.yaml", "sources.yaml", "projects.yaml"):
            self.assertIsInstance(yaml_lite.load(ROOT / "config" / name), dict)


class EconTest(unittest.TestCase):
    def test_positive_margin(self):
        result = econ.compute(
            {"price_cny": 9.9, "paid_rate": 0.02, "ai_cost_cny_per_active_month": 0.05, "monthly_active_assumption": 1000}
        )
        self.assertTrue(result["ok"])
        self.assertAlmostEqual(result["net_margin_cny"], 148.0, places=1)

    def test_negative_margin(self):
        result = econ.compute(
            {"price_cny": 9.9, "paid_rate": 0.02, "ai_cost_cny_per_active_month": 1.0, "monthly_active_assumption": 1000}
        )
        self.assertLess(result["net_margin_cny"], 0)

    def test_missing_inputs(self):
        result = econ.compute({"price_cny": 9.9})
        self.assertFalse(result["ok"])
        self.assertIn("paid_rate", result["missing"])

    def test_out_of_range_inputs_rejected(self):
        result = econ.compute(
            {"price_cny": 9.9, "paid_rate": 1.2, "ai_cost_cny_per_active_month": 0.05, "monthly_active_assumption": 1000}
        )
        self.assertFalse(result["ok"])
        self.assertTrue(any("paid_rate" in item for item in result["missing"]))

        negative = econ.compute(
            {"price_cny": 9.9, "paid_rate": 0.2, "ai_cost_cny_per_active_month": -1, "monthly_active_assumption": 1000}
        )
        self.assertFalse(negative["ok"])


class ScoringTest(unittest.TestCase):
    def test_weights_sum_to_100(self):
        self.assertEqual(sum(RUBRIC["weights"].values()), 100)

    def test_qualified_dossier_is_candidate(self):
        result = scoring.evaluate(make_dossier(), RUBRIC)
        self.assertEqual(result["blockers"], [])
        self.assertEqual(result["vetoes"], [])
        self.assertAlmostEqual(result["total"], 90.0)
        self.assertEqual(result["verdict"], "candidate")

    def test_pricing_page_alone_does_not_pass(self):
        dossier = make_dossier()
        dossier["product"]["evidence"] = [
            {
                "kind": "pricing-page",
                "tier": "C",
                "url": "https://example.com/pricing",
                "quote": "$9/month",
                "observed_at": "2026-12-03",
            }
        ]
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertEqual(result["verdict"], "pending")
        self.assertIn("gate:overseas_paid_proof:no-A/S-evidence", result["blockers"])

    def test_founder_self_report_is_below_gate(self):
        dossier = make_dossier()
        dossier["product"]["evidence"][0]["tier"] = "B"
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("gate:overseas_paid_proof:no-A/S-evidence", result["blockers"])

    def test_duplicate_signals_count_once(self):
        dossier = make_dossier()
        dossier["china"]["demand_signals"] = [
            {"platform": "xiaohongshu", "url": "https://xhs.example/1", "quote": "a", "observed_at": "2026-12-03"},
            {"platform": "xiaohongshu", "url": "https://xhs.example/1?ref=share", "quote": "b", "observed_at": "2026-12-03"},
            {"platform": "xiaohongshu", "url": "https://xhs.example/1#c", "quote": "c", "observed_at": "2026-12-03"},
        ]
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("gate:china_demand:need-3-unique-signals", result["blockers"])
        self.assertIn("gate:china_demand:need-2-platforms", result["blockers"])

    def test_wtp_gate(self):
        dossier = make_dossier()
        dossier["china"]["willingness_to_pay"] = []
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("gate:china_demand:need-2-wtp-signals", result["blockers"])

    def test_dimension_requires_citation(self):
        dossier = make_dossier()
        del dossier["score"]["dimensions"]["margin"]["citations"]
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("citation:margin:missing", result["blockers"])

    def test_citation_must_exist_in_dossier(self):
        dossier = make_dossier()
        dossier["score"]["dimensions"]["margin"]["citations"] = ["https://invented.example/x"]
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("citation:margin:not-in-dossier", result["blockers"])

    def test_compliance_unknown_blocks(self):
        dossier = make_dossier()
        dossier["china"]["compliance"]["status"] = "unknown"
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("gate:compliance:unknown", result["blockers"])

    def test_compliance_blocked_is_veto(self):
        dossier = make_dossier()
        dossier["china"]["compliance"]["status"] = "blocked"
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertEqual(result["verdict"], "reject")
        self.assertIn("veto:compliance:blocked", result["vetoes"])

    def test_free_alternative_is_veto(self):
        dossier = make_dossier()
        dossier["china"]["free_alternative_sufficient"] = True
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("veto:free_alternative:sufficient", result["vetoes"])

    def test_negative_unit_economics_is_veto(self):
        dossier = make_dossier()
        dossier["unit_economics"]["ai_cost_cny_per_active_month"] = 1.0
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertEqual(result["verdict"], "reject")
        self.assertIn("veto:unit_economics:negative", result["vetoes"])

    def test_missing_unit_economics_blocks(self):
        dossier = make_dossier()
        dossier["unit_economics"]["paid_rate"] = None
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("gate:unit_economics:missing-inputs:paid_rate", result["blockers"])

    def test_compliance_unknown_blocks(self):
        dossier = make_dossier()
        dossier["china"]["compliance"]["status"] = "unknown"
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("gate:compliance:unknown", result["blockers"])

    def test_compliance_blocked_is_veto(self):
        dossier = make_dossier()
        dossier["china"]["compliance"]["status"] = "blocked"
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertEqual(result["verdict"], "reject")
        self.assertIn("veto:compliance:blocked", result["vetoes"])

    def test_free_alternative_is_veto(self):
        dossier = make_dossier()
        dossier["china"]["free_alternative_sufficient"] = True
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("veto:free_alternative:sufficient", result["vetoes"])

    def test_negative_unit_economics_is_veto(self):
        dossier = make_dossier()
        dossier["unit_economics"]["ai_cost_cny_per_active_month"] = 1.0
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertEqual(result["verdict"], "reject")
        self.assertIn("veto:unit_economics:negative", result["vetoes"])

    def test_missing_unit_economics_blocks(self):
        dossier = make_dossier()
        dossier["unit_economics"]["paid_rate"] = None
        result = scoring.evaluate(dossier, RUBRIC)
        self.assertIn("gate:unit_economics:missing-inputs:paid_rate", result["blockers"])

    def test_thresholds_select_watch_and_reject(self):
        watch = make_dossier()
        watch["score"]["dimensions"] = {
            key: {"score": 65, "reason": "ok", "citations": ["https://xhs.example/1"]} for key in RUBRIC["weights"]
        }
        self.assertEqual(scoring.evaluate(watch, RUBRIC)["verdict"], "watch")

        reject = make_dossier()
        reject["score"]["dimensions"] = {
            key: {"score": 40, "reason": "ok", "citations": ["https://xhs.example/1"]} for key in RUBRIC["weights"]
        }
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

    def test_protected_fields_reject_manual_writes(self):
        dossier = dossiers.new_dossier(
            self.store, name="Test", url="https://t.example", source="manual", today="2026-12-03"
        )
        for path in ("stage", "decision.status", "score.total", "history"):
            with self.assertRaises(ValueError):
                dossiers.set_path(dossier, path, "x")


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        shutil.copytree(ROOT / "config", self.root / "config")
        self.store = Store(self.root)
        self.store.ensure()

    def tearDown(self):
        self.tmp.cleanup()

    def _save(self, dossier):
        self.store.save(dossier)
        return self.store.load(dossier["id"])

    def test_stage_jump_rejected(self):
        dossier = self._save(make_dossier())
        with self.assertRaises(pipeline.PipelineError):
            pipeline.advance(self.store, dossier, "building", RUBRIC, "2026-12-03")

    def test_validation_requires_pass_tier(self):
        dossier = dossiers.build(name="X", url="https://x.example", source="manual", today="2026-12-03")
        dossier = self._save(dossier)
        with self.assertRaises(pipeline.PipelineError):
            pipeline.advance(self.store, dossier, "validated", RUBRIC, "2026-12-03")

    def test_full_path_to_planned_and_building(self):
        dossier = self._save(make_dossier())
        dossier["stage"] = "researched"
        self.store.save(dossier)

        rows = scoring.score_all(self.store, RUBRIC, "2026-12-03")
        self.assertEqual(rows[0]["verdict"], "candidate")

        dossier = self.store.load(dossier["id"])
        pipeline.advance(self.store, dossier, "scored", RUBRIC, "2026-12-03")

        dossier = self.store.load(dossier["id"])
        pipeline.advance(self.store, dossier, "experiment", RUBRIC, "2026-12-03")

        dossier = self.store.load(dossier["id"])
        evidence = [
            {
                "kind": "price_accept" if i < 4 else "intent",
                "url": f"https://xhs.example/exp/{i}",
                "quote": "9块9可以" if i < 4 else "在哪用",
                "observed_at": "2026-12-06",
            }
            for i in range(20)
        ]
        dossier["experiment"].update(
            {"result": "passed", "intent_signals": 20, "price_accepts": 4, "channel": "xiaohongshu", "evidence": evidence}
        )
        self.store.save(dossier)
        dossier = self.store.load(dossier["id"])
        pipeline.advance(self.store, dossier, "planned", RUBRIC, "2026-12-03")

        dossier = self.store.load(dossier["id"])
        with self.assertRaises(pipeline.PipelineError):
            pipeline.advance(self.store, dossier, "building", RUBRIC, "2026-12-03")

        pipeline.decide(self.store, dossier, "approved", "owner", "值得做", "2026-12-03")
        dossier = self.store.load(dossier["id"])
        pipeline.advance(self.store, dossier, "building", RUBRIC, "2026-12-03")
        dossier = self.store.load(dossier["id"])
        pipeline.advance(self.store, dossier, "released", RUBRIC, "2026-12-03")
        self.assertEqual(self.store.load(dossier["id"])["stage"], "released")

    def test_experiment_gate_on_planned(self):
        dossier = self._save(make_dossier())
        dossier["stage"] = "experiment"
        dossier["score"]["verdict"] = "candidate"
        self.store.save(dossier)
        dossier = self.store.load(dossier["id"])
        with self.assertRaises(pipeline.PipelineError):
            pipeline.advance(self.store, dossier, "planned", RUBRIC, "2026-12-03")

    def test_approval_recomputes_and_requires_candidate(self):
        dossier = make_dossier()
        dossier["product"]["evidence"] = []
        dossier = self._save(dossier)
        with self.assertRaises(pipeline.PipelineError):
            pipeline.decide(self.store, dossier, "approved", "owner", "ok", "2026-12-03")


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

    def test_invalid_record_aborts_without_writing(self):
        self.export.write_text(json.dumps([{"name": "Bad", "url": ""}]), encoding="utf-8")
        with self.assertRaises(collect.CollectError):
            collect.collect(self.store, source="manual", today="2026-12-03")
        self.assertEqual(self.store.dossiers(), [])

    def test_second_run_updates_traction_snapshot(self):
        contract = {"name": "Mood Journal", "url": "https://example.com/mood"}
        first = collect.build_record(
            {**contract, "votes": 10, "comments": 2}, source="producthunt", hints={}, exclusions=[], today="2026-12-03"
        )
        created = collect.ingest(self.store, [first], "producthunt", "2026-12-03")["created"]
        second = collect.build_record(
            {**contract, "votes": 35, "comments": 9}, source="producthunt", hints={}, exclusions=[], today="2026-12-04"
        )
        result = collect.ingest(self.store, [second], "producthunt", "2026-12-04")
        self.assertEqual(result["created"], [])
        self.assertEqual(result["updated"], created)
        dossier = self.store.load(created[0])
        history = dossier["product"]["traction"]["history"]
        self.assertEqual(len(history), 2)
        self.assertEqual(dossier["product"]["traction"]["votes"], 35)
        self.assertEqual(dossier["last_seen"], "2026-12-04")

    def test_batch_manifest_merges(self):
        collect.collect(self.store, source="manual", today="2026-12-03")
        batch = json.loads((self.store.opps / "2026-12-03.json").read_text())
        self.assertEqual(len(batch["ids"]), 2)
        self.assertEqual(batch["sources"], ["manual"])

    def test_score_all_rebuilds_views(self):
        collect.collect(self.store, source="manual", today="2026-12-03")
        rows = scoring.score_all(self.store, RUBRIC, "2026-12-03")
        report.write_views(self.store, rows, "2026-12-03")
        self.assertTrue((self.store.metrics / "ranking-2026-12-03.md").exists())
        self.assertEqual(json.loads((self.store.data / "validated" / "index.json").read_text())["items"], [])
        for dossier in self.store.dossiers():
            self.assertEqual(dossiers.validate(dossier), [])


class WorkflowTest(unittest.TestCase):
    def test_workflow_yaml_parses(self):
        for path in sorted((ROOT / ".agents" / "workflows").glob("*.yaml")):
            data = yaml_lite.load(path)
            self.assertTrue(data.get("steps"), path.name)


if __name__ == "__main__":
    unittest.main()


class ExperimentStatsTest(unittest.TestCase):
    def test_counts_are_derived_from_unique_evidence(self):
        experiment = {
            "evidence": [
                {"kind": "intent", "url": "https://x.example/1", "quote": "a", "observed_at": "2026-12-03"},
                {"kind": "intent", "url": "https://x.example/1?ref=z", "quote": "b", "observed_at": "2026-12-03"},
                {"kind": "price_accept", "url": "https://x.example/2", "quote": "c", "observed_at": "2026-12-03"},
            ]
        }
        stats = dossiers.experiment_stats(experiment)
        self.assertEqual(stats["intents"], 2)
        self.assertEqual(stats["accepts"], 1)
        self.assertAlmostEqual(stats["price_accept_rate"], 0.5)

    def test_manual_counters_do_not_pass_gate(self):
        rubric = RUBRIC
        dossier = make_dossier()
        dossier["stage"] = "experiment"
        dossier["score"]["verdict"] = "candidate"
        dossier["score"]["computed_at"] = "2026-12-03"
        dossier["experiment"].update({"result": "passed", "intent_signals": 20, "price_accepts": 8})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "config", root / "config")
            store = Store(root)
            store.ensure()
            store.save(dossier)
            loaded = store.load(dossier["id"])
            with self.assertRaises(pipeline.PipelineError):
                pipeline.advance(store, loaded, "planned", rubric, "2026-12-03")


class FreshGateTest(unittest.TestCase):
    def test_removing_evidence_after_scoring_blocks_advance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "config", root / "config")
            store = Store(root)
            store.ensure()
            dossier = make_dossier()
            dossier["stage"] = "scored"
            store.save(dossier)
            rows = scoring.score_all(store, RUBRIC, "2026-12-03")
            self.assertEqual(rows[0]["verdict"], "candidate")

            dossier = store.load(dossier["id"])
            dossier["product"]["evidence"] = []
            store.save(dossier)
            dossier = store.load(dossier["id"])
            with self.assertRaises(pipeline.PipelineError) as ctx:
                pipeline.advance(store, dossier, "experiment", RUBRIC, "2026-12-03")
            self.assertIn("pending", str(ctx.exception))


class RankingScopeTest(unittest.TestCase):
    def test_archived_products_do_not_enter_candidate_list(self):
        rows = [
            {"id": "a", "name": "Active", "url": "https://a.example", "stage": "experiment", "category": "ai-emotion", "total": 90.0, "verdict": "candidate", "blockers": [], "vetoes": [], "decision": "pending", "updated": "2026-12-03"},
            {"id": "b", "name": "Live", "url": "https://b.example", "stage": "released", "category": "ai-photo", "total": 88.0, "verdict": "candidate", "blockers": [], "vetoes": [], "decision": "approved", "updated": "2026-12-03"},
        ]
        text = report.render_ranking(rows, "2026-12-03")
        confirm = text.split("## 待人工确认", 1)[1].split("##", 1)[0]
        self.assertIn("Active", confirm)
        self.assertNotIn("Live", confirm)
        self.assertIn("已上线 / 归档", text)


class PrivacyTest(unittest.TestCase):
    def test_private_paths(self):
        from lib import privacy

        self.assertTrue(privacy.is_private("data/opportunities/x.json"))
        self.assertTrue(privacy.is_private("data/metrics/ranking-2026-12-03.md"))
        self.assertTrue(privacy.is_private("products/mood/PRD.md"))
        self.assertFalse(privacy.is_private("data/opportunities/.gitkeep"))
        self.assertFalse(privacy.is_private("products/README.md"))
        self.assertFalse(privacy.is_private("products/_template/product.yaml"))
        self.assertFalse(privacy.is_private("scripts/factory.py"))
