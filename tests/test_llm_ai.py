"""Tests for optional standalone OpenAI-compatible LLM client and AI services using a local mock HTTP server."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest

from agent_skills_bunker.fs_utils import atomic_write_text, read_json
from agent_skills_bunker.llm_client import LLM_API_KEY_ENV, LLM_BASE_URL_ENV, LLM_MODEL_ENV
from agent_skills_bunker.models import SkillBunkerError
from agent_skills_bunker.paths import GLOBAL_CONFIG_ENV, HOME_ENV, WorkspacePaths
from agent_skills_bunker.services.ai_service import (
    ai_analyze_skill,
    ai_compare_skills,
    ai_recommend,
    ai_triage_inbox,
    llm_configure,
    llm_show_config,
    llm_test_connection,
)
from agent_skills_bunker.services.init_service import init_workspace
from agent_skills_bunker.services.library_service import get_skill_detail, import_local


class _MockLLMHandler(BaseHTTPRequestHandler):
    reply_text: str = "OK"
    last_auth: str = ""
    last_body: dict = {}

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        type(self).last_auth = self.headers.get("Authorization", "")
        type(self).last_body = json.loads(raw)

        resp = {
            "id": "chatcmpl-mock",
            "model": type(self).last_body.get("model", "mock-model"),
            "choices": [{"index": 0, "message": {"role": "assistant", "content": type(self).reply_text}}],
            "usage": {"prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70},
        }
        body_bytes = json.dumps(resp, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body_bytes)))
        self.end_headers()
        self.wfile.write(body_bytes)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class TestStandaloneLLMAIService(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)
        self._saved_env = {
            k: os.environ.get(k)
            for k in (GLOBAL_CONFIG_ENV, HOME_ENV, LLM_BASE_URL_ENV, LLM_API_KEY_ENV, LLM_MODEL_ENV)
        }
        os.environ[GLOBAL_CONFIG_ENV] = str(self.tmp_dir / "global_cfg.json")
        for k in (HOME_ENV, LLM_BASE_URL_ENV, LLM_API_KEY_ENV, LLM_MODEL_ENV):
            os.environ.pop(k, None)

        self.vault_dir = self.tmp_dir / "vault"
        init_workspace(self.vault_dir)
        self.ws = WorkspacePaths(root=self.vault_dir)

        self.server = HTTPServer(("127.0.0.1", 0), _MockLLMHandler)
        self.port = self.server.server_port
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        for k, v in self._saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._tmp.cleanup()

    def _add_skill(self, name: str, desc: str) -> None:
        d = self.tmp_dir / f"src_{name}"
        d.mkdir(parents=True, exist_ok=True)
        atomic_write_text(d / "SKILL.md", f"---\nname: {name}\ndescription: {desc}\n---\n\n# {name}\nSteps...\n")
        import_local(self.ws, d)

    def test_llm_config_masking_gitignore_and_all_ai_commands(self) -> None:
        # Unconfigured raises helpful error mentioning both Mode 1 and Mode 2
        with self.assertRaises(SkillBunkerError) as ctx:
            llm_test_connection(self.ws)
        self.assertIn("Option 1", ctx.exception.message)

        # Workspace .gitignore protects config/llm.local.json
        self.assertIn("config/llm.local.json", (self.vault_dir / ".gitignore").read_text(encoding="utf-8"))

        # Configure mock OpenAI-compatible endpoint
        cfg_res = llm_configure(
            self.ws,
            base_url=f"http://127.0.0.1:{self.port}/v1",
            api_key="sk-secret-1234567890",
            model="mock-gpt",
        )
        self.assertEqual(cfg_res["api_key_masked"], "sk-s...7890")
        shown = llm_show_config(self.ws)
        self.assertTrue(shown["configured"])
        self.assertEqual(shown["api_key_masked"], "sk-s...7890")

        # Test connectivity
        _MockLLMHandler.reply_text = "OK"
        ping = llm_test_connection(self.ws)
        self.assertTrue(ping["ok"])
        self.assertEqual(_MockLLMHandler.last_auth, "Bearer sk-secret-1234567890")

        # Import 2 skills for AI analyze, triage, compare, recommend
        self._add_skill("doc-polisher", "Polish workplace memos and executive reports cleanly.")
        self._add_skill("memo-lite", "Shorten workplace memos into quick bullets.")

        # 1. AI Analyze
        _MockLLMHandler.reply_text = (
            "```json\n"
            + json.dumps(
                {
                    "summary": "专业职场文档与高管报告润色助手",
                    "category": "work/writing-docs",
                    "tags": ["writing", "memo", "polish"],
                    "use_when": ["润色周报与高管汇报文档"],
                    "avoid_when": ["编写底层 C++ 驱动代码"],
                    "tech_stack": ["markdown"],
                    "workflow_stage": ["writing", "docs"],
                    "skill_type": "guidelines",
                    "caveats": ["偏正式商务风格"],
                    "should_trigger": ["帮我润色这份给老板看的季度汇报", "把这篇会议纪要改得更专业", "优化这篇项目复盘文案"],
                    "should_not_trigger": ["帮我修一个 Docker 网络报错", "写个 Python 爬虫", "规划去京都旅游"],
                    "task_prompts": [{"name": "memo", "prompt": "润色以下周报", "expected_signals": ["结构清晰"]}],
                    "analysis_markdown": "结构非常清晰，适合直接用于职场文档润色。",
                },
                ensure_ascii=False,
            )
            + "\n```"
        )
        an = ai_analyze_skill(self.ws, "doc-polisher")
        self.assertEqual(an["category"], "work/writing-docs")
        detail = get_skill_detail(self.ws, "doc-polisher")["meta"]
        self.assertEqual(detail["status"], "analyzed")
        self.assertEqual(detail["eval_level"], "L1")
        self.assertEqual(detail["applicability"]["use_when"], ["润色周报与高管汇报文档"])
        ec = read_json(self.ws.skill_reports_dir("doc-polisher") / "eval_cases.json")
        self.assertEqual(len(ec["should_trigger"]), 3)

        # 2. AI Triage (memo-lite is still inbox)
        _MockLLMHandler.reply_text = json.dumps(
            {
                "items": [
                    {
                        "id": "memo-lite",
                        "summary": "极简备忘录要点压缩",
                        "category": "work/writing-docs",
                        "verdict": "reject",
                        "reason": "功能过于单薄，可被 doc-polisher 覆盖",
                    }
                ]
            },
            ensure_ascii=False,
        )
        tri = ai_triage_inbox(self.ws, auto_reject=True)
        self.assertEqual(tri["processed_count"], 1)
        self.assertEqual(get_skill_detail(self.ws, "memo-lite")["meta"]["status"], "rejected")

        # 3. AI Compare --save
        _MockLLMHandler.reply_text = "### 关系判定：`strict_dominance`\n推荐保留 `doc-polisher`。"
        cmp_res = ai_compare_skills(self.ws, ["doc-polisher", "memo-lite"], save_slug="memo-battle")
        saved_md = Path(cmp_res["saved_file"]).read_text(encoding="utf-8")
        self.assertIn("strict_dominance", saved_md)

        # 4. AI Recommend
        _MockLLMHandler.reply_text = "## 推荐小队\n- 槽位 1（文档润色）：推荐 `doc-polisher` [L1]"
        rec = ai_recommend(self.ws, "帮我把季度工作汇报写得更专业")
        self.assertIn("doc-polisher", rec["recommendation_markdown"])


if __name__ == "__main__":
    unittest.main()
