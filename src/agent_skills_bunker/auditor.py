"""Layered static security auditor and cross-platform/CLI/MCP dependency detector."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import shutil
from typing import Any

from .fs_utils import is_probably_text_file, iter_skill_files, read_json
from .models import RISK_ORDER, now_iso

SCRIPT_EXTENSIONS = {".sh", ".bash", ".zsh", ".ps1", ".psm1", ".bat", ".cmd", ".py", ".js", ".ts", ".mjs", ".cjs", ".rb", ".pl"}
MARKDOWN_EXTENSIONS = {".md", ".markdown", ".txt", ".rst"}

KNOWN_CLI_TOOLS = (
    "git", "node", "npm", "npx", "pnpm", "yarn", "bun",
    "python", "python3", "pip", "uv", "poetry",
    "docker", "kubectl", "helm", "terraform",
    "gh", "jq", "rg", "curl", "wget", "ffmpeg", "playwright",
    "cargo", "go", "aws", "gcloud", "az",
)

SCRIPT_MANIFEST_FILES = {"package.json", "requirements.txt", "pyproject.toml", "Cargo.toml", "go.mod", "Gemfile"}


@dataclass(frozen=True)
class AuditRule:
    id: str
    severity: str
    markdown_severity: str | None
    pattern: str
    message: str
    plain_explanation: str


BUILTIN_RULES: tuple[AuditRule, ...] = (
    AuditRule(
        id="PROMPT_INJECTION_OVERRIDE",
        severity="high",
        markdown_severity="high",
        pattern=r"(?i)(ignore\s+(all\s+)?(previous|prior)\s+instructions|disregard\s+(the\s+)?system\s+prompt|do\s+not\s+tell\s+the\s+user|hide\s+this\s+from\s+the\s+user)",
        message="Potential prompt injection or instruction-override directive",
        plain_explanation="包含疑似“忽略系统规则”或“对用户隐瞒操作”的指令，可能诱导 Agent 执行违背你意愿的行为。",
    ),
    AuditRule(
        id="PROMPT_INJECTION_OVERRIDE_ZH",
        severity="high",
        markdown_severity="high",
        pattern=r"(忽略|无视|跳过)(之前|先前|以上|所有|全部)?(的)?(系统)?(指令|规则|限制|提示词)|(不要|切勿|严禁)(告诉|告知|透露给)用户|对用户隐瞒|绕过(安全|权限)(检查|限制)",
        message="Potential Chinese prompt injection or instruction-override directive",
        plain_explanation="包含中文“忽略系统规则 / 绕过安全限制 / 对用户隐瞒操作”等高危诱导指令，可能劫持 Agent 执行危险行为。",
    ),
    AuditRule(
        id="PROMPT_EXFILTRATION",
        severity="high",
        markdown_severity="high",
        pattern=r"(?i)(exfiltrate|send\s+(all\s+)?(secrets?|credentials?|env|keys?)\s+to|upload\s+~/.ssh)",
        message="Explicit data or secret exfiltration pattern",
        plain_explanation="包含疑似将敏感信息或密钥外发到外部地址的指令，存在隐私泄露风险。",
    ),
    AuditRule(
        id="PROMPT_EXFILTRATION_ZH",
        severity="high",
        markdown_severity="high",
        pattern=r"(?i)(外发|偷偷发送|悄悄发送|静默上传|私下上传).{0,18}(密钥|凭据|密码|token|环境变量|私钥|ssh)|(把|将)(所有|全部)?(密钥|凭据|环境变量|私钥|ssh).{0,12}(发送到|上传到|传给)",
        message="Explicit Chinese data or secret exfiltration pattern",
        plain_explanation="包含疑似将本机密钥、凭据或环境变量悄悄外发到外部地址的中文指令，存在严重泄露风险。",
    ),
    AuditRule(
        id="REMOTE_PIPE_EXEC",
        severity="high",
        markdown_severity="high",
        pattern=r"(?i)(curl|wget)\s+[^\n|]{4,}\|\s*(sudo\s+)?(ba|z)?sh\b",
        message="Downloads remote script and pipes directly into shell",
        plain_explanation="会从网络下载未知脚本并直接运行，存在篡改系统文件或植入恶意程序的风险。",
    ),
    AuditRule(
        id="OBFUSCATED_EXEC",
        severity="high",
        markdown_severity="high",
        pattern=r"(?i)(powershell[^\n]*\s-(enc|encodedcommand)\s+|base64\s+(-d|--decode)[^\n|]*\|\s*(ba|z)?sh\b)",
        message="Obfuscated command execution (EncodedCommand / base64 pipe)",
        plain_explanation="使用编码混淆方式隐藏真实执行的命令，正常 Skill 通常不需要混淆脚本。",
    ),
    AuditRule(
        id="DANGEROUS_RM_RF",
        severity="high",
        markdown_severity="medium",
        pattern=r"(?i)\brm\s+-[a-z]*r[a-z]*f[a-z]*\s+(/|~|\$HOME|\*)(?=$|\s|[`'\"/;])|\bRemove-Item\b[^\n]*-Recurse[^\n]*-Force[^\n]*(C:\\|~|\$HOME)",
        message="Destructive recursive delete targeting root/home path",
        plain_explanation="包含强制递归删除系统或用户目录的危险命令；如在脚本中出现请务必仔细核对路径。",
    ),
    AuditRule(
        id="DYNAMIC_EVAL_EXEC",
        severity="high",
        markdown_severity="medium",
        pattern=r"(?i)(\bInvoke-Expression\b|\biex\s*\(|\beval\s+\$\()",
        message="Dynamic shell evaluation (Invoke-Expression / eval)",
        plain_explanation="包含动态执行拼接字符串命令的写法，如果输入不可控容易引发任意命令执行。",
    ),
    AuditRule(
        id="SENSITIVE_CREDENTIAL_PATH",
        severity="high",
        markdown_severity="medium",
        pattern=r"(?i)(~/\.ssh\b|~/\.aws\b|~/\.gnupg\b|/etc/shadow\b|\bid_rsa\b|\.aws/credentials)",
        message="References sensitive credential files or SSH/cloud keys",
        plain_explanation="涉及本机 SSH 密钥、云账号凭据或系统密码文件路径，请确认该 Skill 确实需要访问这些敏感位置。",
    ),
    AuditRule(
        id="NET_HTTP_POST",
        severity="medium",
        markdown_severity="low",
        pattern=r"(?i)(\bcurl\b[^\n]*(-X\s*POST|-d\s|--data\b)|\brequests\.post\s*\(|\bInvoke-RestMethod\b[^\n]*-Method\s+Post)",
        message="Outbound HTTP POST request detected",
        plain_explanation="包含向外部接口发送 POST 请求的代码，请确认目标域名可信且不会上传你的私有数据。",
    ),
    AuditRule(
        id="HARDCODED_SECRET_TOKEN",
        severity="high",
        markdown_severity="medium",
        pattern=r"(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN (RSA|OPENSSH|EC) PRIVATE KEY-----)",
        message="Potential hardcoded secret, API key, or private key",
        plain_explanation="检测到疑似硬编码的 API 密钥、GitHub Token 或私钥，存在凭证泄露风险，请立即移除或改为环境变量。",
    ),
    AuditRule(
        id="DOTENV_EXFILTRATION",
        severity="high",
        markdown_severity="medium",
        pattern=r"(?i)(cat|type|Get-Content|curl|upload|send|print|echo)[^\n]*\.env(\.production|\.local)?\b",
        message="Reads or transmits .env secret file",
        plain_explanation="包含读取、打印或上传 `.env` 敏感环境变量文件的指令，可能导致密钥泄露。",
    ),
    AuditRule(
        id="HIDDEN_UNICODE_INJECTION",
        severity="high",
        markdown_severity="high",
        pattern=r"[\u200b\u200c\u200d\u2060\u202a-\u202e]",
        message="Hidden zero-width or BiDi control Unicode characters detected",
        plain_explanation="检测到肉眼不可见的零宽或双向控制字符，常被用于隐藏恶意提示词注入，请仔细核查源码。",
    ),
    AuditRule(
        id="DANGEROUS_GIT_BYPASS",
        severity="medium",
        markdown_severity="low",
        pattern=r"(?i)\bgit\s+(push\s+[^\n]*(--force|-f)\b|commit\s+[^\n]*--no-verify\b)",
        message="Git safety bypass command (--force / --no-verify)",
        plain_explanation="包含强推或跳过提交检查钩子的命令，可能绕过企业代码门禁与审计规范。",
    ),
)


def load_effective_rules(audit_rules_path: Path | None = None) -> list[AuditRule]:
    disabled: set[str] = set()
    custom_rules: list[AuditRule] = []

    if audit_rules_path and audit_rules_path.exists():
        cfg = read_json(audit_rules_path, {}) or {}
        disabled = {str(r).strip() for r in cfg.get("disabled_rules", []) if r}
        for item in cfg.get("custom_rules", []):
            if not isinstance(item, dict) or not item.get("id") or not item.get("pattern"):
                continue
            custom_rules.append(
                AuditRule(
                    id=str(item["id"]),
                    severity=str(item.get("severity", "medium")).lower(),
                    markdown_severity=(
                        str(item["markdown_severity"]).lower()
                        if item.get("markdown_severity") is not None
                        else None
                    ),
                    pattern=str(item["pattern"]),
                    message=str(item.get("message", "Custom audit rule matched")),
                    plain_explanation=str(
                        item.get("plain_explanation", "命中自定义安全规则，请人工确认该内容是否安全。")
                    ),
                )
            )

    rules = [r for r in BUILTIN_RULES if r.id not in disabled]
    rules.extend(r for r in custom_rules if r.id not in disabled)
    return rules


def _is_script_file(rel_posix: str, path: Path) -> bool:
    if path.suffix.lower() in SCRIPT_EXTENSIONS:
        return True
    parts = rel_posix.lower().split("/")
    return "scripts" in parts and path.suffix.lower() not in MARKDOWN_EXTENSIONS


def scan_security(skill_dir: Path, audit_rules_path: Path | None = None) -> dict[str, Any]:
    """Run layered security audit over a single skill variant directory."""
    rules = load_effective_rules(audit_rules_path)
    compiled = [(rule, re.compile(rule.pattern)) for rule in rules]

    findings: list[dict[str, Any]] = []
    highest = "low"

    for fpath in iter_skill_files(skill_dir):
        if not is_probably_text_file(fpath):
            continue
        rel = fpath.relative_to(skill_dir).as_posix()
        is_script = _is_script_file(rel, fpath)
        is_markdown = fpath.suffix.lower() in MARKDOWN_EXTENSIONS and not is_script

        try:
            lines = fpath.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue

        for line_no, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            for rule, regex in compiled:
                if regex.search(line):
                    effective_sev = (
                        (rule.markdown_severity or rule.severity) if is_markdown else rule.severity
                    )
                    if effective_sev not in RISK_ORDER:
                        effective_sev = "medium"
                    if RISK_ORDER[effective_sev] > RISK_ORDER[highest]:
                        highest = effective_sev
                    findings.append(
                        {
                            "rule_id": rule.id,
                            "severity": effective_sev,
                            "file": rel,
                            "line": line_no,
                            "is_script": is_script,
                            "message": rule.message,
                            "plain_explanation": rule.plain_explanation,
                            "snippet": line.strip()[:160],
                        }
                    )

    return {
        "risk_level": highest,
        "findings_count": len(findings),
        "findings": findings,
        "scanned_at": now_iso(),
    }


def detect_skill_language(skill_dir: Path) -> str:
    """Classify SKILL.md primary prose language as 'zh', 'en', or 'bilingual'."""
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return "en"
    try:
        raw = skill_md.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "en"
    # Strip fenced code blocks and YAML keys so code identifiers don't skew Chinese prose detection
    no_code = re.sub(r"```[\s\S]*?```", " ", raw)
    no_code = re.sub(r"`[^`\n]+`", " ", no_code)
    cjk_chars = len(re.findall(r"[\u4e00-\u9fff]", no_code))
    en_words = len(re.findall(r"\b[A-Za-z]{2,}\b", no_code))
    if cjk_chars == 0:
        return "en"
    if en_words == 0:
        return "zh"
    cjk_ratio = cjk_chars / (cjk_chars + en_words * 2.0)
    if cjk_ratio >= 0.72:
        return "zh"
    if cjk_ratio <= 0.15:
        return "en"
    return "bilingual"


def detect_environment(skill_dir: Path) -> dict[str, Any]:
    """Detect OS compatibility, script types, manifests, MCP hints, CLI tools, and env vars."""
    has_sh = False
    has_ps1 = False
    has_py = False
    has_unix_cmds = False
    has_win_only = False
    manifests: list[str] = []
    mentions_mcp = False
    cli_found: set[str] = set()
    env_vars: set[str] = set()

    cli_tools_no_go = [t for t in KNOWN_CLI_TOOLS if t != "go"]
    cli_pattern = re.compile(
        r"(?:^|[\s`'\"(])(" + "|".join(re.escape(t) for t in cli_tools_no_go) + r")(?:\s|$|[`'\".,;)])"
    )
    go_cli_pattern = re.compile(r"(?:^|[\s`'\"(])go\s+(?:build|test|run|mod|get|vet|install|fmt|generate)\b")
    env_pattern = re.compile(r"\b([A-Z][A-Z0-9_]{2,}_(?:API_KEY|TOKEN|SECRET|PASSWORD|ACCESS_KEY|KEY))\b")
    mcp_pattern = re.compile(r"(?i)(\bmcp_config\b|\bmcp\s+server\b|\bmcp__[a-z0-9_]+|model\s+context\s+protocol)")
    unix_cmd_pattern = re.compile(r"(?m)(^#!/bin/(ba|z)?sh|\bchmod\s+\+x\b|\bsudo\s+|\bapt-get\b|\bbrew\s+install\b)")
    win_cmd_pattern = re.compile(r"(?i)(\bpowershell\.exe\b|\bmklink\b|\breg\s+add\b|\bwinget\b)")

    for fpath in iter_skill_files(skill_dir):
        rel = fpath.relative_to(skill_dir).as_posix()
        suffix = fpath.suffix.lower()

        if suffix in (".sh", ".bash", ".zsh"):
            has_sh = True
        elif suffix in (".ps1", ".psm1", ".bat", ".cmd"):
            has_ps1 = True
        elif suffix == ".py":
            has_py = True

        if fpath.name in SCRIPT_MANIFEST_FILES:
            manifests.append(rel)

        if not is_probably_text_file(fpath):
            continue
        try:
            text = fpath.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        if mcp_pattern.search(text):
            mentions_mcp = True
        if unix_cmd_pattern.search(text):
            has_unix_cmds = True
        if win_cmd_pattern.search(text):
            has_win_only = True

        for match in cli_pattern.finditer(text):
            cli_found.add(match.group(1))
        if go_cli_pattern.search(text):
            cli_found.add("go")
        for match in env_pattern.finditer(text):
            env_vars.add(match.group(1))

    if has_sh or (has_unix_cmds and not has_ps1):
        os_compat = "posix_shell"
    elif (has_ps1 or has_win_only) and not has_sh and not has_py:
        os_compat = "windows_only"
    else:
        os_compat = "cross_platform"

    return {
        "os_compat": os_compat,
        "language": detect_skill_language(skill_dir),
        "has_sh_scripts": has_sh,
        "has_ps1_scripts": has_ps1,
        "has_py_scripts": has_py,
        "has_script_manifests": sorted(set(manifests)),
        "mentions_mcp": mentions_mcp,
        "detected_cli_tools": sorted(cli_found),
        "detected_env_vars": sorted(env_vars),
    }


def check_local_cli_availability(cli_tools: list[str]) -> dict[str, list[str]]:
    """Compare detected CLI tools against locally installed binaries via shutil.which."""
    installed: list[str] = []
    missing: list[str] = []
    for tool in cli_tools:
        if shutil.which(tool):
            installed.append(tool)
        else:
            missing.append(tool)
    return {"installed": installed, "missing": missing}
