"""Regression tests for strict dual-window recommender boundaries and shallow scan-project guardrails."""

from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from agent_skills_bunker import cli
from agent_skills_bunker.services.deploy_service import SCAN_PROJECT_BOUNDARY_NOTICE, scan_project
from agent_skills_bunker.templates import META_SKILLS, WORKSPACE_AGENTS_MD

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestRecommenderBoundary(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="bunker_boundary_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _build_sample_project(self) -> tuple[Path, str]:
        proj = self.tmp_dir / "sample-target-app"
        proj.mkdir(parents=True)
        (proj / "pyproject.toml").write_text(
            '[project]\nname = "sample-app"\ndependencies = ["fastapi"]\n\n'
            '[project.scripts]\nsample-cli = "sample_app.cli:main"\n',
            encoding="utf-8",
        )
        web_dir = proj / "web"
        web_dir.mkdir()
        (web_dir / "package.json").write_text(
            json.dumps(
                {
                    "name": "sample-web",
                    "dependencies": {"react": "^19.0.0"},
                    "devDependencies": {"vite": "^6.0.0", "tailwindcss": "^4.0.0"},
                }
            ),
            encoding="utf-8",
        )
        (proj / "tests").mkdir()
        (proj / "docs").mkdir()
        (proj / "Dockerfile").write_text("FROM python:3.12-slim\n", encoding="utf-8")
        wf_dir = proj / ".github" / "workflows"
        wf_dir.mkdir(parents=True)
        (wf_dir / "ci.yml").write_text("name: CI\n", encoding="utf-8")

        canary = "CANARY_SECRET_SOURCE_DO_NOT_READ_98765"
        src_dir = proj / "src"
        src_dir.mkdir()
        (src_dir / "secret_business.py").write_text(f'TOKEN = "{canary}"\n', encoding="utf-8")
        return proj, canary

    def test_recommender_meta_skill_synced_with_template(self) -> None:
        skill_path = REPO_ROOT / ".agents" / "skills" / "bunker-dispatch" / "SKILL.md"
        disk_text = skill_path.read_text(encoding="utf-8").strip()
        template_text = META_SKILLS["bunker-dispatch"].strip()
        self.assertEqual(disk_text, template_text)

        for clause in ("scan-project", "严禁对目标项目路径调用读文件", "演进路线图", "/learn"):
            self.assertIn(clause, disk_text)

    def test_agents_md_claude_md_and_templates_have_boundary(self) -> None:
        agents_text = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        claude_text = (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")

        for text in (agents_text, WORKSPACE_AGENTS_MD):
            self.assertIn("scan-project", text)
            self.assertIn("严禁", text)
            self.assertIn("演进路线图", text)
            self.assertIn("/learn", text)

        self.assertIn("scan-project", claude_text)
        self.assertIn("NEVER read target project source files", claude_text)
        self.assertIn("evolution/refactoring roadmaps", claude_text)

    def test_scan_project_boundary_notice_shallow_signals_and_zero_source_read(self) -> None:
        proj, canary = self._build_sample_project()
        res = scan_project(proj)

        self.assertEqual(res["bunker_boundary_notice"], SCAN_PROJECT_BOUNDARY_NOTICE)
        self.assertTrue(res["bunker_boundary_notice"].startswith("SHALLOW_SCAN_ONLY"))

        for tech in ("python", "fastapi", "node", "react", "vite", "tailwindcss", "docker", "github-actions"):
            self.assertIn(tech, res["tech_stack"])

        for sig in ("web-frontend", "backend-api", "cli-tool", "tests", "ci-cd", "containers", "docs"):
            self.assertIn(sig, res["project_signals"])

        for d in ("docs", "src", "tests", "web"):
            self.assertIn(d, res["top_level_dirs"])

        serialized = json.dumps(res, ensure_ascii=False)
        self.assertNotIn(canary, serialized)

    def test_cli_scan_project_includes_boundary_notice(self) -> None:
        proj, canary = self._build_sample_project()

        buf_text = io.StringIO()
        with redirect_stdout(buf_text):
            rc_text = cli.main(["scan-project", str(proj)])
        self.assertEqual(rc_text, 0)
        out_text = buf_text.getvalue()
        self.assertIn("SHALLOW_SCAN_ONLY", out_text)
        self.assertIn("Signals", out_text)
        self.assertNotIn(canary, out_text)

        buf_json = io.StringIO()
        with redirect_stdout(buf_json):
            rc_json = cli.main(["scan-project", str(proj), "--json"])
        self.assertEqual(rc_json, 0)
        parsed = json.loads(buf_json.getvalue())
        self.assertTrue(parsed["bunker_boundary_notice"].startswith("SHALLOW_SCAN_ONLY"))
        self.assertIn("web-frontend", parsed["project_signals"])
        self.assertNotIn(canary, buf_json.getvalue())


if __name__ == "__main__":
    unittest.main()
