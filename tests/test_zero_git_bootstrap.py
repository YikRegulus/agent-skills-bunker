"""Tests for zero-install skill_bunker.py, nested ./vault/ discovery & mount sharing, local .zip import, zero-Git GitHub ZIP fallback, and root meta-skill parity."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile

from agent_skills_bunker.fs_utils import atomic_write_text
from agent_skills_bunker.paths import GLOBAL_CONFIG_ENV, HOME_ENV, WorkspacePaths, resolve_workspace
from agent_skills_bunker.services.activate_service import activate_skill, deactivate_skill
from agent_skills_bunker.services.deploy_service import deploy_skill, list_installed, target_add
from agent_skills_bunker.services.init_service import init_workspace
from agent_skills_bunker.services.intake_service import (
    import_git,
    import_local,
    import_text,
    import_url,
    scan_git,
)
from agent_skills_bunker.services.library_service import update_meta
from agent_skills_bunker.services.trash_service import backup_vault
from agent_skills_bunker.templates import META_SKILLS


def _build_zip_bytes(entries: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for path_in_zip, content in entries.items():
            zf.writestr(path_in_zip, content.encode("utf-8"))
    return buf.getvalue()


class _MockGitHubZipHandler(BaseHTTPRequestHandler):
    zip_payload: bytes = b""

    def do_GET(self) -> None:  # noqa: N802
        if self.path.endswith("/archive/refs/heads/main.zip"):
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Length", str(len(type(self).zip_payload)))
            self.end_headers()
            self.wfile.write(type(self).zip_payload)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class TestZeroGitBootstrap(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)
        self._saved_env = {
            k: os.environ.get(k)
            for k in (GLOBAL_CONFIG_ENV, HOME_ENV, "SKILL_BUNKER_GITHUB_ARCHIVE_BASE")
        }
        os.environ[GLOBAL_CONFIG_ENV] = str(self.tmp_dir / "global_cfg.json")
        os.environ.pop(HOME_ENV, None)
        os.environ.pop("SKILL_BUNKER_GITHUB_ARCHIVE_BASE", None)

    def tearDown(self) -> None:
        for k, v in self._saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._tmp.cleanup()

    def test_root_launcher_and_meta_skills_parity(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        launcher_py = repo_root / "skill_bunker.py"
        self.assertTrue(launcher_py.is_file())
        self.assertFalse((repo_root / "run.py").exists())
        self.assertTrue((repo_root / "AGENTS.md").is_file())
        self.assertTrue((repo_root / "CLAUDE.md").is_file())

        proc = subprocess.run(
            [sys.executable, str(launcher_py), "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        self.assertIn("skill-bunker ", proc.stdout)

        # All 3 root .agents/skills/bunker-*/SKILL.md match templates.META_SKILLS
        for name, expected in META_SKILLS.items():
            p = repo_root / ".agents" / "skills" / name / "SKILL.md"
            self.assertTrue(p.is_file(), f"Missing root meta-skill: {p}")
            self.assertEqual(p.read_text(encoding="utf-8").replace("\r\n", "\n"), expected.replace("\r\n", "\n"))

    def test_nested_vault_auto_discovery_and_zero_switch_activation(self) -> None:
        # Simulate an unzipped release folder with skill_bunker.py + .agents/skills/bunker-*
        unzip_dir = self.tmp_dir / "skill-bunker-unzipped"
        (unzip_dir / ".agents" / "skills" / "bunker-intake").mkdir(parents=True)
        atomic_write_text(unzip_dir / "skill_bunker.py", "# mock launcher\n")
        atomic_write_text(unzip_dir / ".agents" / "skills" / "bunker-intake" / "SKILL.md", "---\nname: bunker-intake\ndescription: x\n---\n")

        vault_dir = unzip_dir / "vault"
        init_workspace(vault_dir)

        # Opening unzip_dir automatically discovers unzip_dir/vault!
        ws = resolve_workspace(cwd=unzip_dir)
        self.assertEqual(ws.root, vault_dir.resolve())
        # Trial activation mounts into unzip_dir/.agents/skills so user never switches IDE windows!
        self.assertEqual(ws.agents_skills_dir, (unzip_dir / ".agents" / "skills").resolve())

        src = self.tmp_dir / "demo_skill"
        src.mkdir()
        atomic_write_text(src / "SKILL.md", "---\nname: office-helper\ndescription: Helps write reports\n---\n# Body\n")
        import_local(ws, src)

        act = activate_skill(ws, "office-helper")
        self.assertEqual(Path(act["mount_path"]), (unzip_dir / ".agents" / "skills" / "office-helper").resolve())
        self.assertTrue(Path(act["mount_path"]).exists())

        deactivate_skill(ws, all_skills=True)
        self.assertFalse(Path(act["mount_path"]).exists())
        self.assertTrue((unzip_dir / ".agents" / "skills" / "bunker-intake" / "SKILL.md").is_file())

    def test_import_local_zip_single_and_multi(self) -> None:
        vault = self.tmp_dir / "vault"
        init_workspace(vault)
        ws = WorkspacePaths(root=vault)

        # Single-skill zip
        z1 = self.tmp_dir / "single.zip"
        z1.write_bytes(
            _build_zip_bytes(
                {
                    "my-bundle/SKILL.md": "---\nname: zip-solo\ndescription: Imported from local zip\nlicense: MIT\n---\nBody\n",
                }
            )
        )
        r1 = import_local(ws, z1)
        self.assertEqual(r1["id"], "zip-solo")
        self.assertEqual(r1["license"], "MIT")

        # Multi-skill zip with --all
        z2 = self.tmp_dir / "multi.zip"
        z2.write_bytes(
            _build_zip_bytes(
                {
                    "pack/skills/one/SKILL.md": "---\nname: zip-one\ndescription: One\n---\nOne\n",
                    "pack/skills/two/SKILL.md": "---\nname: zip-two\ndescription: Two\n---\nTwo\n",
                }
            )
        )
        r2 = import_local(ws, z2, import_all=True)
        self.assertEqual(r2["imported_count"], 2)

    def test_zero_git_github_zip_fallback(self) -> None:
        vault = self.tmp_dir / "vault"
        init_workspace(vault)
        ws = WorkspacePaths(root=vault)

        _MockGitHubZipHandler.zip_payload = _build_zip_bytes(
            {
                "awesome-skills-main/LICENSE": "MIT License\nPermission is hereby granted, free of charge...",
                "awesome-skills-main/skills/travel-plan/SKILL.md": "---\nname: travel-plan\ndescription: Plan travel trips\n---\nTravel body\n",
                "awesome-skills-main/skills/budget-calc/SKILL.md": "---\nname: budget-calc\ndescription: Plan personal budgets\n---\nBudget body\n",
            }
        )
        server = HTTPServer(("127.0.0.1", 0), _MockGitHubZipHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            os.environ["SKILL_BUNKER_GITHUB_ARCHIVE_BASE"] = f"http://127.0.0.1:{server.server_port}"
            with patch("agent_skills_bunker.services.library_service.shutil.which", return_value=None):
                scanned = scan_git(ws, "https://github.com/demo-org/awesome-skills")
                self.assertEqual(scanned["count"], 2)

                # Import single subpath via GitHub tree URL without git installed!
                res = import_url(ws, "https://github.com/demo-org/awesome-skills/tree/main/skills/travel-plan")
                self.assertEqual(res["imported_count"], 1)
                self.assertEqual(res["imported"][0]["id"], "travel-plan")
                self.assertEqual(res["imported"][0]["license"], "MIT")

                # Batch import remaining
                res_all = import_git(ws, "https://github.com/demo-org/awesome-skills", import_all=True)
                self.assertEqual(res_all["imported_count"], 1)
                self.assertEqual(res_all["imported"][0]["id"], "budget-calc")
        finally:
            server.shutdown()
            server.server_close()

    def test_import_text_pin_pairs_installed_and_secret_free_backup(self) -> None:
        vault = self.tmp_dir / "vault_extras"
        init_workspace(vault)
        ws = WorkspacePaths(root=vault)

        # Pasted plain text without frontmatter gets auto-wrapped cleanly
        r_txt = import_text(
            ws,
            "# Meeting Notes Polisher\nTurn messy transcripts into crisp bullet decisions.",
            name="meeting-polisher",
            description="Turn raw meeting notes into structured summaries.",
            category="work/writing-docs",
        )
        self.assertEqual(r_txt["id"], "meeting-polisher")

        # Update pinned, pairs_with, conflicts_with -> auto-refreshes catalog.json!
        update_meta(
            ws,
            "meeting-polisher",
            summary="把杂乱会议记录整理成清晰纪要和待办",
            pinned=True,
            pairs_with=["docx"],
            conflicts_with=["old-memo"],
        )
        catalog_text = ws.catalog_json.read_text(encoding="utf-8")
        self.assertIn("meeting-polisher", catalog_text)
        self.assertIn("把杂乱会议记录整理成清晰纪要和待办", catalog_text)

        # Deploy to custom target & verify reverse lookup `installed` + live catalog badge
        tgt_dir = self.tmp_dir / "my_proj" / ".agents" / "skills"
        target_add(ws, "my-proj", [str(tgt_dir)])
        deploy_skill(ws, "meeting-polisher", "my-proj")
        ins = list_installed(ws, target_alias="my-proj")
        self.assertEqual(ins["target_count"], 1)
        self.assertEqual(ins["targets"][0]["skill_count"], 1)
        self.assertIn("my-proj", ws.catalog_json.read_text(encoding="utf-8"))

        # Secret-free backup excludes config/llm.local.json and includes RESTORE_CHECKLIST.md
        atomic_write_text(ws.config_dir / "llm.local.json", '{"api_key": "sk-SUPER-SECRET"}\n')
        bk = backup_vault(ws)
        with zipfile.ZipFile(bk["backup_path"], "r") as zf:
            names = zf.namelist()
            self.assertIn("RESTORE_CHECKLIST.md", names)
            self.assertNotIn("vault/config/llm.local.json", names)
            self.assertNotIn("vault/config/targets.local.json", names)
            self.assertIn("vault/library/meeting-polisher/meta.json", names)


if __name__ == "__main__":
    unittest.main()
