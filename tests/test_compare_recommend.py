"""Tests for multi-skill head-to-head comparison, supersede lineage, and scenario recommender."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

from agent_skills_bunker.fs_utils import atomic_write_text, read_json
from agent_skills_bunker.paths import GLOBAL_CONFIG_ENV, HOME_ENV, WorkspacePaths
from agent_skills_bunker.services.compare_service import compare_skills, list_comparisons, supersede_skill
from agent_skills_bunker.services.init_service import init_workspace
from agent_skills_bunker.services.intake_service import import_local
from agent_skills_bunker.services.library_service import get_skill_detail, update_meta
from agent_skills_bunker.services.recommend_service import recommend_for_scenario


class TestCompareAndRecommend(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)
        self._orig_global = os.environ.get(GLOBAL_CONFIG_ENV)
        self._orig_home = os.environ.get(HOME_ENV)
        os.environ[GLOBAL_CONFIG_ENV] = str(self.tmp_dir / "global_cfg.json")
        os.environ.pop(HOME_ENV, None)

        self.vault_dir = self.tmp_dir / "vault"
        init_workspace(self.vault_dir)
        self.ws = WorkspacePaths(root=self.vault_dir)

    def tearDown(self) -> None:
        if self._orig_global is None:
            os.environ.pop(GLOBAL_CONFIG_ENV, None)
        else:
            os.environ[GLOBAL_CONFIG_ENV] = self._orig_global
        if self._orig_home is None:
            os.environ.pop(HOME_ENV, None)
        else:
            os.environ[HOME_ENV] = self._orig_home
        self._tmp.cleanup()

    def _add(self, name: str, desc: str) -> None:
        d = self.tmp_dir / f"src_{name}"
        d.mkdir(parents=True, exist_ok=True)
        atomic_write_text(d / "SKILL.md", f"---\nname: {name}\ndescription: {desc}\n---\n\n# {name}\n")
        import_local(self.ws, d)

    def test_compare_supersede_and_recommend_flow(self) -> None:
        self._add("react-perf-pro", "Optimize React and Next.js rendering performance and eliminate request waterfalls.")
        self._add("react-perf-old", "Optimize React rendering performance and Next.js loading speed.")
        self._add("vue-ui-guide", "Design Vue 3 components and Pinia state management.")

        # Verify empty reports/ directory is NOT polluted with boilerplate eval_cases.json
        self.assertFalse((self.ws.skill_reports_dir("react-perf-pro") / "eval_cases.json").exists())

        update_meta(
            self.ws,
            "react-perf-pro",
            summary="Next.js 与 React 性能深度优化指南",
            category="engineering/frontend-ui",
            status="adopted",
            eval_level="L3",
            rating={"overall": 4.8, "safety": 5, "quality": 5, "reliability": 4.5, "cost": 4.5},
            applicability={
                "use_when": ["Next.js 首屏性能优化", "排查 React 重复渲染"],
                "avoid_when": ["Vue 3 项目", "纯后端 Python 服务"],
                "tech_stack": ["react", "nextjs", "typescript"],
                "workflow_stage": ["optimization", "coding"],
                "skill_type": "guidelines",
            },
            caveats=["仅适用于 React 18+ 与 Next.js App Router"],
        )
        update_meta(
            self.ws,
            "react-perf-old",
            summary="旧版 React 性能优化提示",
            category="engineering/frontend-ui",
            status="analyzed",
            eval_level="L1",
            applicability={
                "use_when": ["Next.js 性能优化", "React 渲染优化"],
                "tech_stack": ["react", "nextjs"],
                "workflow_stage": ["optimization"],
            },
        )
        update_meta(
            self.ws,
            "vue-ui-guide",
            summary="Vue 3 组件与状态管理规范",
            category="engineering/frontend-ui",
            status="adopted",
            eval_level="L2",
            applicability={
                "use_when": ["开发 Vue 3 页面与组件"],
                "avoid_when": ["React 项目"],
                "tech_stack": ["vue"],
                "workflow_stage": ["coding"],
            },
        )

        # Head-to-head compare & save report
        cmp_res = compare_skills(self.ws, ["react-perf-pro", "react-perf-old"], save_slug="react-perf-battle")
        self.assertTrue(Path(cmp_res["saved_file"]).is_file())
        self.assertIn("react", cmp_res["common_terms"])
        self.assertEqual(len(list_comparisons(self.ws)), 1)

        # Supersede old with pro
        supersede_skill(
            self.ws,
            "react-perf-old",
            "react-perf-pro",
            reason="规则过时，被新版全面覆盖",
            comparison_slug="react-perf-battle",
        )
        old_d = get_skill_detail(self.ws, "react-perf-old")["meta"]
        pro_d = get_skill_detail(self.ws, "react-perf-pro")["meta"]
        self.assertEqual(old_d["status"], "rejected")
        self.assertEqual(old_d["curation"]["superseded_by"], "react-perf-pro")
        self.assertIn("react-perf-old", pro_d["curation"]["supersedes"])

        # Recommend for Next.js optimization -> picks react-perf-pro, warns on react-perf-old with redirect
        rec = recommend_for_scenario(self.ws, "优化我的 Next.js 项目首屏性能和 React 重复渲染", stage="optimization")
        self.assertEqual(rec["recommended"][0]["id"], "react-perf-pro")
        self.assertEqual(rec["recommended"][0]["eval_level"], "L3")
        self.assertEqual(rec["recommended"][0]["caveats"], ["仅适用于 React 18+ 与 Next.js App Router"])
        self.assertEqual(rec["rejected_warnings"][0]["id"], "react-perf-old")
        self.assertEqual(rec["rejected_warnings"][0]["superseded_by"], "react-perf-pro")
        self.assertEqual(len(rec["related_comparisons"]), 1)

        # Recommend for Vue 3 -> react-perf-pro excluded by avoid_when!
        rec_vue = recommend_for_scenario(self.ws, "开发一个 Vue 3 项目页面与组件")
        rec_ids = [r["id"] for r in rec_vue["recommended"]]
        self.assertIn("vue-ui-guide", rec_ids)
        self.assertNotIn("react-perf-pro", rec_ids)
        avoided_ids = [a["id"] for a in rec_vue["excluded_by_avoid_when"]]
        self.assertIn("react-perf-pro", avoided_ids)


if __name__ == "__main__":
    unittest.main()
