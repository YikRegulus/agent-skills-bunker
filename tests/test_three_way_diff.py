"""Tests for 3-way customization: fork base/+custom/, upstream update preservation, 3-way diff, mark-merged, reset."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from agent_skills_bunker.fs_utils import atomic_write_text
from agent_skills_bunker.paths import GLOBAL_CONFIG_ENV, HOME_ENV, WorkspacePaths
from agent_skills_bunker.services.customize_service import customize_skill, diff_skill, mark_merged, reset_custom
from agent_skills_bunker.services.init_service import init_workspace
from agent_skills_bunker.services.intake_service import import_git
from agent_skills_bunker.services.library_service import get_skill_detail, update_upstream


def _git(cwd: Path, *args: str) -> None:
    proc = subprocess.run(
        ["git", *args], cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {args} failed: {proc.stderr or proc.stdout}")


class TestThreeWayDiff(unittest.TestCase):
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

    def test_customize_update_3way_diff_mark_merged_and_reset(self) -> None:
        repo = self.tmp_dir / "repo"
        repo.mkdir()
        _git(repo, "init")
        _git(repo, "config", "user.email", "t@example.com")
        _git(repo, "config", "user.name", "T")
        atomic_write_text(
            repo / "SKILL.md",
            "---\nname: writing-helper\ndescription: Helps write docs\n---\n\nLine A\nLine B\n",
        )
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "v1")

        import_git(self.ws, str(repo))
        fork_res = customize_skill(self.ws, "writing-helper")
        self.assertTrue(fork_res["created"])
        self.assertTrue(self.ws.skill_variant_dir("writing-helper", "base").exists())
        self.assertTrue(self.ws.skill_variant_dir("writing-helper", "custom").exists())

        # Local edit in custom/
        custom_md = self.ws.skill_variant_dir("writing-helper", "custom") / "SKILL.md"
        atomic_write_text(
            custom_md,
            "---\nname: writing-helper\ndescription: Helps write Chinese docs\n---\n\nLine A\nLine B\nCustom Rule C\n",
        )

        # Upstream releases v2
        atomic_write_text(
            repo / "SKILL.md",
            "---\nname: writing-helper\ndescription: Helps write docs\n---\n\nLine A\nLine B (upstream fix)\n",
        )
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "v2")

        upd = update_upstream(self.ws, "writing-helper")
        self.assertTrue(upd["changed"])
        self.assertTrue(upd["upstream_updated"])

        # Verify custom/ was NOT overwritten by upstream update
        self.assertIn("Custom Rule C", custom_md.read_text(encoding="utf-8"))

        # True 3-way diff cleanly separates base->upstream and base->custom
        d3 = diff_skill(self.ws, "writing-helper", mode="3way")
        self.assertTrue(d3["base_to_upstream"]["has_changes"])
        self.assertIn("upstream fix", d3["base_to_upstream"]["files"][0]["diff"])
        self.assertTrue(d3["base_to_custom"]["has_changes"])
        self.assertIn("Custom Rule C", d3["base_to_custom"]["files"][0]["diff"])

        # Mark merged advances base/ and clears upstream_updated
        mm = mark_merged(self.ws, "writing-helper")
        self.assertFalse(mm["upstream_updated"])
        d_after = diff_skill(self.ws, "writing-helper", mode="base-upstream")
        self.assertFalse(d_after["diff"]["has_changes"])

        # Reset custom returns cleanly to upstream
        reset_custom(self.ws, "writing-helper", confirm=True)
        detail = get_skill_detail(self.ws, "writing-helper")
        self.assertEqual(detail["meta"]["active_variant"], "upstream")
        self.assertFalse(self.ws.skill_variant_dir("writing-helper", "custom").exists())


if __name__ == "__main__":
    unittest.main()
