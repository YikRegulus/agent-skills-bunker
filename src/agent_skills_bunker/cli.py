"""Streamlined CLI entry point for skill-bunker (`skill-bunker` / `python -m agent_skills_bunker`)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from . import __version__
from .analyzer import compute_budget, detect_collisions
from .fs_utils import read_json
from .models import EXIT_ERROR, EXIT_OK, SkillBunkerError, active_variant_section
from .paths import resolve_workspace
from .services.activate_service import activate_skill, deactivate_skill, list_active
from .services.bundle_service import export_enterprise_bundle, import_enterprise_bundle
from .services.compare_service import compare_skills, list_comparisons, supersede_skill
from .services.customize_service import customize_skill, diff_skill, mark_merged, reset_custom
from .services.deploy_service import (
    deploy_profile,
    deploy_skill,
    list_installed,
    pull_back,
    scan_project,
    sync_deployments,
    target_add,
    target_add_project,
    target_delete,
    target_init,
    target_list,
    undeploy_skill,
)
from .services.doctor_service import run_doctor
from .services.editor_service import apply_bilingual_wrapper
from .services.governance_service import (
    get_policy,
    list_audit_events,
    run_ci_check,
    update_governance,
    update_policy,
)
from .services.index_service import load_all_metas, rebuild_index
from .services.init_service import (
    create_demo_workspace,
    init_workspace,
    show_workspace_status,
    use_workspace,
)
from .services.intake_service import add_skill, create_new_skill, ingest_skills
from .services.library_service import (
    audit_skill,
    check_updates,
    export_catalog_brief,
    get_skill_detail,
    list_skills,
    review_risk,
    update_meta,
    update_upstream,
)
from .services.profile_service import (
    check_profile,
    create_profile,
    delete_profile,
    edit_profile,
    export_curated,
    init_enterprise_profiles,
    list_profiles,
    resolve_profile,
)
from .services.recommend_service import recommend_for_scenario
from .services.trash_service import (
    delete_skill,
    empty_trash,
    restore_from_trash,
    restore_vault,
    trash_list,
    backup_vault,
)
from .templates import default_bunker_config


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _emit(payload: Any, *, as_json: bool, text: str | None = None) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif text is not None:
        print(text)
    else:
        print(json.dumps(payload, indent=2, ensure_ascii=False))


def _split_csv(val: str | None) -> list[str] | None:
    if val is None:
        return None
    return [x.strip() for x in val.split(",") if x.strip()]


def _build_parser() -> argparse.ArgumentParser:
    root_common = argparse.ArgumentParser(add_help=False)
    root_common.add_argument("--workspace", "-w", default=None, help="Explicit skill-bunker workspace directory")
    root_common.add_argument("--json", dest="as_json", action="store_true", default=False, help="Output machine-readable JSON")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--workspace", "-w", default=argparse.SUPPRESS, help="Explicit skill-bunker workspace directory")
    common.add_argument("--json", dest="as_json", action="store_true", default=argparse.SUPPRESS, help="Output machine-readable JSON")

    parser = argparse.ArgumentParser(
        prog="skill-bunker",
        description="Agent Skills 调度台 — Zero-dependency AI Agent Skill vault, auditor, customizer, and deployer",
        parents=[root_common],
    )
    parser.add_argument("--version", "-V", action="version", version=f"skill-bunker {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    # Workspace lifecycle
    p_init = sub.add_parser("init", parents=[common], help="Initialize a skill-bunker workspace")
    p_init.add_argument("directory", nargs="?", default=None, help="Target vault folder (defaults to ./vault)")
    p_init.add_argument("--set-default", action="store_true", help="Save this vault as default in ~/.skill-bunker/config.json")
    p_init.add_argument("--git", action="store_true", help="Initialize a standalone Git repository inside the vault")
    p_init.add_argument("--force", action="store_true", help="Overwrite default templates/configs if they exist")

    p_ws = sub.add_parser("workspace", parents=[common], help="Inspect or switch default workspace")
    ws_sub = p_ws.add_subparsers(dest="ws_cmd", required=True)
    ws_sub.add_parser("show", parents=[common], help="Show active and default workspace paths")
    p_ws_use = ws_sub.add_parser("use", parents=[common], help="Switch default workspace")
    p_ws_use.add_argument("directory")

    p_demo = sub.add_parser("demo", parents=[common], help="Create a 10-second demo workspace with 3 synthetic skills")
    p_demo.add_argument("directory", nargs="?", default="./skill-bunker-demo")
    p_demo.add_argument("--set-default", action="store_true")

    # Unified intake
    p_add = sub.add_parser("add", parents=[common], help="Add skill(s) from URL, Git repo, skills.sh, local path/.zip, npx, or --text")
    p_add.add_argument("source", nargs="?", default=None, help="URL, Git repo, skills.sh link, local dir/.zip, or owner/repo@skill")
    p_add.add_argument("--scan", action="store_true", help="Preview skills in a Git repo without importing")
    p_add.add_argument("--text", default=None, help="Inline text or SKILL.md content")
    p_add.add_argument("--file", dest="file_path", default=None, help="Read skill text from a file")
    p_add.add_argument("--subpath", default=None)
    p_add.add_argument("--ref", default=None)
    p_add.add_argument("--skill", dest="skills", default=None, help="Comma-separated skill names to import from repo")
    p_add.add_argument("--all", dest="import_all", action="store_true", help="Batch import all skills in repo/.zip")
    p_add.add_argument("--id", dest="skill_id", default=None)
    p_add.add_argument("--name", default=None)
    p_add.add_argument("--description", default=None)
    p_add.add_argument("--category", default=None)
    p_add.add_argument("--note", default="")
    p_add.add_argument("--force", action="store_true")

    p_ing = sub.add_parser("ingest", parents=[common], help="Ingest unmanaged skills from .agents/skills/ or another dir/target")
    p_ing.add_argument("--from", dest="from_source", default=None)
    p_ing.add_argument("--clean-source", action="store_true")
    p_ing.add_argument("--force", action="store_true")

    p_new = sub.add_parser("new", parents=[common], help="Create a brand-new original skill in custom/")
    p_new.add_argument("skill_id")
    p_new.add_argument("--description", default="")
    p_new.add_argument("--category", default="other/uncategorized")
    p_new.add_argument("--license", dest="license_name", default="MIT")

    # Discovery & metadata
    p_ls = sub.add_parser("list", parents=[common], help="List skills (use --compact for LLM-ready catalog brief)")
    p_ls.add_argument("--category", "-c", default=None)
    p_ls.add_argument("--status", default=None)
    p_ls.add_argument("--tag", default=None)
    p_ls.add_argument("--risk", default=None)
    p_ls.add_argument("--eval-level", default=None)
    p_ls.add_argument("--query", "-q", default=None)
    p_ls.add_argument("--compact", action="store_true", help="Compact LLM-ready digest")
    p_ls.add_argument("--include-rejected", action="store_true")
    p_ls.add_argument("--pinned-only", action="store_true")

    p_sh = sub.add_parser("show", parents=[common], help="Show skill details")
    p_sh.add_argument("skill_id")

    p_me = sub.add_parser("meta", parents=[common], help="Update skill metadata")
    p_me.add_argument("skill_id")
    p_me.add_argument("--summary", default=None)
    p_me.add_argument("--category", default=None)
    p_me.add_argument("--tags", default=None)
    p_me.add_argument("--status", default=None)
    p_me.add_argument("--eval-level", default=None)
    p_me.add_argument("--overall", type=float, default=None)
    p_me.add_argument("--safety", type=float, default=None)
    p_me.add_argument("--quality", type=float, default=None)
    p_me.add_argument("--reliability", type=float, default=None)
    p_me.add_argument("--cost", type=float, default=None)
    p_me.add_argument("--use-when", default=None)
    p_me.add_argument("--avoid-when", default=None)
    p_me.add_argument("--tech-stack", default=None)
    p_me.add_argument("--stage", default=None)
    p_me.add_argument("--skill-type", default=None)
    p_me.add_argument("--caveats", default=None)
    p_me.add_argument("--pin", action="store_true")
    p_me.add_argument("--unpin", action="store_true")
    p_me.add_argument("--pairs-with", default=None)
    p_me.add_argument("--conflicts-with", default=None)
    p_me.add_argument("--notes", default=None)
    p_me.add_argument("--variant", dest="active_variant", choices=("upstream", "custom"), default=None)

    sub.add_parser("reindex", parents=[common], help="Rebuild index/catalog.json and CATALOG.md")

    # Audit, trial, compare, check, doctor
    p_au = sub.add_parser("audit", parents=[common], help="Run layered security and dependency audit")
    p_au.add_argument("skill_id")
    p_au.add_argument("--variant", choices=("upstream", "custom"), default=None)

    p_rr = sub.add_parser("risk-review", parents=[common], help="Approve or revoke manual security review")
    p_rr.add_argument("skill_id")
    p_rr.add_argument("--approved", action="store_true", default=True)
    p_rr.add_argument("--revoke", action="store_true")
    p_rr.add_argument("--note", default="")

    p_act = sub.add_parser("activate", parents=[common], help="Mount a skill into .agents/skills/ for trial")
    p_act.add_argument("skill_id")
    p_act.add_argument("--variant", choices=("upstream", "custom"), default=None)
    p_act.add_argument("--mode", choices=("copy", "link", "junction", "symlink"), default=None)
    p_act.add_argument("--allow-high-risk", action="store_true")

    p_dea = sub.add_parser("deactivate", parents=[common], help="Unmount trial skill(s) from .agents/skills/")
    p_dea.add_argument("skill_id", nargs="?", default=None)
    p_dea.add_argument("--all", dest="all_skills", action="store_true")

    sub.add_parser("active", parents=[common], help="List currently mounted trial skills")

    p_cmp = sub.add_parser("compare", parents=[common], help="Compare 2+ skills or list saved reports (--list)")
    p_cmp.add_argument("skill_ids", nargs="*")
    p_cmp.add_argument("--list", dest="list_only", action="store_true")
    p_cmp.add_argument("--save", dest="save_slug", default=None)
    p_cmp.add_argument("--title", default=None)

    p_sup = sub.add_parser("supersede", parents=[common], help="Mark a skill rejected and superseded by winner")
    p_sup.add_argument("old_id")
    p_sup.add_argument("--by", dest="winner_id", required=True)
    p_sup.add_argument("--reason", default="")
    p_sup.add_argument("--comparison", dest="comparison_slug", default=None)

    p_chk = sub.add_parser("check", parents=[common], help="Check token budget and trigger collisions across vault or profile")
    p_chk.add_argument("--profile", default=None)

    p_doc = sub.add_parser("doctor", parents=[common], help="Check workspace health and optionally auto-fix")
    p_doc.add_argument("--fix", action="store_true")

    # Customize, wrap, updates
    p_cus = sub.add_parser("customize", parents=[common], help="Fork upstream/ into base/ + custom/ for local edits")
    p_cus.add_argument("skill_id")

    p_wrap = sub.add_parser("wrap", parents=[common], help="Preview or apply a lightweight bilingual wrapper to custom/SKILL.md")
    p_wrap.add_argument("skill_id")
    p_wrap.add_argument("--keywords", default=None, help="Chinese trigger keywords to append to description")
    p_wrap.add_argument("--rule", default=None, help="Custom language rule line")
    p_wrap.add_argument("--apply", action="store_true", help="Write changes into custom/SKILL.md (preview only if omitted)")

    p_dif = sub.add_parser("diff", parents=[common], help="Show 2-way or 3-way diff")
    p_dif.add_argument("skill_id")
    p_dif.add_argument("--mode", choices=("upstream-custom", "base-upstream", "base-custom", "3way"), default="upstream-custom")

    p_mm = sub.add_parser("mark-merged", parents=[common], help="Advance base/ to latest upstream/")
    p_mm.add_argument("skill_id")

    p_rc = sub.add_parser("reset-custom", parents=[common], help="Soft-delete custom/ and base/ into vault/.trash/ and revert to upstream/")
    p_rc.add_argument("skill_id")
    p_rc.add_argument("--dry-run", action="store_true")
    p_rc.add_argument("--confirm", dest="confirm_name", default=None)

    p_cu = sub.add_parser("check-updates", parents=[common], help="Fast remote commit check for git/npx skills")
    p_cu.add_argument("skill_id", nargs="?", default=None)

    p_up = sub.add_parser("update", parents=[common], help="Fetch latest upstream snapshot without touching custom/")
    p_up.add_argument("skill_id")

    # Recommend, profile, target, deploy
    p_sp = sub.add_parser("scan-project", parents=[common], help="Read-only shallow scan of a project folder")
    p_sp.add_argument("project_dir")

    p_rec = sub.add_parser("recommend", parents=[common], help="Recommend skills from private vault for a scenario")
    p_rec.add_argument("query")
    p_rec.add_argument("--alt-query", default=None)
    p_rec.add_argument("--top", type=int, default=5)
    p_rec.add_argument("--stage", default=None)
    p_rec.add_argument("--stack", default=None)
    p_rec.add_argument("--verified-only", action="store_true")

    p_prof = sub.add_parser("profile", parents=[common], help="Manage skill Profiles")
    prof_sub = p_prof.add_subparsers(dest="prof_cmd", required=True)
    prof_sub.add_parser("list", parents=[common])
    p_pchk = prof_sub.add_parser("check", parents=[common])
    p_pchk.add_argument("name")
    p_pcr = prof_sub.add_parser("create", parents=[common])
    p_pcr.add_argument("name")
    p_pcr.add_argument("--description", default="")
    p_pcr.add_argument("--include", default=None)
    p_pcr.add_argument("--exclude", default=None)
    p_pcr.add_argument("--statuses", default=None)
    p_pcr.add_argument("--categories", default=None)
    p_pcr.add_argument("--tags", default=None)
    p_pcr.add_argument("--variant", dest="variant_preference", choices=("custom_first", "upstream"), default="custom_first")
    p_pcr.add_argument("--overwrite", action="store_true")
    p_ped = prof_sub.add_parser("edit", parents=[common])
    p_ped.add_argument("name")
    p_ped.add_argument("--description", default=None)
    p_ped.add_argument("--add", dest="add_skills", default=None)
    p_ped.add_argument("--remove", dest="remove_skills", default=None)
    p_ped.add_argument("--exclude", dest="exclude_skills", default=None)
    p_ped.add_argument("--statuses", default=None)
    p_ped.add_argument("--categories", default=None)
    p_ped.add_argument("--tags", default=None)
    p_ped.add_argument("--variant", dest="variant_preference", choices=("custom_first", "upstream"), default=None)
    p_pdel = prof_sub.add_parser("delete", parents=[common])
    p_pdel.add_argument("name")
    p_pdel.add_argument("--dry-run", action="store_true")
    p_pdel.add_argument("--confirm", dest="confirm_name", default=None)
    p_pdel.add_argument("--force-builtin", action="store_true")
    p_pinit_ent = prof_sub.add_parser("init-enterprise", parents=[common])
    p_pinit_ent.add_argument("--overwrite", action="store_true")

    p_tgt = sub.add_parser("target", parents=[common], help="Manage deployment targets")
    tgt_sub = p_tgt.add_subparsers(dest="tgt_cmd", required=True)
    tgt_sub.add_parser("init", parents=[common], help="Auto-detect local AI tool global directories")
    p_ta = tgt_sub.add_parser("add", parents=[common], help="Add a project root or skills directory target")
    p_ta.add_argument("alias")
    p_ta.add_argument("paths", nargs="+")
    p_ta.add_argument("--ides", default="auto", help="auto or comma-separated subset of: agents,antigravity,claude,cursor,codex,windsurf")
    p_ta.add_argument("--mode", choices=("copy", "link", "junction", "symlink"), default="copy")
    p_ta.add_argument("--scope", choices=("project", "global"), default="project")
    p_ta.add_argument("--description", default="")
    p_tdel = tgt_sub.add_parser("delete", parents=[common], help="Delete a target alias")
    p_tdel.add_argument("alias")
    tgt_sub.add_parser("list", parents=[common])

    p_dep = sub.add_parser("deploy", parents=[common], help="Deploy a skill or Profile (--profile) to a target alias or project path")
    p_dep.add_argument("skill_id", nargs="?", default=None)
    p_dep.add_argument("--profile", default=None)
    p_dep.add_argument("--to", dest="target_alias", required=True)
    p_dep.add_argument("--variant", choices=("upstream", "custom"), default=None)
    p_dep.add_argument("--mode", choices=("copy", "link", "junction", "symlink"), default=None)
    p_dep.add_argument("--local-only", action="store_true")
    p_dep.add_argument("--trial", action="store_true")
    p_dep.add_argument("--allow-high-risk", action="store_true")

    p_ud = sub.add_parser("undeploy", parents=[common], help="Remove a managed deployed skill (moves copy to vault/.trash/)")
    p_ud.add_argument("skill_id")
    p_ud.add_argument("--from", dest="target_alias", required=True)
    p_ud.add_argument("--force", action="store_true")

    p_ins = sub.add_parser("installed", parents=[common], help="Inspect installed managed and unmanaged skills per target")
    p_ins.add_argument("--to", dest="target_alias", default=None)

    p_sy = sub.add_parser("sync", parents=[common], help="Sync outdated deployments (including upstream -> custom upgrades)")
    p_sy.add_argument("--to", dest="target_alias", default=None)
    p_sy.add_argument("--skill", dest="skill_id", default=None)
    p_sy.add_argument("--force", action="store_true")
    p_sy.add_argument("--allow-high-risk", action="store_true")

    p_pb = sub.add_parser("pull-back", parents=[common], help="Preview or backport target project edits into custom/")
    p_pb.add_argument("skill_id")
    p_pb.add_argument("--from", dest="target_alias", required=True)
    p_pb.add_argument("--path", dest="exact_path", default=None)
    p_pb.add_argument("--apply", action="store_true")
    p_pb.add_argument("--sync-siblings", action="store_true")

    p_ec = sub.add_parser("export-curated", parents=[common], help="Export flattened profile or single --skill + ATTRIBUTIONS.md")
    p_ec.add_argument("--profile", default="curated-all")
    p_ec.add_argument("--skill", dest="skill_id", default=None)
    p_ec.add_argument("--out", default=None)
    p_ec.add_argument("--allow-high-risk", action="store_true")

    # Trash & backup
    p_del = sub.add_parser("delete", parents=[common], help="Soft-delete a skill into vault/.trash/ (--purge requires --confirm)")
    p_del.add_argument("skill_id")
    p_del.add_argument("--dry-run", action="store_true")
    p_del.add_argument("--confirm", dest="confirm_name", default=None)
    p_del.add_argument("--force-unlock", action="store_true")
    p_del.add_argument("--purge", action="store_true")

    p_tr = sub.add_parser("trash", parents=[common], help="List, restore, or empty vault/.trash/")
    tr_sub = p_tr.add_subparsers(dest="tr_cmd", required=True)
    tr_sub.add_parser("list", parents=[common])
    p_trr = tr_sub.add_parser("restore", parents=[common])
    p_trr.add_argument("trash_id")
    p_tre = tr_sub.add_parser("empty", parents=[common])
    p_tre.add_argument("--confirm", dest="confirm_token", default=None)

    p_bk = sub.add_parser("backup", parents=[common], help="Create a secret-free ZIP backup of your vault")
    p_bk.add_argument("-o", "--output", default=None)

    p_rv = sub.add_parser("restore-vault", parents=[common], help="Safely restore a backup ZIP")
    p_rv.add_argument("backup_zip")
    p_rv.add_argument("target_dir")
    p_rv.add_argument("--force", action="store_true")

    # Enterprise governance & Web
    p_pol = sub.add_parser("policy", parents=[common], help="View or update config/policy.json")
    pol_sub = p_pol.add_subparsers(dest="pol_cmd", required=True)
    pol_sub.add_parser("show", parents=[common])
    p_pset = pol_sub.add_parser("set", parents=[common])
    p_pset.add_argument("--mode", choices=("personal", "enterprise"), default=None)
    p_pset.add_argument("--org-name", default=None)
    p_pset.add_argument("--allowed-domains", default=None)
    p_pset.add_argument("--blocked-domains", default=None)
    p_pset.add_argument("--blocked-licenses", default=None)
    p_pset.add_argument("--block-unknown-licenses", choices=("true", "false"), default=None)
    p_pset.add_argument("--require-approved-for-deploy", choices=("true", "false"), default=None)
    p_pset.add_argument("--require-review-for-medium", choices=("true", "false"), default=None)
    p_pset.add_argument("--block-high-risk-override", choices=("true", "false"), default=None)
    p_pset.add_argument("--max-metadata-tokens", type=int, default=None)
    p_pset.add_argument("--max-collision-jaccard", type=float, default=None)

    p_app = sub.add_parser("approve", parents=[common], help="Update ownership, roles, and hash-bound approval status")
    p_app.add_argument("skill_id")
    p_app.add_argument("--status", choices=("draft", "pending_review", "approved", "deprecated"), default="approved")
    p_app.add_argument("--owner", default=None)
    p_app.add_argument("--department", default=None)
    p_app.add_argument("--roles", default=None)
    p_app.add_argument("--note", default="")
    p_app.add_argument("--reviewer", default="local")

    p_alog = sub.add_parser("audit-log", parents=[common], help="Inspect append-only governance audit trail")
    p_alog.add_argument("--limit", type=int, default=50)
    p_alog.add_argument("--action", default=None)
    p_alog.add_argument("--actor", default=None)
    p_alog.add_argument("--target", default=None)

    p_ci = sub.add_parser("ci-check", parents=[common], help="Run CI/CD compliance gate")
    p_ci.add_argument("--profile", default=None)
    p_ci.add_argument("--strict", action="store_true")

    p_bd = sub.add_parser("bundle", parents=[common], help="Export or import air-gapped offline bundles (.zip)")
    bd_sub = p_bd.add_subparsers(dest="bd_cmd", required=True)
    p_bde = bd_sub.add_parser("export", parents=[common])
    p_bde.add_argument("--profile", default="curated-all")
    p_bde.add_argument("-o", "--output", default=None)
    p_bde.add_argument("--no-policy", action="store_true")
    p_bde.add_argument("--no-reports", action="store_true")
    p_bdi = bd_sub.add_parser("import", parents=[common])
    p_bdi.add_argument("bundle_file")
    p_bdi.add_argument("--overwrite-profiles", action="store_true")
    p_bdi.add_argument("--apply-policy", action="store_true")
    p_bdi.add_argument("--allow-policy-downgrade", action="store_true")
    p_bdi.add_argument("--update-existing", action="store_true")

    p_web = sub.add_parser("web", aliases=["serve"], parents=[common], help="Launch local interactive Web Workbench")
    p_web.add_argument("--host", default=None)
    p_web.add_argument("--port", type=int, default=18765)
    p_web.add_argument("--no-open", action="store_true")

    return parser


def _dispatch(args: argparse.Namespace) -> tuple[Any, str | None]:
    cmd = args.command

    if cmd == "init":
        target_dir = args.directory or "./vault"
        res = init_workspace(target_dir, set_default=args.set_default, init_git=args.git, force=args.force)
        lines = [
            f"Initialized skill-bunker workspace: {res['workspace']}",
            f"Installed meta-skills: {', '.join(res['meta_skills_installed'])}",
        ]
        if res["set_as_default"]:
            lines.append("Saved as default workspace in ~/.skill-bunker/config.json")
        return (res, "\n".join(lines))

    if cmd == "workspace":
        if args.ws_cmd == "show":
            res = show_workspace_status(args.workspace)
            return (res, f"Active workspace : {res['active_workspace'] or '(none)'}\nDefault workspace: {res['default_workspace'] or '(none)'}")
        res = use_workspace(args.directory)
        return (res, f"Default workspace switched to: {res['default_workspace']}")

    if cmd == "demo":
        res = create_demo_workspace(args.directory, set_default=args.set_default)
        return (res, f"Demo workspace ready: {res['workspace']}\nSeeded: {', '.join(res['seeded_skills'])}")

    if cmd == "scan-project":
        res = scan_project(args.project_dir)
        lines = [
            f"Project `{res['project_name']}` ({res['project_root']})",
            f"  Git repo       : {res['is_git_repo']} (recommend --local-only: {res['recommended_local_only']})",
            f"  Tech stack     : {', '.join(res['tech_stack']) or 'none detected'}",
            f"  Signals        : {', '.join(res.get('project_signals') or []) or 'none detected'}",
            f"  Existing skills: {res['existing_skill_count']}",
            f"  Boundary       : {res['bunker_boundary_notice']}",
        ]
        return (res, "\n".join(lines))

    if cmd == "restore-vault":
        res = restore_vault(args.backup_zip, args.target_dir, force=args.force)
        return (res, f"Restored vault ({res['file_count']} files) -> {res['restored_to']}")

    ws = resolve_workspace(args.workspace)

    if cmd == "add":
        raw_text = args.text
        if raw_text is None and args.file_path:
            raw_text = Path(args.file_path).expanduser().read_text(encoding="utf-8", errors="replace")
        elif raw_text is None and args.source is None and not sys.stdin.isatty():
            raw_text = sys.stdin.read()
        res = add_skill(
            ws,
            args.source,
            text=raw_text,
            scan=args.scan,
            skill_id=args.skill_id,
            name=args.name,
            description=args.description,
            category=args.category,
            ref=args.ref,
            subpath=args.subpath,
            skills=_split_csv(args.skills),
            import_all=args.import_all,
            note=args.note,
            force=args.force,
        )
        if args.scan:
            lines = [f"Repo: {res['repo_url']} ({res['ref']} @ {res['commit'][:8]}) — {res['count']} skill(s)"]
            for c in res["candidates"]:
                lines.append(f"  - {c['name']} ({c['subpath'] or '.'}) | risk={c['risk_level']} | ~{c['metadata_tokens']} tok")
            return (res, "\n".join(lines))
        if "imported" in res:
            return (res, f"Added {res['imported_count']} skill(s): {', '.join(x['id'] for x in res['imported'])}")
        return (res, f"Added `{res['id']}` (risk={res['risk_level']}, license={res['license']}, ~{res['metadata_tokens']} tok)")

    if cmd == "ingest":
        from_path = None
        target_alias = None
        if args.from_source:
            if args.from_source in (read_json(ws.targets_local, {"targets": {}})["targets"] or {}):
                target_alias = args.from_source
            else:
                from_path = args.from_source
        res = ingest_skills(ws, from_path=from_path, target_alias=target_alias, clean_source=args.clean_source, force=args.force)
        return (res, f"Ingested {res['imported_count']} skill(s); skipped {len(res['skipped'])}.")

    if cmd == "new":
        res = create_new_skill(ws, args.skill_id, description=args.description, category=args.category, license_name=args.license_name)
        return (res, f"Created original skill `{res['id']}` at {res['skill_dir']}")

    if cmd == "list":
        if args.compact:
            res = export_catalog_brief(
                ws,
                include_rejected=args.include_rejected,
                category_prefix=args.category,
                statuses=_split_csv(args.status),
                pinned_only=args.pinned_only,
                compact=True,
            )
            lines = [f"Catalog brief: {res['skill_count']} skill(s) (~{res['estimated_tokens']} tok)"]
            for s in res["skills"]:
                lines.append(f"  - [{s['status']}|{s.get('language', 'en')}] {s['id']} ({s['category']}): {s['summary']}")
            return (res, "\n".join(lines))
        items = list_skills(
            ws,
            category=args.category,
            status=args.status,
            tag=args.tag,
            risk=args.risk,
            eval_level=args.eval_level,
            query=args.query,
        )
        lines = []
        for m in items:
            risk = active_variant_section(m, "security").get("risk_level", "low")
            score = (m.get("rating") or {}).get("overall")
            lines.append(f"{m['id']:28s} | {m.get('category',''):24s} | {m.get('status',''):10s} | {str(score) if score is not None else '-':4s} | risk={risk:6s} | {m.get('summary') or m.get('description','')[:45]}")
        return ({"count": len(items), "skills": items}, "\n".join(lines) or "No matching skills.")

    if cmd == "show":
        res = get_skill_detail(ws, args.skill_id)
        m = res["meta"]
        return (
            res,
            f"ID: {m['id']} ({m.get('category')}) | Status: {m.get('status')} | Variant: {m.get('active_variant')} | Rating: {(m.get('rating') or {}).get('overall')}\nSummary: {m.get('summary') or '(none)'}\nActive: {'YES' if res['active'] else 'no'} | Deployments: {len(res['deployments'])}",
        )

    if cmd == "meta":
        rating_dict = {k: getattr(args, k) for k in ("overall", "safety", "quality", "reliability", "cost") if getattr(args, k) is not None}
        app_dict = {}
        for k in ("use_when", "avoid_when", "tech_stack"):
            val = getattr(args, k)
            if val is not None:
                app_dict[k] = _split_csv(val)
        if args.stage is not None:
            app_dict["workflow_stage"] = _split_csv(args.stage)
        if args.skill_type is not None:
            app_dict["skill_type"] = args.skill_type
        pinned_val: bool | None = True if args.pin else (False if args.unpin else None)
        res = update_meta(
            ws,
            args.skill_id,
            summary=args.summary,
            category=args.category,
            tags=_split_csv(args.tags),
            status=args.status,
            eval_level=args.eval_level,
            pinned=pinned_val,
            pairs_with=_split_csv(args.pairs_with),
            conflicts_with=_split_csv(args.conflicts_with),
            rating=rating_dict or None,
            applicability=app_dict or None,
            caveats=_split_csv(args.caveats),
            notes=args.notes,
            active_variant=args.active_variant,
        )
        return (res, f"Updated `{res['id']}` (status={res['status']}, category={res['category']})")

    if cmd == "reindex":
        res = rebuild_index(ws)
        return (res, f"Reindexed {res['skill_count']} skill(s) -> {res['catalog_md']}")

    if cmd == "audit":
        res = audit_skill(ws, args.skill_id, variant=args.variant)
        sec = res["security"]
        lines = [f"Audit `{res['id']}` ({res['variant']}): risk={sec['risk_level']} (reviewed={res['reviewed']})"]
        for f in sec["findings"]:
            lines.append(f"  [{f['severity'].upper()}] {f['rule_id']} {f['file']}:{f['line']} — {f['plain_explanation']}")
        return (res, "\n".join(lines))

    if cmd == "risk-review":
        approved = False if args.revoke else bool(args.approved)
        res = review_risk(ws, args.skill_id, approved=approved, note=args.note)
        return (res, f"Security review updated for `{res['id']}`: reviewed={res['reviewed']}")

    if cmd == "activate":
        res = activate_skill(ws, args.skill_id, variant=args.variant, mode=args.mode, allow_high_risk=args.allow_high_risk)
        return (res, f"Activated `{res['id']}` ({res['variant']}) at {res['mount_path']}")

    if cmd == "deactivate":
        res = deactivate_skill(ws, args.skill_id, all_skills=args.all_skills)
        return (res, f"Deactivated {res['deactivated_count']} skill(s): {', '.join(res['deactivated']) or 'none'}")

    if cmd == "active":
        res = list_active(ws)
        lines = [f"  - {a['id']} ({a['variant']}, on_disk={a['present_on_disk']})" for a in res["active"]]
        return (res, "\n".join(lines) or "No trial skills currently activated.")

    if cmd == "compare":
        if args.list_only or not args.skill_ids:
            items = list_comparisons(ws)
            lines = [f"  - {c['slug']}: {c['title']} ({c['file']})" for c in items]
            return ({"count": len(items), "comparisons": items}, "\n".join(lines) or "No comparison reports yet.")
        res = compare_skills(ws, args.skill_ids, save_slug=args.save_slug, title=args.title)
        lines = [f"Compared: {', '.join(res['skills'])}"]
        for r in res["rows"]:
            lines.append(f"  - {r['id']}: {r['status']} | tok={r['metadata_tokens']}/{r['skill_md_tokens']} | risk={r['risk_level']}")
        return (res, "\n".join(lines))

    if cmd == "supersede":
        res = supersede_skill(ws, args.old_id, args.winner_id, reason=args.reason, comparison_slug=args.comparison_slug)
        return (res, f"Marked `{res['superseded']}` superseded by `{res['winner']}`.")

    if cmd == "check":
        bunker_cfg = read_json(ws.bunker_config, default_bunker_config())
        pol = get_policy(ws)
        metas = [i["meta"] for i in resolve_profile(ws, args.profile)["skills"]] if args.profile else [
            m for m in load_all_metas(ws) if m.get("status") != "rejected"
        ]
        budget = compute_budget(
            metas,
            single_desc_warn=int(bunker_cfg.get("single_description_token_warn", 150)),
            total_metadata_warn=int(pol.get("max_profile_metadata_tokens", 2500)),
        )
        collisions = detect_collisions(
            metas,
            warn_threshold=float(bunker_cfg.get("collision_jaccard_warn", 0.25)),
            high_threshold=float(pol.get("max_collision_jaccard", 0.45)),
        )
        res = {"budget": budget, "collisions": collisions}
        lines = [
            f"Budget: ~{budget['total_metadata_tokens']} / {pol.get('max_profile_metadata_tokens', 2500)} metadata tok across {budget['skill_count']} skill(s) | Collisions: {len(collisions)}"
        ]
        for c in collisions:
            lines.append(f"  [{c['severity'].upper()}] {c['skill_a']} <-> {c['skill_b']} ({c['similarity']})")
        return (res, "\n".join(lines))

    if cmd == "doctor":
        res = run_doctor(ws, fix=args.fix)
        lines = [f"Doctor: healthy={res['healthy']}, issues={res['issue_count']}, fixed={res['fixed_count']}"]
        for iss in res["issues"]:
            lines.append(f"  - [{iss['kind']}] {iss['message']}")
        for fx in res["fixes"]:
            lines.append(f"  + FIXED: {fx}")
        return (res, "\n".join(lines))

    if cmd == "customize":
        res = customize_skill(ws, args.skill_id)
        return (res, f"Prepared custom/ + base/ for `{res['id']}` at {res['custom_dir']}")

    if cmd == "wrap":
        res = apply_bilingual_wrapper(ws, args.skill_id, zh_keywords=args.keywords, language_rule=args.rule, apply=args.apply)
        return (res, res.get("diff") or f"Wrapper {'applied' if res['applied'] else 'previewed'} for `{args.skill_id}`.")

    if cmd == "diff":
        res = diff_skill(ws, args.skill_id, mode=args.mode)
        if args.mode == "3way":
            parts = []
            for label, key in (("BASE -> UPSTREAM", "base_to_upstream"), ("BASE -> CUSTOM", "base_to_custom"), ("UPSTREAM -> CUSTOM", "upstream_to_custom")):
                parts.append(f"=== {label} ===")
                parts.extend(fd["diff"] or f"[{fd['status']}] {fd['file']}" for fd in res[key]["files"])
            return (res, "\n".join(parts))
        block = res["diff"]
        return (res, "\n".join(fd["diff"] or f"[{fd['status']}] {fd['file']}" for fd in block["files"]) if block["has_changes"] else "No differences.")

    if cmd == "mark-merged":
        res = mark_merged(ws, args.skill_id)
        return (res, f"Advanced base/ to latest upstream/ for `{res['id']}`.")

    if cmd == "reset-custom":
        res = reset_custom(ws, args.skill_id, confirm_name=args.confirm_name, dry_run=args.dry_run)
        if res.get("dry_run"):
            return (res, f"[DRY-RUN] {res['hint']}")
        return (res, f"Reset `{res['id']}` to upstream/. {res['restore_hint']}")

    if cmd == "check-updates":
        res = check_updates(ws, skill_id=args.skill_id)
        lines = [f"Checked {res['checked_count']} skill(s); {res['updates_count']} update(s) available."]
        for u in res["updates"]:
            lines.append(f"  - {u['id']}: {u['local_commit'][:8]} -> {u['remote_commit'][:8]}")
        return (res, "\n".join(lines))

    if cmd == "update":
        res = update_upstream(ws, args.skill_id)
        return (res, f"Updated `{res['id']}` upstream (changed={res['changed']}, risk={res['risk_level']})")

    if cmd == "recommend":
        res = recommend_for_scenario(ws, args.query, alt_query=args.alt_query, top_n=args.top, stage=args.stage, stack=args.stack, include_inbox=not args.verified_only)
        lines = [f"Recommendations for: {res['query']}"]
        for r in res["recommended"]:
            lines.append(f"  * [{r['status']}] {r['id']} (score={r['score']}) — {r['summary']}")
        for r in res["vault_candidates"]:
            lines.append(f"  - [candidate] {r['id']} (score={r['score']}) — {r['summary']}")
        return (res, "\n".join(lines))

    if cmd == "profile":
        if args.prof_cmd == "list":
            items = list_profiles(ws)
            return ({"profiles": items}, "\n".join(f"  - {p['name']} ({p['skill_count']}): {p['description']}" for p in items) or "No profiles.")
        if args.prof_cmd == "create":
            res = create_profile(ws, args.name, description=args.description, include=_split_csv(args.include), exclude=_split_csv(args.exclude), statuses=_split_csv(args.statuses), categories=_split_csv(args.categories), tags=_split_csv(args.tags), variant_preference=args.variant_preference, overwrite=args.overwrite)
            return (res, f"Created profile `{res['name']}` ({res['resolved_skill_count']} skills).")
        if args.prof_cmd == "edit":
            res = edit_profile(ws, args.name, description=args.description, add_skills=_split_csv(args.add_skills), remove_skills=_split_csv(args.remove_skills), exclude_skills=_split_csv(args.exclude_skills), statuses=_split_csv(args.statuses), categories=_split_csv(args.categories), tags=_split_csv(args.tags), variant_preference=args.variant_preference)
            return (res, f"Updated profile `{res['name']}` ({res['resolved_skill_count']} skills).")
        if args.prof_cmd == "delete":
            res = delete_profile(ws, args.name, confirm_name=args.confirm_name, dry_run=args.dry_run, force_builtin=args.force_builtin)
            return (res, res.get("hint") if res.get("dry_run") else f"Deleted profile `{res['name']}` (trash: {res['backup_trash_id']}).")
        if args.prof_cmd == "init-enterprise":
            res = init_enterprise_profiles(ws, overwrite=args.overwrite)
            return (res, f"Enterprise role profiles: added {', '.join(res['added']) or 'none'}.")
        res = check_profile(ws, args.name)
        return (res, f"Profile `{res['profile']}` ({res['skill_count']} skills): ~{res['budget']['total_metadata_tokens']} tok | {len(res['collisions'])} collision(s)")

    if cmd == "target":
        if args.tgt_cmd == "init":
            res = target_init(ws)
            return (res, f"Detected targets: added {', '.join(res['added']) or 'none'}.")
        if args.tgt_cmd == "delete":
            res = target_delete(ws, args.alias)
            return (res, f"Deleted target `{res['alias']}` (cleaned {res['cleaned_deployments']} deployment record(s)).")
        if args.tgt_cmd == "add":
            if len(args.paths) == 1 and args.scope == "project":
                cand = Path(args.paths[0]).expanduser()
                if cand.is_dir() and cand.name.lower() != "skills" and any(
                    (cand / mk).exists() for mk in (".git", "package.json", "pyproject.toml", "Cargo.toml", "go.mod")
                ):
                    res = target_add_project(ws, args.alias, cand, ides=_split_csv(args.ides), mode=args.mode, description=args.description)
                    return (res, f"Registered project `{res['alias']}` -> {', '.join(res['config']['paths'])}")
            res = target_add(ws, args.alias, args.paths, mode=args.mode, scope=args.scope, description=args.description)
            return (res, f"Saved target `{res['alias']}` -> {', '.join(res['config']['paths'])}")
        items = target_list(ws)
        return ({"targets": items}, "\n".join(f"  - {t['alias']} [{t.get('scope')}]: {', '.join(t['paths'])}" for t in items) or "No targets.")

    if cmd == "deploy":
        if args.profile:
            res = deploy_profile(ws, args.profile, args.target_alias, mode=args.mode, local_only=args.local_only, allow_high_risk=args.allow_high_risk)
            return (res, f"Deployed profile `{res['profile']}` ({res['deployed_skills']} skills) -> `{res['target_alias']}`")
        if not args.skill_id:
            raise SkillBunkerError("Provide a skill_id or pass --profile <name>.")
        res = deploy_skill(ws, args.skill_id, args.target_alias, variant=args.variant, mode=args.mode, local_only=args.local_only, trial=args.trial, allow_high_risk=args.allow_high_risk)
        return (res, f"Deployed `{res['skill_id']}` ({res['variant']}) -> `{res['target_alias']}` (local_only={res['local_only']})")

    if cmd == "undeploy":
        res = undeploy_skill(ws, args.skill_id, args.target_alias, force=args.force)
        return (res, f"Undeployed `{res['skill_id']}` from `{res['target_alias']}`.")

    if cmd == "installed":
        res = list_installed(ws, target_alias=args.target_alias)
        lines = []
        for grp in res["targets"]:
            lines.append(f"Target `{grp['target_alias']}` ({grp['skill_count']} managed, {grp['unmanaged_count']} unmanaged, ~{grp['actual_total_metadata_tokens']} tok):")
            for s in grp["skills"]:
                lines.append(f"  - [{s['state'].upper():8s}] {s['skill_id']} ({s['variant']})")
            for u in grp.get("unmanaged_skills") or []:
                lines.append(f"  - [UNMANAGED] {u['name']}")
        return (res, "\n".join(lines) or "No skills installed on targets.")

    if cmd == "sync":
        res = sync_deployments(ws, target_alias=args.target_alias, skill_id=args.skill_id, force=args.force, allow_high_risk=args.allow_high_risk)
        return (res, f"Synced {res['synced_count']} deployment(s); skipped {res['skipped_drifted_count']} drifted.")

    if cmd == "pull-back":
        res = pull_back(ws, args.skill_id, args.target_alias, apply=args.apply, exact_path=args.exact_path, sync_siblings=args.sync_siblings)
        if not res["applied"]:
            diff_b = res["diff"]
            return (res, "\n".join(fd["diff"] or f"[{fd['status']}] {fd['file']}" for fd in diff_b["files"]) if diff_b["has_changes"] else "No differences.")
        return (res, f"Backported `{res['skill_id']}` from `{res['target_alias']}` into custom/.")

    if cmd == "export-curated":
        res = export_curated(ws, profile_name=args.profile, skill_id=args.skill_id, out_dir=args.out, allow_high_risk=args.allow_high_risk)
        return (res, f"Exported {res['exported_count']} skill(s) -> {res['out_dir']}")

    if cmd == "delete":
        res = delete_skill(ws, args.skill_id, confirm_name=args.confirm_name, dry_run=args.dry_run, force_unlock=args.force_unlock, purge=args.purge)
        return (res, res["hint"] if res.get("dry_run") else f"Deleted `{res['skill_id']}`. {res['restore_hint']}")

    if cmd == "trash":
        if args.tr_cmd == "list":
            res = trash_list(ws)
            return (res, "\n".join(f"  - {e['trash_id']} [{e['action']}] {e['skill_id']}" for e in res["entries"]) or "Trash is empty.")
        if args.tr_cmd == "restore":
            res = restore_from_trash(ws, args.trash_id)
            return (res, f"Restored `{res['trash_id']}` -> {res['restored_to']}")
        res = empty_trash(ws, confirm_token=args.confirm_token)
        return (res, res.get("hint") if res.get("dry_run") else f"Emptied {res['removed_count']} item(s) from trash.")

    if cmd == "backup":
        res = backup_vault(ws, output_path=args.output)
        return (res, f"Backup created ({res['file_count']} files) -> {res['backup_path']}")

    if cmd == "policy":
        if args.pol_cmd == "show":
            res = get_policy(ws)
            return (res, json.dumps(res, indent=2, ensure_ascii=False))
        patch: dict[str, Any] = {}
        for attr, key in (("mode", "mode"), ("org_name", "org_name"), ("max_metadata_tokens", "max_profile_metadata_tokens"), ("max_collision_jaccard", "max_collision_jaccard")):
            if getattr(args, attr) is not None:
                patch[key] = getattr(args, attr)
        for attr, key in (("allowed_domains", "allowed_source_domains"), ("blocked_domains", "blocked_source_domains"), ("blocked_licenses", "blocked_licenses")):
            if getattr(args, attr) is not None:
                patch[key] = _split_csv(getattr(args, attr)) or []
        for attr, key in (("block_unknown_licenses", "block_unknown_licenses"), ("require_approved_for_deploy", "require_approved_for_deploy"), ("require_review_for_medium", "require_review_for_medium"), ("block_high_risk_override", "block_high_risk_override")):
            if getattr(args, attr) is not None:
                patch[key] = getattr(args, attr) == "true"
        res = update_policy(ws, patch)
        return (res, f"Updated policy.json (mode={res['mode']}).")

    if cmd == "approve":
        res = update_governance(ws, args.skill_id, owner=args.owner, department=args.department, roles=_split_csv(args.roles) if args.roles is not None else None, approval_status=args.status, reviewer=args.reviewer, review_note=args.note, actor=args.reviewer)
        return (res, f"Governance updated for `{res['id']}`: status={res['governance']['approval_status']}")

    if cmd == "audit-log":
        res = list_audit_events(ws, limit=args.limit, action=args.action, actor=args.actor, target=args.target)
        return (res, "\n".join(f"  - [{ev.get('timestamp')}] {ev.get('actor')} | {ev.get('action')} -> {ev.get('target')}" for ev in res["events"]) or "No audit events.")

    if cmd == "ci-check":
        res = run_ci_check(ws, profile=args.profile, strict=args.strict)
        if not res["passed"]:
            raise SkillBunkerError(f"CI check failed: {res['failure_count']} failure(s), {res['warning_count']} warning(s).", details=res, exit_code=2)
        return (res, f"CI check PASSED ({res['checked_skills']} skills checked, {res['warning_count']} warning(s)).")

    if cmd == "bundle":
        if args.bd_cmd == "export":
            res = export_enterprise_bundle(ws, profile_name=args.profile, output_path=args.output, include_policy=not args.no_policy, include_reports=not args.no_reports)
            return (res, f"Exported offline bundle ({res['skill_count']} skills) -> {res['bundle_path']}")
        res = import_enterprise_bundle(ws, args.bundle_file, overwrite_profiles=args.overwrite_profiles, apply_policy=args.apply_policy, allow_policy_downgrade=args.allow_policy_downgrade, update_existing=args.update_existing)
        return (res, f"Imported offline bundle: +{res['imported_count']} skills, {len(res['skipped'])} skipped.")

    if cmd in ("web", "serve"):
        from .web.server import run_web_server

        run_web_server(workspace_path=ws.root, host=args.host, port=args.port, open_browser=not args.no_open)
        return ({"stopped": True}, "Web workbench stopped.")

    raise SkillBunkerError(f"Unhandled command: {cmd}")


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = _build_parser().parse_args(argv)
    try:
        payload, text = _dispatch(args)
        _emit(payload, as_json=bool(args.as_json), text=text)
        return EXIT_OK
    except SkillBunkerError as exc:
        if args.as_json:
            print(json.dumps({"error": exc.message, "exit_code": exc.exit_code, "details": exc.details}, indent=2, ensure_ascii=False), file=sys.stderr)
        else:
            print(f"Error: {exc.message}", file=sys.stderr)
        return exc.exit_code
    except Exception as exc:
        if args.as_json:
            print(json.dumps({"error": str(exc), "exit_code": EXIT_ERROR}, ensure_ascii=False), file=sys.stderr)
        else:
            print(f"Unexpected error: {exc}", file=sys.stderr)
        return EXIT_ERROR
