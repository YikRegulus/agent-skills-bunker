"""Tests for hybrid Profiles (hierarchical category prefixes), 3-tier token budget, collision radar, and curated export + ATTRIBUTIONS."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

from agent_skills_bunker.fs_utils import atomic_write_text
from agent_skills_bunker.paths import GLOBAL_CONFIG_ENV, HOME_ENV, WorkspacePaths
from agent_skills_bunker.services.init_service import init_workspace
from agent_skills_bunker.services.intake_service import import_local
from agent_skills_bunker.services.library_service import list_skills, update_meta
from agent_skills_bunker.services.profile_service import (
    check_profile,
    export_curated,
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

    def test_hierarchical_profile_collision_budget_and_export(self) -> None:
        self._add_skill(
            "s_work_a",
            "report-writer",
            "Write weekly office reports, executive summaries, meeting notes, and team status checklists.",
            ref_extra="Extra reference details. " * 200,
        )
        self._add_skill(
            "s_work_b",
            "status-writer",
            "Write weekly office reports, executive summaries, meeting notes, and project status checklists.",
        )
        self._add_skill(
            "s_eng1",
            "api-reviewer",
            "Review backend REST API contracts and database migrations.",
        )

        update_meta(self.ws, "report-writer", category="work/writing-docs", status="adopted", eval_level="L2", summary="周报写作")
        update_meta(self.ws, "status-writer", category="work/writing-docs", status="adopted", eval_level="L1", summary="状态汇总")
        update_meta(self.ws, "api-reviewer", category="engineering/backend-api", status="adopted", eval_level="L2", summary="接口评审")

        # Hierarchical prefix list filtering
        work_items = list_skills(self.ws, category="work")
        self.assertEqual({m["id"] for m in work_items}, {"report-writer", "status-writer"})

        # Profile resolution via work/* rule
        prof = resolve_profile(self.ws, "work-essentials")
        self.assertEqual({s["id"] for s in prof["skills"]}, {"report-writer", "status-writer"})

        # Profile check detects high description overlap + 3-tier bundle tokens > skill_md_tokens
        chk = check_profile(self.ws, "work-essentials")
        self.assertGreaterEqual(len(chk["collisions"]), 1)
        self.assertGreater(chk["budget"]["total_bundle_tokens"], chk["budget"]["total_skill_md_tokens"])

        # Export curated + ATTRIBUTIONS.md
        exp = export_curated(self.ws, profile_name="curated-all")
        self.assertEqual(exp["exported_count"], 3)
        attr_text = Path(exp["attributions_file"]).read_text(encoding="utf-8")
        self.assertIn("report-writer", attr_text)
        self.assertIn("MIT", attr_text)


if __name__ == "__main__":
    unittest.main()
