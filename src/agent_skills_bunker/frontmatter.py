"""Zero-dependency SKILL.md YAML frontmatter parser and validator."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Any


@dataclass
class FrontmatterResult:
    name: str
    description: str
    license: str
    extra: dict[str, Any] = field(default_factory=dict)
    body: str = ""
    raw_text: str = ""
    warnings: list[str] = field(default_factory=list)


def _unquote(value: str) -> str:
    val = value.strip()
    if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
        inner = val[1:-1]
        if val[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\")
        else:
            inner = inner.replace("''", "'")
        return inner
    return val


def _parse_inline_list(value: str) -> list[str]:
    inner = value.strip()[1:-1].strip()
    if not inner:
        return []
    parts = [p.strip() for p in inner.split(",")]
    return [_unquote(p) for p in parts if p]


def parse_simple_yaml(yaml_text: str) -> dict[str, Any]:
    """Parse common SKILL.md YAML frontmatter constructs without third-party PyYAML."""
    lines = yaml_text.splitlines()
    data: dict[str, Any] = {}
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue

        match = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if not match:
            i += 1
            continue

        key = match.group(1)
        rest = match.group(2).strip()

        # Block scalar: >, >-, >+, |, |-, |+
        if rest in (">", ">-", ">+", "|", "|-", "|+"):
            is_folded = rest.startswith(">")
            block_lines: list[str] = []
            i += 1
            base_indent: int | None = None
            while i < n:
                sub = lines[i]
                if not sub.strip():
                    block_lines.append("")
                    i += 1
                    continue
                indent = len(sub) - len(sub.lstrip(" "))
                if indent == 0:
                    break
                if base_indent is None:
                    base_indent = indent
                block_lines.append(sub[min(indent, base_indent) :])
                i += 1
            # Strip trailing blank lines for standard chomping
            while block_lines and block_lines[-1] == "":
                block_lines.pop()
            if is_folded:
                paragraphs: list[str] = []
                buf: list[str] = []
                for bl in block_lines:
                    if bl == "":
                        if buf:
                            paragraphs.append(" ".join(buf))
                            buf = []
                    else:
                        buf.append(bl.strip())
                if buf:
                    paragraphs.append(" ".join(buf))
                data[key] = "\n\n".join(paragraphs)
            else:
                data[key] = "\n".join(block_lines)
            continue

        # Empty value followed by indented list or nested map
        if rest == "":
            i += 1
            list_items: list[str] = []
            map_items: dict[str, str] = {}
            while i < n:
                sub = lines[i]
                if not sub.strip() or sub.strip().startswith("#"):
                    i += 1
                    continue
                indent = len(sub) - len(sub.lstrip(" "))
                if indent == 0:
                    break
                sub_s = sub.strip()
                if sub_s.startswith("- "):
                    list_items.append(_unquote(sub_s[2:]))
                elif ":" in sub_s:
                    mk, mv = sub_s.split(":", 1)
                    map_items[mk.strip()] = _unquote(mv)
                i += 1
            if list_items:
                data[key] = list_items
            elif map_items:
                data[key] = map_items
            else:
                data[key] = ""
            continue

        # Inline list
        if rest.startswith("[") and rest.endswith("]"):
            data[key] = _parse_inline_list(rest)
            i += 1
            continue

        # Scalar value (check if multi-line continuation follows with indentation)
        val_parts = [_unquote(rest)]
        i += 1
        while i < n:
            sub = lines[i]
            if not sub.strip():
                break
            indent = len(sub) - len(sub.lstrip(" "))
            if indent > 0 and not sub.strip().startswith("-"):
                val_parts.append(sub.strip())
                i += 1
            else:
                break
        data[key] = " ".join(val_parts).strip()

    return data


def parse_skill_markdown_text(raw_text: str) -> FrontmatterResult:
    cleaned = raw_text.lstrip("\ufeff")
    normalized = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    warnings: list[str] = []

    fm_data: dict[str, Any] = {}
    body = normalized

    if normalized.startswith("---\n") or normalized.startswith("--- \n"):
        end_match = re.search(r"\n---\s*(?:\n|$)", normalized[4:])
        if end_match:
            yaml_block = normalized[4 : 4 + end_match.start()]
            body = normalized[4 + end_match.end() :]
            fm_data = parse_simple_yaml(yaml_block)
            if re.search(r"(?im)^hooks\s*:", yaml_block):
                warnings.append("Frontmatter declares `hooks:` block; nested YAML hooks should be audited manually.")
        else:
            warnings.append("Unclosed YAML frontmatter block in SKILL.md.")
    else:
        warnings.append("Missing YAML frontmatter block (--- ... ---) in SKILL.md.")

    name = str(fm_data.get("name", "") or "").strip()
    description = str(fm_data.get("description", "") or "").strip()
    license_val = str(fm_data.get("license", "") or "").strip()

    if not name:
        warnings.append("Frontmatter is missing required field `name`.")
    if not description:
        warnings.append("Frontmatter is missing required field `description`.")

    extra = {k: v for k, v in fm_data.items() if k not in ("name", "description", "license")}
    return FrontmatterResult(
        name=name,
        description=description,
        license=license_val,
        extra=extra,
        body=body.strip(),
        raw_text=normalized,
        warnings=warnings,
    )


def parse_skill_md(path: Path) -> FrontmatterResult:
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_skill_markdown_text(text)
