"""Tests for hybrid Profiles (hierarchical category prefixes), 3-tier token budget, collision radar, curated export + ATTRIBUTIONS, Skill Pack export/import, and offline HTML dashboard."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

from agent_skills_bunker.fs_utils import atomic_write_text
from agent_skills_bunker.paths import GLOBAL_CONFIG_ENV, HOME_ENV, WorkspacePaths
from agent_skills_bunker.services.index_service import generate_dashboard
from agent_skills_bunker.services.init_service import init_workspace
from agent_skills_bunker.services.library_service import import_local, list_skills, update_meta
from agent_skills_bunker.services.profile_service import (
    check_profile,
    export_curated,
    pack_export,
    pack_import,
    resolve_profile,
)


class TestProfileAndPack(unittest.TestCase):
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

    def _add_skill(self, folder_name: str, name: str, desc: str, ref_extra: str = "") -> Path:
        d = self.tmp_dir / folder_name
        d.mkdir(parents=True, exist_ok=True)
        atomic_write_text(d / "SKILL.md", f"---\nname: {name}\ndescription: {desc}\nlicense: MIT\n---\n\n# {name}\n")
        if ref_extra:
            (d / "references").mkdir(exist_ok=True)
            atomic_write_text(d / "references" / "big.md", ref_extra)
        import_local(self.ws, d)
        return d

    def test_hierarchical_profile_collision_budget_export_pack_and_dashboard(self) -> None:
        self._add_skill(
            "s_life1",
            "trip-planner",
            "Plan personal travel itineraries, daily budgets, flights, and packing checklists.",
            ref_extra="Extra reference details. " * 200,
        )
        self._add_skill(
            "s_life2",
            "vacation-planner",
            "Plan personal travel itineraries, daily budgets, hotels, and packing checklists.",
        )
        self._add_skill(
            "s_work1",
            "weekly-writer",
            "Write weekly office reports and executive project summaries.",
        )

        update_meta(self.ws, "trip-planner", category="life/daily-planning", status="adopted", eval_level="L2", summary="旅行攻略")
        update_meta(self.ws, "vacation-planner", category="life/daily-planning", status="adopted", eval_level="L1", summary="度假攻略")
        update_meta(self.ws, "weekly-writer", category="work/writing-docs", status="adopted", eval_level="L2", summary="周报写作")

        # Hierarchical prefix list filtering
        life_items = list_skills(self.ws, category="life")
        self.assertEqual({m["id"] for m in life_items}, {"trip-planner", "vacation-planner"})

        # Profile resolution via life/* rule
        prof = resolve_profile(self.ws, "life-assistant")
        self.assertEqual({s["id"] for s in prof["skills"]}, {"trip-planner", "vacation-planner"})

        # Profile check detects high description overlap + 3-tier bundle tokens > skill_md_tokens
        chk = check_profile(self.ws, "life-assistant")
        self.assertGreaterEqual(len(chk["collisions"]), 1)
        self.assertGreater(chk["budget"]["total_bundle_tokens"], chk["budget"]["total_skill_md_tokens"])

        # Export curated + ATTRIBUTIONS.md
        exp = export_curated(self.ws, profile_name="curated-all")
        self.assertEqual(exp["exported_count"], 3)
        attr_text = Path(exp["attributions_file"]).read_text(encoding="utf-8")
        self.assertIn("trip-planner", attr_text)
        self.assertIn("MIT", attr_text)

        # Offline HTML dashboard generated cleanly
        dash = generate_dashboard(self.ws)
        html_text = Path(dash["dashboard_html"]).read_text(encoding="utf-8")
        self.assertIn("trip-planner", html_text)
        self.assertIn("Agent Skills 调度台", html_text)

        # Skill Pack export -> import into a fresh vault_2
        pack_file = self.tmp_dir / "life-pack.json"
        pe = pack_export(self.ws, "life-assistant", output_path=pack_file, pack_title="My Life Pack", author="alice")
        self.assertEqual(pe["skill_count"], 2)

        vault_2 = self.tmp_dir / "vault_2"
        init_workspace(vault_2)
        ws2 = WorkspacePaths(root=vault_2)
        pi = pack_import(ws2, pack_file)
        self.assertEqual(pi["imported_count"], 2)
        v2_ids = {m["id"] for m in list_skills(ws2)}
        self.assertEqual(v2_ids, {"trip-planner", "vacation-planner"})


if __name__ == "__main__":
    unittest.main()
