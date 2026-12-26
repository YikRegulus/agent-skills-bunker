"""Tests for intake (local, git --scan/--all, URL parsing, ingest --from), dedup, naming collision, license, check-updates, prune, wishlist, and catalog-brief."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from agent_skills_bunker.fs_utils import atomic_write_text
from agent_skills_bunker.models import DuplicateSkillError
from agent_skills_bunker.paths import GLOBAL_CONFIG_ENV, HOME_ENV, WorkspacePaths
from agent_skills_bunker.services.init_service import init_workspace
from agent_skills_bunker.services.intake_service import (
    add_skill,
    create_new_skill,
    import_git,
    import_local,
    ingest_skills,
    parse_url_source,
    scan_git,
)
from agent_skills_bunker.services.library_service import (
    check_updates,
    export_catalog_brief,
    update_meta,
)


def _git(cwd: Path, *args: str) -> None:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {args} failed: {proc.stderr or proc.stdout}")


class TestIntakeAndDedup(unittest.TestCase):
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

    def _make_local_skill(self, folder: Path, name: str, body: str, license_text: str | None = None) -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        atomic_write_text(
            folder / "SKILL.md",
            f"---\nname: {name}\ndescription: Helps with {name}\n---\n\n{body}\n",
        )
        if license_text:
            atomic_write_text(folder / "LICENSE", license_text)
        return folder

    def test_dedup_short_name_collision_and_license(self) -> None:
        s1 = self._make_local_skill(
            self.tmp_dir / "src1",
            "code-review",
            "Review PRs thoroughly.",
            "MIT License\nPermission is hereby granted, free of charge...",
        )
        r1 = import_local(self.ws, s1)
        self.assertEqual(r1["id"], "code-review")
        self.assertEqual(r1["license"], "MIT")

        # Duplicate content (even with CRLF differences) raises DuplicateSkillError
        s1_dup = self.tmp_dir / "src1_dup"
        s1_dup.mkdir()
        (s1_dup / "SKILL.md").write_bytes((s1 / "SKILL.md").read_bytes().replace(b"\n", b"\r\n"))
        (s1_dup / "LICENSE").write_bytes((s1 / "LICENSE").read_bytes())
        with self.assertRaises(DuplicateSkillError) as ctx:
            import_local(self.ws, s1_dup)
        self.assertEqual(ctx.exception.details["duplicate_of"], "code-review")

        # Same name, different content -> auto-suffixed
        s2 = self._make_local_skill(self.tmp_dir / "src2", "code-review", "Completely different security review flow.")
        r2 = import_local(self.ws, s2)
        self.assertEqual(r2["id"], "code-review-2")

    def test_git_scan_batch_import_and_check_updates(self) -> None:
        # Create a local git repo with 2 skills
        repo = self.tmp_dir / "upstream_repo"
        repo.mkdir()
        _git(repo, "init")
        _git(repo, "config", "user.email", "test@example.com")
        _git(repo, "config", "user.name", "Test")
        atomic_write_text(repo / "LICENSE", "Apache License\nVersion 2.0, January 2004")
        self._make_local_skill(repo / "skills" / "alpha", "alpha-skill", "Alpha instructions v1.")
        self._make_local_skill(repo / "skills" / "beta", "beta-skill", "Beta instructions v1.")
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "init skills")

        # Scan preview
        scanned = scan_git(self.ws, str(repo))
        self.assertEqual(scanned["count"], 2)

        # Batch import all
        imp = import_git(self.ws, str(repo), import_all=True)
        self.assertEqual(imp["imported_count"], 2)
        self.assertEqual(imp["imported"][0]["license"], "Apache-2.0")

        # Check updates -> none yet
        upd0 = check_updates(self.ws)
        self.assertEqual(upd0["updates_count"], 0)

        # Push new commit to repo -> check_updates detects it via git ls-remote
        atomic_write_text(
            repo / "skills" / "alpha" / "SKILL.md",
            "---\nname: alpha-skill\ndescription: Helps with alpha\n---\n\nAlpha instructions v2!\n",
        )
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "v2 alpha")

        upd1 = check_updates(self.ws, skill_id="alpha-skill")
        self.assertEqual(upd1["updates_count"], 1)

    def test_url_parser_variants(self) -> None:
        t = parse_url_source("https://github.com/vercel-labs/agent-skills/tree/main/skills/react")
        self.assertEqual(t["kind"], "github_tree")
        self.assertEqual(t["ref"], "main")
        self.assertEqual(t["subpath"], "skills/react")

        b = parse_url_source("https://github.com/org/repo/blob/main/skills/foo/SKILL.md")
        self.assertEqual(b["kind"], "github_blob")
        self.assertEqual(b["raw_url"], "https://raw.githubusercontent.com/org/repo/main/skills/foo/SKILL.md")

        r = parse_url_source("https://github.com/org/repo")
        self.assertEqual(r["kind"], "github_repo")

    def test_ingest_from_external_dir_and_unified_add(self) -> None:
        ext_dir = self.tmp_dir / "old_global"
        self._make_local_skill(ext_dir / "legacy-helper", "legacy-helper", "Old global skill.")
        res_ing = ingest_skills(self.ws, from_path=ext_dir)
        self.assertEqual(res_ing["imported_count"], 1)

        # Unified add_skill auto-detects local dir and text
        w_skill = self._make_local_skill(self.tmp_dir / "wished_skill", "wished-skill", "Wished skill content.")
        r_add = add_skill(self.ws, str(w_skill), category="work/research-info")
        self.assertEqual(r_add["id"], "wished-skill")

        create_new_skill(self.ws, "my-original", description="Original skill", category="work/research-info")
        brief = export_catalog_brief(self.ws)
        self.assertEqual(brief["skill_count"], 3)


if __name__ == "__main__":
    unittest.main()
