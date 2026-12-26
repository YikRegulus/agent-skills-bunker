"""CLI entry point for skill-bunker (`skill-bunker` / `python -m agent_skills_bunker`)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from . import __version__
from .analyzer import compute_budget, detect_collisions
from .fs_utils import read_json
from .models import EXIT_ERROR, EXIT_OK, SkillBunkerError
from .paths import resolve_workspace
from .services.activate_service import activate_skill, deactivate_skill, list_active
from .services.ai_service import (
    ai_analyze_skill,
    ai_compare_skills,
    ai_recommend,
    ai_triage_inbox,
    llm_configure,
    llm_show_config,
    llm_test_connection,
)
from .services.compare_service import compare_skills, list_comparisons, supersede_skill
from .services.customize_service import customize_skill, diff_skill, mark_merged, reset_custom
from .services.deploy_service import (
    check_deployments,
    deploy_profile,
    deploy_skill,
    list_installed,
    pull_back,
    scan_project,
    sync_deployments,
    target_add,
    target_add_project,
    target_init,
    target_list,
    undeploy_skill,
)
from .services.doctor_service import run_doctor
from .services.index_service import generate_dashboard, load_all_metas, rebuild_index
from .services.init_service import (
    create_demo_workspace,
    init_workspace,
    show_workspace_status,
    use_workspace,
)
from .services.library_service import (
    audit_skill,
    backup_vault,
    check_updates,
    create_new_skill,
    delete_skill,
    empty_trash,
    export_catalog_brief,
    get_skill_detail,
    import_git,
    import_local,
    import_npx,
    import_text,
    import_url,
    ingest_skills,
    list_skills,
    prune_rejected,
    restore_from_trash,
    review_risk,
    scan_git,
    trash_list,
    update_meta,
    update_upstream,
    wish_add,
    wish_import_all,
    wish_list,
    wish_remove,
)
from .services.governance_service import (
    eval_skill_triggers,
    get_enterprise_insights,
    get_policy,
    list_audit_events,
    run_ci_check,
    update_governance,
    update_policy,
)
from .services.profile_service import (
    check_profile,
    create_profile,
    delete_profile,
    edit_profile,
    export_curated,
    init_enterprise_profiles,
    list_profiles,
    pack_export,
    pack_import,
    resolve_profile,
)
from .services.recommend_service import recommend_for_scenario
from .services.registry_service import (
    export_enterprise_bundle,
    generate_lockfile,
    import_enterprise_bundle,
    registry_add,
    registry_list,
    registry_remove,
    registry_sync,
    verify_lockfile,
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
        description="AI Agent Skill Research Lab, Security Auditor, Evaluator, 3-Way Customizer & Artifact Registry",
        parents=[root_common],
    )
    parser.add_argument("--version", "-V", action="version", version=f"skill-bunker {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", parents=[common], help="Initialize a skill-bunker workspace in a chosen folder")
    p_init.add_argument("directory", nargs="?", default=None, help="Target vault folder (interactive prompt if omitted)")
    p_init.add_argument("--set-default", action="store_true", help="Save this vault as default in ~/.skill-bunker/config.json")
    p_init.add_argument("--git", action="store_true", help="Initialize a standalone Git repository inside the vault")
    p_init.add_argument("--force", action="store_true", help="Overwrite default templates/configs if they exist")

    # workspace
    p_ws = sub.add_parser("workspace", parents=[common], help="Inspect or switch default skill-bunker workspace")
    ws_sub = p_ws.add_subparsers(dest="ws_cmd", required=True)
    ws_sub.add_parser("show", parents=[common], help="Show active and default workspace paths")
    p_ws_use = ws_sub.add_parser("use", parents=[common], help="Switch default workspace")
    p_ws_use.add_argument("directory", help="Path to an initialized skill-bunker workspace")

    # demo
    p_demo = sub.add_parser("demo", parents=[common], help="Create a 10-second demo workspace with 3 synthetic skills")
    p_demo.add_argument("directory", nargs="?", default="./skill-bunker-demo", help="Directory for the demo vault")
    p_demo.add_argument("--set-default", action="store_true", help="Also set demo workspace as default")

    # wish
    p_wish = sub.add_parser("wish", parents=[common], help="Manage wishlist of skill URLs/packages to inspect later")
    wish_sub = p_wish.add_subparsers(dest="wish_cmd", required=True)
    p_wa = wish_sub.add_parser("add", parents=[common], help="Add a URL or package to wishlist")
    p_wa.add_argument("url", help="GitHub URL, raw URL, npx package, or local path")
    p_wa.add_argument("--note", default="", help="Why you want to inspect this skill")
    p_wa.add_argument("--category", default="", help="Optional preliminary category")
    wish_sub.add_parser("list", parents=[common], help="List wishlist items")
    p_wr = wish_sub.add_parser("remove", parents=[common], help="Remove an item by 1-based index or URL")
    p_wr.add_argument("target", help="Index (1, 2, ...) or exact URL")
    p_wi = wish_sub.add_parser("import-all", parents=[common], help="Import all wishlist items into vault")
    p_wi.add_argument("--force", action="store_true")

    # import-local
    p_il = sub.add_parser("import-local", parents=[common], help="Import a skill from a local folder or .zip archive")
    p_il.add_argument("path", help="Path to skill folder, SKILL.md, or .zip archive")
    p_il.add_argument("--id", dest="skill_id", default=None)
    p_il.add_argument("--category", default=None)
    p_il.add_argument("--all", dest="import_all", action="store_true", help="Batch import all skills inside a .zip archive")
    p_il.add_argument("--force", action="store_true")

    # import-git
    p_ig = sub.add_parser("import-git", parents=[common], help="Scan or import skill(s) from a Git repository")
    p_ig.add_argument("url", help="Git repository URL or local bare repo path")
    p_ig.add_argument("--scan", action="store_true", help="Preview skills in repo without importing")
    p_ig.add_argument("--subpath", default=None, help="Subdirectory inside repository")
    p_ig.add_argument("--ref", default=None, help="Branch or tag name")
    p_ig.add_argument("--skill", dest="skills", default=None, help="Comma-separated skill names to import")
    p_ig.add_argument("--all", dest="import_all", action="store_true", help="Batch import all skills in repo")
    p_ig.add_argument("--id", dest="skill_id", default=None)
    p_ig.add_argument("--category", default=None)
    p_ig.add_argument("--force", action="store_true")

    # import-url
    p_iu = sub.add_parser("import-url", parents=[common], help="Import directly from a GitHub repo/tree/blob or raw URL")
    p_iu.add_argument("url", help="Browser URL to GitHub repo, tree subpath, blob SKILL.md, or raw file")
    p_iu.add_argument("--id", dest="skill_id", default=None)
    p_iu.add_argument("--category", default=None)
    p_iu.add_argument("--force", action="store_true")

    # import-npx
    p_in = sub.add_parser("import-npx", parents=[common], help="Install via `npx skills add` in sandbox and import into vault")
    p_in.add_argument("package", help="skills.sh package spec (e.g. vercel-labs/agent-skills@react-best-practices)")
    p_in.add_argument("--id", dest="skill_id", default=None)
    p_in.add_argument("--category", default=None)
    p_in.add_argument("--force", action="store_true")

    # ingest
    p_ing = sub.add_parser("ingest", parents=[common], help="Ingest unmanaged skills from .agents/skills/ or another dir/target")
    p_ing.add_argument("--from", dest="from_source", default=None, help="Target alias (e.g. global-agents) or directory path")
    p_ing.add_argument("--clean-source", action="store_true", help="Delete ingested folders from source dir")
    p_ing.add_argument("--force", action="store_true")

    # import-text
    p_it = sub.add_parser("import-text", parents=[common], help="Import a skill directly from pasted text/prompt or a text file")
    p_it.add_argument("--text", default=None, help="Inline text or SKILL.md content (or pass --file / pipe stdin)")
    p_it.add_argument("--file", dest="file_path", default=None, help="Read pasted text from a file")
    p_it.add_argument("--id", dest="skill_id", default=None)
    p_it.add_argument("--name", default=None)
    p_it.add_argument("--description", default=None)
    p_it.add_argument("--category", default=None)
    p_it.add_argument("--source-url", default="")
    p_it.add_argument("--note", default="")
    p_it.add_argument("--force", action="store_true")

    # backup
    p_bk = sub.add_parser("backup", parents=[common], help="Create a secret-free ZIP backup of your vault for safe migration")
    p_bk.add_argument("-o", "--output", default=None, help="Output .zip path (defaults to dist/vault-backup-TIMESTAMP.zip)")

    # new
    p_new = sub.add_parser("new", parents=[common], help="Create a brand-new original skill in custom/")
    p_new.add_argument("skill_id", help="New skill identifier")
    p_new.add_argument("--description", default="", help="Skill description")
    p_new.add_argument("--category", default="other/uncategorized")
    p_new.add_argument("--license", dest="license_name", default="MIT")

    # check-updates / update / prune-rejected
    p_cu = sub.add_parser("check-updates", parents=[common], help="Fast remote commit check via git ls-remote")
    p_cu.add_argument("skill_id", nargs="?", default=None)

    p_up = sub.add_parser("update", parents=[common], help="Fetch latest upstream snapshot without touching custom/")
    p_up.add_argument("skill_id")

    p_pr = sub.add_parser("prune-rejected", parents=[common], help="Slim rejected skills by removing upstream/ while keeping memory")
    p_pr.add_argument("--dry-run", action="store_true")

    # audit / risk-review
    p_au = sub.add_parser("audit", parents=[common], help="Run layered security and OS/CLI/MCP dependency audit")
    p_au.add_argument("skill_id")
    p_au.add_argument("--variant", choices=("upstream", "custom"), default=None)

    p_rr = sub.add_parser("risk-review", parents=[common], help="Approve or revoke manual security review for a skill")
    p_rr.add_argument("skill_id")
    p_rr.add_argument("--approved", action="store_true", default=True)
    p_rr.add_argument("--revoke", action="store_true")
    p_rr.add_argument("--note", default="")

    # list / show / meta / catalog-brief
    p_ls = sub.add_parser("list", parents=[common], help="List skills with hierarchical category & attribute filters")
    p_ls.add_argument("--category", default=None, help="Exact or prefix filter (e.g. work or work/writing-docs)")
    p_ls.add_argument("--status", default=None)
    p_ls.add_argument("--tag", default=None)
    p_ls.add_argument("--risk", default=None)
    p_ls.add_argument("--eval-level", default=None)
    p_ls.add_argument("--query", "-q", default=None)

    p_sh = sub.add_parser("show", parents=[common], help="Show detailed metadata, CLI deps, active & deploy status")
    p_sh.add_argument("skill_id")

    p_me = sub.add_parser("meta", parents=[common], help="Update skill metadata, 4D ratings, applicability, and caveats")
    p_me.add_argument("skill_id")
    p_me.add_argument("--summary", default=None)
    p_me.add_argument("--category", default=None)
    p_me.add_argument("--tags", default=None, help="Comma-separated tags")
    p_me.add_argument("--status", default=None)
    p_me.add_argument("--eval-level", default=None)
    p_me.add_argument("--overall", type=float, default=None)
    p_me.add_argument("--safety", type=float, default=None)
    p_me.add_argument("--quality", type=float, default=None)
    p_me.add_argument("--reliability", type=float, default=None)
    p_me.add_argument("--cost", type=float, default=None)
    p_me.add_argument("--use-when", default=None, help="Comma-separated scenarios")
    p_me.add_argument("--avoid-when", default=None, help="Comma-separated exclusion boundaries")
    p_me.add_argument("--tech-stack", default=None, help="Comma-separated stack/tools")
    p_me.add_argument("--stage", default=None, help="Comma-separated workflow stages")
    p_me.add_argument("--skill-type", default=None)
    p_me.add_argument("--caveats", default=None, help="Comma-separated caveats")
    p_me.add_argument("--pin", action="store_true", help="Star/pin this skill to the top of dashboard")
    p_me.add_argument("--unpin", action="store_true", help="Remove star/pin from this skill")
    p_me.add_argument("--pairs-with", default=None, help="Comma-separated recommended partner skill IDs")
    p_me.add_argument("--conflicts-with", default=None, help="Comma-separated mutually exclusive skill IDs")
    p_me.add_argument("--notes", default=None)
    p_me.add_argument("--variant", dest="active_variant", choices=("upstream", "custom"), default=None)

    p_cb = sub.add_parser("catalog-brief", parents=[common], help="Compact LLM-ready digest of vault skills")
    p_cb.add_argument("--include-rejected", action="store_true")
    p_cb.add_argument("--category", "-c", default=None, help="Filter by category prefix (e.g. work or life/*)")
    p_cb.add_argument("--status", default=None, help="Comma-separated statuses (e.g. adopted,customized)")
    p_cb.add_argument("--pinned-only", action="store_true")
    p_cb.add_argument("--compact", action="store_true", help="Ultra-compact output for 150+ skill vaults")

    # delete / trash (conservative soft-delete & recovery)
    p_del = sub.add_parser("delete", parents=[common], help="Conservatively soft-delete a skill into vault/.trash/ (dry-run by default)")
    p_del.add_argument("skill_id")
    p_del.add_argument("--confirm", dest="confirm_name", default=None, help="Must match exact skill_id to execute")
    p_del.add_argument("--force-unlock", action="store_true", help="Override pinned/custom/deployed protection locks")
    p_del.add_argument("--purge", action="store_true", help="Permanently delete instead of moving to vault/.trash/")

    p_tr = sub.add_parser("trash", parents=[common], help="List, restore, or empty soft-deleted items in vault/.trash/")
    tr_sub = p_tr.add_subparsers(dest="tr_cmd", required=True)
    tr_sub.add_parser("list", parents=[common], help="List recoverable items in vault/.trash/")
    p_trr = tr_sub.add_parser("restore", parents=[common], help="Restore a soft-deleted item by trash_id")
    p_trr.add_argument("trash_id")
    p_tre = tr_sub.add_parser("empty", parents=[common], help="Permanently empty vault/.trash/ (dry-run by default)")
    p_tre.add_argument("--confirm", dest="confirm_token", default=None, help="Must be exact string EMPTY-TRASH")

    # compare / comparisons / supersede / recommend
    p_cmp = sub.add_parser("compare", parents=[common], help="Compare 2+ skills side-by-side and optionally save report")
    p_cmp.add_argument("skill_ids", nargs="+")
    p_cmp.add_argument("--save", dest="save_slug", default=None, help="Save markdown report to comparisons/<slug>.md")
    p_cmp.add_argument("--title", default=None)

    sub.add_parser("comparisons", parents=[common], help="List saved multi-skill comparison reports")

    p_sup = sub.add_parser("supersede", parents=[common], help="Mark a skill rejected and superseded by a winning skill")
    p_sup.add_argument("old_id")
    p_sup.add_argument("--by", dest="winner_id", required=True)
    p_sup.add_argument("--reason", default="")
    p_sup.add_argument("--comparison", dest="comparison_slug", default=None)

    p_rec = sub.add_parser("recommend", parents=[common], help="Recommend skills from private vault for a scenario")
    p_rec.add_argument("query", help="Requirement or scenario description")
    p_rec.add_argument("--alt-query", default=None, help="Optional translated keywords in the other language for fair bilingual matching")
    p_rec.add_argument("--top", type=int, default=5)
    p_rec.add_argument("--stage", default=None)
    p_rec.add_argument("--stack", default=None)
    p_rec.add_argument("--verified-only", action="store_true")

    # activate / deactivate / active
    p_act = sub.add_parser("activate", parents=[common], help="Mount a skill into .agents/skills/ for trial")
    p_act.add_argument("skill_id")
    p_act.add_argument("--variant", choices=("upstream", "custom"), default=None)
    p_act.add_argument("--mode", choices=("copy", "link", "junction", "symlink"), default=None)
    p_act.add_argument("--allow-high-risk", action="store_true")

    p_dea = sub.add_parser("deactivate", parents=[common], help="Unmount trial skill(s) from .agents/skills/")
    p_dea.add_argument("skill_id", nargs="?", default=None)
    p_dea.add_argument("--all", dest="all_skills", action="store_true")

    sub.add_parser("active", parents=[common], help="List currently mounted trial skills")

    # customize / diff / mark-merged / reset-custom
    p_cus = sub.add_parser("customize", parents=[common], help="Fork upstream/ into base/ + custom/ for local edits")
    p_cus.add_argument("skill_id")

    p_dif = sub.add_parser("diff", parents=[common], help="Show 2-way or true 3-way diff")
    p_dif.add_argument("skill_id")
    p_dif.add_argument("--mode", choices=("upstream-custom", "base-upstream", "base-custom", "3way"), default="upstream-custom")

    p_mm = sub.add_parser("mark-merged", parents=[common], help="Advance base/ to latest upstream/ after merging")
    p_mm.add_argument("skill_id")

    p_rc = sub.add_parser("reset-custom", parents=[common], help="Conservatively move custom/ and base/ to vault/.trash/ and revert to upstream/")
    p_rc.add_argument("skill_id")
    p_rc.add_argument("--confirm", dest="confirm_name", default=None, help="Must match exact skill_id to execute (omit to preview)")

    # collisions / budget / reindex / dashboard / doctor
    p_col = sub.add_parser("collisions", parents=[common], help="Check trigger description overlaps across skills")
    p_col.add_argument("--profile", default=None)

    p_bud = sub.add_parser("budget", parents=[common], help="Compute 3-tier context token budget")
    p_bud.add_argument("--profile", default=None)

    sub.add_parser("reindex", parents=[common], help="Rebuild index/catalog.json and CATALOG.md")
    sub.add_parser("dashboard", parents=[common], help="Generate offline interactive index/dashboard.html")

    p_doc = sub.add_parser("doctor", parents=[common], help="Check workspace health and optionally auto-fix")
    p_doc.add_argument("--fix", action="store_true")

    # profile / export-curated / pack
    p_prof = sub.add_parser("profile", parents=[common], help="Manage and inspect hybrid skill Profiles")
    prof_sub = p_prof.add_subparsers(dest="prof_cmd", required=True)
    prof_sub.add_parser("list", parents=[common], help="List configured profiles")
    p_pchk = prof_sub.add_parser("check", parents=[common], help="Run security, token, collision, and CLI check on a profile")
    p_pchk.add_argument("name")
    p_pcr = prof_sub.add_parser("create", parents=[common], help="Create a new hybrid Profile")
    p_pcr.add_argument("name")
    p_pcr.add_argument("--description", default="")
    p_pcr.add_argument("--include", default=None, help="Comma-separated explicit skill IDs")
    p_pcr.add_argument("--exclude", default=None, help="Comma-separated excluded skill IDs")
    p_pcr.add_argument("--statuses", default=None, help="Comma-separated matched statuses")
    p_pcr.add_argument("--categories", default=None, help="Comma-separated category prefixes (e.g. work/*,agent/*)")
    p_pcr.add_argument("--tags", default=None, help="Comma-separated matched tags")
    p_pcr.add_argument("--variant", dest="variant_preference", choices=("custom_first", "upstream"), default="custom_first")
    p_pcr.add_argument("--overwrite", action="store_true")
    p_ped = prof_sub.add_parser("edit", parents=[common], help="Edit an existing Profile")
    p_ped.add_argument("name")
    p_ped.add_argument("--description", default=None)
    p_ped.add_argument("--add", dest="add_skills", default=None, help="Comma-separated skill IDs to add to include")
    p_ped.add_argument("--remove", dest="remove_skills", default=None, help="Comma-separated skill IDs to remove from include")
    p_ped.add_argument("--exclude", dest="exclude_skills", default=None, help="Comma-separated skill IDs to exclude")
    p_ped.add_argument("--statuses", default=None)
    p_ped.add_argument("--categories", default=None)
    p_ped.add_argument("--tags", default=None)
    p_ped.add_argument("--variant", dest="variant_preference", choices=("custom_first", "upstream"), default=None)
    p_pdel = prof_sub.add_parser("delete", parents=[common], help="Conservatively delete a Profile (snapshots to vault/.trash/)")
    p_pdel.add_argument("name")
    p_pdel.add_argument("--confirm", dest="confirm_name", default=None, help="Must match exact profile name")
    p_pdel.add_argument("--force-builtin", action="store_true")
    p_pinit_ent = prof_sub.add_parser("init-enterprise", parents=[common], help="Add the 5 enterprise role blueprint profiles")
    p_pinit_ent.add_argument("--overwrite", action="store_true")

    # Enterprise governance: policy, approve, audit-log, eval-triggers, ci-check, insights
    p_pol = sub.add_parser("policy", parents=[common], help="View or update enterprise governance policy (config/policy.json)")
    pol_sub = p_pol.add_subparsers(dest="pol_cmd", required=True)
    pol_sub.add_parser("show", parents=[common], help="Show current policy.json")
    p_pset = pol_sub.add_parser("set", parents=[common], help="Update policy.json fields")
    p_pset.add_argument("--mode", choices=("personal", "enterprise"), default=None)
    p_pset.add_argument("--org-name", default=None)
    p_pset.add_argument("--allowed-domains", default=None, help="Comma-separated allowed source domains")
    p_pset.add_argument("--blocked-domains", default=None, help="Comma-separated blocked source domains")
    p_pset.add_argument("--blocked-licenses", default=None, help="Comma-separated blocked license substrings")
    p_pset.add_argument("--require-approved-for-deploy", choices=("true", "false"), default=None)
    p_pset.add_argument("--require-review-for-medium", choices=("true", "false"), default=None)
    p_pset.add_argument("--max-metadata-tokens", type=int, default=None)
    p_pset.add_argument("--max-collision-jaccard", type=float, default=None)

    p_app = sub.add_parser("approve", parents=[common], help="Update enterprise ownership, roles, and hash-bound approval status")
    p_app.add_argument("skill_id")
    p_app.add_argument("--status", choices=("draft", "pending_review", "approved", "deprecated"), default="approved")
    p_app.add_argument("--owner", default=None)
    p_app.add_argument("--department", default=None)
    p_app.add_argument("--roles", default=None, help="Comma-separated roles (ai-dev,ai-pm,qa-devops,data-ops,design-docs)")
    p_app.add_argument("--visibility", choices=("private", "team", "enterprise"), default=None)
    p_app.add_argument("--note", default="")
    p_app.add_argument("--reviewer", default="local")

    p_alog = sub.add_parser("audit-log", parents=[common], help="Inspect append-only governance audit trail")
    p_alog.add_argument("--limit", type=int, default=50)
    p_alog.add_argument("--action", default=None)
    p_alog.add_argument("--actor", default=None)
    p_alog.add_argument("--target", default=None)

    p_ev = sub.add_parser("eval-triggers", parents=[common], help="Run offline bilingual trigger simulation using eval_cases.json")
    p_ev.add_argument("skill_id", nargs="?", default=None)

    p_ci = sub.add_parser("ci-check", parents=[common], help="Run enterprise CI/CD gate checks on vault or profile")
    p_ci.add_argument("--profile", default=None)
    p_ci.add_argument("--strict", action="store_true")

    sub.add_parser("insights", parents=[common], help="Show enterprise governance KPIs and role coverage")

    # Team Registry, Lockfile, Air-Gapped Bundle
    p_reg = sub.add_parser("registry", parents=[common], help="Manage enterprise central skill registries")
    reg_sub = p_reg.add_subparsers(dest="reg_cmd", required=True)
    reg_sub.add_parser("list", parents=[common], help="List subscribed team registries")
    p_ra = reg_sub.add_parser("add", parents=[common], help="Subscribe to a team vault, Git repo, or bundle URL")
    p_ra.add_argument("name")
    p_ra.add_argument("source")
    p_ra.add_argument("--kind", choices=("auto", "local_vault", "git", "bundle"), default="auto")
    p_ra.add_argument("--ref", default="")
    p_ra.add_argument("--description", default="")
    p_rrg = reg_sub.add_parser("remove", parents=[common], help="Remove a subscribed registry")
    p_rrg.add_argument("name")
    p_rsy = reg_sub.add_parser("sync", parents=[common], help="Sync skills and profiles from subscribed registry(s)")
    p_rsy.add_argument("name", nargs="?", default=None)
    p_rsy.add_argument("--auto-adopt", action="store_true")

    p_lk = sub.add_parser("lock", parents=[common], help="Generate or verify deterministic bunker.lock.json")
    lk_sub = p_lk.add_subparsers(dest="lk_cmd", required=True)
    p_lkg = lk_sub.add_parser("generate", parents=[common], help="Generate bunker.lock.json")
    p_lkg.add_argument("--profile", default=None)
    p_lkg.add_argument("-o", "--output", default=None)
    p_lkv = lk_sub.add_parser("verify", parents=[common], help="Verify vault matches bunker.lock.json")
    p_lkv.add_argument("lock_file", nargs="?", default=None)

    p_bd = sub.add_parser("bundle", parents=[common], help="Export or import air-gapped enterprise offline bundles (.zip)")
    bd_sub = p_bd.add_subparsers(dest="bd_cmd", required=True)
    p_bde = bd_sub.add_parser("export", parents=[common], help="Export self-contained offline bundle archive")
    p_bde.add_argument("--profile", default="curated-all")
    p_bde.add_argument("-o", "--output", default=None)
    p_bde.add_argument("--no-policy", action="store_true")
    p_bde.add_argument("--no-reports", action="store_true")
    p_bdi = bd_sub.add_parser("import", parents=[common], help="Offline-import and verify an enterprise bundle archive")
    p_bdi.add_argument("bundle_file")
    p_bdi.add_argument("--overwrite-profiles", action="store_true")
    p_bdi.add_argument("--apply-policy", action="store_true")

    # Local / Team Web Workbench
    p_web = sub.add_parser("web", aliases=["serve"], parents=[common], help="Launch interactive Web Workbench (local or enterprise team mode)")
    p_web.add_argument("--host", default=None, help="Bind host (defaults to 127.0.0.1 for local, 0.0.0.0 for team)")
    p_web.add_argument("--port", type=int, default=8765, help="Preferred port (auto-increments if occupied)")
    p_web.add_argument("--mode", choices=("local", "team"), default="local", help="local personal mode or enterprise team portal mode")
    p_web.add_argument("--admin-token", default=None, help="Admin token for team mode (or env SKILL_BUNKER_ADMIN_TOKEN)")
    p_web.add_argument("--no-open", action="store_true", help="Do not auto-open browser window")

    p_ec = sub.add_parser("export-curated", parents=[common], help="Export flattened curated folder + ATTRIBUTIONS.md")
    p_ec.add_argument("--profile", default="curated-all")
    p_ec.add_argument("--out", default=None)
    p_ec.add_argument("--allow-high-risk", action="store_true")

    p_pk = sub.add_parser("pack", parents=[common], help="Export or import copyright-safe declarative Skill Packs")
    pk_sub = p_pk.add_subparsers(dest="pk_cmd", required=True)
    p_pke = pk_sub.add_parser("export", parents=[common], help="Export profile as a shareable Skill Pack JSON")
    p_pke.add_argument("profile")
    p_pke.add_argument("-o", "--output", required=True)
    p_pke.add_argument("--title", default="")
    p_pke.add_argument("--author", default="")
    p_pki = pk_sub.add_parser("import", parents=[common], help="Import a shared Skill Pack JSON")
    p_pki.add_argument("pack_file")
    p_pki.add_argument("--force", action="store_true")

    # scan-project (read-only tech stack & existing skill inspection for Mode 1 cross-project workflows)
    p_sp = sub.add_parser("scan-project", parents=[common], help="Read-only scan of a project folder's tech stack, Git status, and existing skills")
    p_sp.add_argument("project_dir", help="Path to the target project's root directory")

    # target / deploy / deploy-profile / undeploy / deploy-status / sync / pull-back
    p_tgt = sub.add_parser("target", parents=[common], help="Manage deployment targets (global & project path groups)")
    tgt_sub = p_tgt.add_subparsers(dest="tgt_cmd", required=True)
    tgt_sub.add_parser("init", parents=[common], help="Auto-detect and add local AI tool global directories")
    p_ta = tgt_sub.add_parser("add", parents=[common], help="Add or update a target alias (supports multiple paths)")
    p_ta.add_argument("alias")
    p_ta.add_argument("paths", nargs="+", help="One or more target skills directories")
    p_ta.add_argument("--mode", choices=("copy", "link", "junction", "symlink"), default="copy")
    p_ta.add_argument("--scope", choices=("project", "global"), default="project")
    p_ta.add_argument("--description", default="")
    p_tap = tgt_sub.add_parser("add-project", parents=[common], help="Smartly register a project root (auto-maps .agents/skills + detected IDE skill dirs)")
    p_tap.add_argument("alias", help="Short project alias (e.g. my-app)")
    p_tap.add_argument("project_dir", help="Project root folder path (no need to append .agents/skills)")
    p_tap.add_argument("--ides", default="auto", help="auto or comma-separated subset of: agents,claude,cursor,codex")
    p_tap.add_argument("--mode", choices=("copy", "link", "junction", "symlink"), default="copy")
    p_tap.add_argument("--description", default="")
    tgt_sub.add_parser("list", parents=[common], help="List registered deployment targets")

    p_dep = sub.add_parser("deploy", parents=[common], help="Deploy a skill to a global or project target")
    p_dep.add_argument("skill_id")
    p_dep.add_argument("--to", dest="target_alias", required=True)
    p_dep.add_argument("--variant", choices=("upstream", "custom"), default=None)
    p_dep.add_argument("--mode", choices=("copy", "link", "junction", "symlink"), default=None)
    p_dep.add_argument("--local-only", action="store_true", help="Write deployed path into target .git/info/exclude")
    p_dep.add_argument("--trial", action="store_true", help="Mark deployment as a real-project canary trial")
    p_dep.add_argument("--allow-high-risk", action="store_true")

    p_dp = sub.add_parser("deploy-profile", parents=[common], help="Deploy an entire Profile to a target")
    p_dp.add_argument("profile")
    p_dp.add_argument("--to", dest="target_alias", required=True)
    p_dp.add_argument("--mode", choices=("copy", "link", "junction", "symlink"), default=None)
    p_dp.add_argument("--local-only", action="store_true")
    p_dp.add_argument("--allow-high-risk", action="store_true")

    p_ud = sub.add_parser("undeploy", parents=[common], help="Conservatively remove a managed deployed skill (refuses drifted copies unless --force)")
    p_ud.add_argument("skill_id")
    p_ud.add_argument("--from", dest="target_alias", required=True)
    p_ud.add_argument("--force", action="store_true", help="Proceed even if external copy was manually modified (moves copy to vault/.trash/)")

    sub.add_parser("deploy-status", parents=[common], help="Check synced/outdated/drifted/missing deployments")

    p_ins = sub.add_parser("installed", parents=[common], help="Reverse-lookup skills currently installed on each target with token totals")
    p_ins.add_argument("--to", dest="target_alias", default=None, help="Filter by specific target alias (e.g. global-all)")

    p_sy = sub.add_parser("sync", parents=[common], help="Sync outdated deployments from vault")
    p_sy.add_argument("--to", dest="target_alias", default=None)
    p_sy.add_argument("--skill", dest="skill_id", default=None)
    p_sy.add_argument("--force", action="store_true", help="Overwrite drifted targets")
    p_sy.add_argument("--allow-high-risk", action="store_true")

    p_pb = sub.add_parser("pull-back", parents=[common], help="Preview or backport target project edits into custom/")
    p_pb.add_argument("skill_id")
    p_pb.add_argument("--from", dest="target_alias", required=True)
    p_pb.add_argument("--path", dest="exact_path", default=None, help="Explicit deployed folder path when multiple paths drifted differently")
    p_pb.add_argument("--apply", action="store_true", help="Apply backport into custom/")
    p_pb.add_argument("--sync-siblings", action="store_true", help="After --apply, also align sibling paths in the same target group")

    # llm (optional standalone BYOK / Ollama configuration)
    p_llm = sub.add_parser("llm", parents=[common], help="Configure optional standalone LLM (OpenAI/DeepSeek/Qwen/Gemini/Ollama)")
    llm_sub = p_llm.add_subparsers(dest="llm_cmd", required=True)
    p_lc = llm_sub.add_parser("config", parents=[common], help="Save LLM endpoint and model to config/llm.local.json")
    p_lc.add_argument("--preset", choices=("openai", "deepseek", "qwen", "gemini", "openrouter", "ollama"), default=None)
    p_lc.add_argument("--base-url", default=None)
    p_lc.add_argument("--api-key", default=None)
    p_lc.add_argument("--model", default=None)
    p_lc.add_argument("--timeout", type=int, default=None)
    p_lc.add_argument("--temperature", type=float, default=None)
    llm_sub.add_parser("show", parents=[common], help="Show masked LLM config and available presets")
    llm_sub.add_parser("test", parents=[common], help="Test connectivity to configured LLM endpoint")

    # ai (standalone LLM-powered analyze, triage, compare, recommend)
    p_ai = sub.add_parser("ai", parents=[common], help="Run standalone LLM analysis, fast triage, comparison, or recommendation")
    ai_sub = p_ai.add_subparsers(dest="ai_cmd", required=True)
    p_aa = ai_sub.add_parser("analyze", parents=[common], help="Deep-analyze a skill and write analysis.md + eval_cases.json + meta")
    p_aa.add_argument("skill_id")
    p_aa.add_argument("--variant", choices=("upstream", "custom"), default=None)
    p_aa.add_argument("--no-apply", action="store_true", help="Preview JSON analysis without modifying files")
    p_at = ai_sub.add_parser("triage", parents=[common], help="Batch fast-triage inbox skills (80/20 filter)")
    p_at.add_argument("--limit", type=int, default=20)
    p_at.add_argument("--auto-reject", action="store_true", help="Automatically mark LLM-rejected items as rejected")
    p_at.add_argument("--no-apply", action="store_true")
    p_ac = ai_sub.add_parser("compare", parents=[common], help="Head-to-head LLM comparison and winner/merge verdict")
    p_ac.add_argument("skill_ids", nargs="+")
    p_ac.add_argument("--save", dest="save_slug", default=None)
    p_ac.add_argument("--title", default=None)
    p_ar = ai_sub.add_parser("recommend", parents=[common], help="Multi-slot LLM recommendation from private vault")
    p_ar.add_argument("query", help="Real-world life, work, or engineering requirement")
    p_ar.add_argument("--top", type=int, default=5)

    return parser


def _handle_init(args: argparse.Namespace) -> dict[str, Any]:
    target_dir = args.directory
    set_default = args.set_default
    init_git = args.git

    if not target_dir:
        default_dir = str((Path.home() / "my-skill-bunker").resolve())
        if sys.stdin.isatty() and not args.as_json:
            print("Welcome to skill-bunker! Let's choose a folder for your personal Skills vault.")
            entered = input(f"Skills vault folder [{default_dir}]: ").strip()
            target_dir = entered or default_dir
            if not set_default:
                ans = input("Set as default workspace in ~/.skill-bunker/config.json? [Y/n]: ").strip().lower()
                set_default = ans in ("", "y", "yes")
            if not init_git:
                ans_g = input("Initialize a standalone Git repo in this vault for private backup? [Y/n]: ").strip().lower()
                init_git = ans_g in ("", "y", "yes")
        else:
            target_dir = default_dir

    return init_workspace(target_dir, set_default=set_default, init_git=init_git, force=args.force)


def _dispatch(args: argparse.Namespace) -> tuple[Any, str | None]:
    cmd = args.command

    if cmd == "init":
        res = _handle_init(args)
        lines = [
            f"Initialized skill-bunker workspace: {res['workspace']}",
            f"Installed meta-skills: {', '.join(res['meta_skills_installed'])}",
            f"Offline dashboard: {res['dashboard_html']}",
        ]
        if res["set_as_default"]:
            lines.append("Saved as default workspace in ~/.skill-bunker/config.json")
        for w in res.get("warnings", []):
            lines.append(f"WARNING: {w}")
        return (res, "\n".join(lines))

    if cmd == "workspace":
        if args.ws_cmd == "show":
            res = show_workspace_status(args.workspace)
            text = (
                f"Active workspace : {res['active_workspace'] or '(none)'}\n"
                f"Default workspace: {res['default_workspace'] or '(none)'}\n"
                f"Global config    : {res['global_config_path']}"
            )
            return (res, text)
        res = use_workspace(args.directory)
        return (res, f"Default workspace switched to: {res['default_workspace']}")

    if cmd == "demo":
        res = create_demo_workspace(args.directory, set_default=args.set_default)
        lines = [
            f"Demo workspace ready: {res['workspace']}",
            f"Seeded skills: {', '.join(res['seeded_skills'])}",
            f"Dashboard: {res['dashboard_html']}",
            "",
            "Try these commands:",
            *[f"  {c}" for c in res["next_steps"]],
        ]
        return (res, "\n".join(lines))

    if cmd == "scan-project":
        res = scan_project(args.project_dir)
        lines = [
            f"Project `{res['project_name']}` ({res['project_root']})",
            f"  Git repo       : {res['is_git_repo']} (recommend --local-only: {res['recommended_local_only']})",
            f"  Tech stack     : {', '.join(res['tech_stack']) or 'none detected'}",
            f"  Skill dirs     : {', '.join(res['recommended_skill_paths'])}",
            f"  Existing skills: {res['existing_skill_count']}",
        ]
        for s in res["existing_skills"]:
            lines.append(f"    - [{s['ide']}] {s['name']} (~{s['metadata_tokens']} tok) — {s['description']}")
        return (res, "\n".join(lines))

    ws = resolve_workspace(args.workspace)

    if cmd == "wish":
        if args.wish_cmd == "add":
            res = wish_add(ws, args.url, note=args.note, category=args.category)
            return (res, f"Saved to wishlist: {res['url']}")
        if args.wish_cmd == "list":
            items = wish_list(ws)
            lines = [f"{i+1}. {it['url']}  ({it.get('category') or '-'})  {it.get('note', '')}" for i, it in enumerate(items)]
            return ({"count": len(items), "items": items}, "\n".join(lines) or "Wishlist is empty.")
        if args.wish_cmd == "remove":
            res = wish_remove(ws, args.target)
            return (res, f"Removed from wishlist: {res['url']}")
        res = wish_import_all(ws, force=args.force)
        return (res, f"Wishlist import finished: {res['imported_count']} imported, {res['failed_count']} failed/skipped.")

    if cmd == "import-local":
        res = import_local(
            ws, args.path, skill_id=args.skill_id, category=args.category, import_all=args.import_all, force=args.force
        )
        if "imported" in res:
            ids = ", ".join(x["id"] for x in res["imported"])
            return (res, f"Imported {res['imported_count']} skill(s) from zip: {ids}")
        return (res, f"Imported `{res['id']}` (risk={res['risk_level']}, os={res['os_compat']}, license={res['license']}, ~{res['metadata_tokens']} meta / ~{res['total_bundle_tokens']} bundle tok)")

    if cmd == "import-git":
        if args.scan:
            res = scan_git(ws, args.url, ref=args.ref)
            lines = [f"Repo: {res['repo_url']} ({res['ref']} @ {res['commit'][:8]}) — {res['count']} skill(s)"]
            for c in res["candidates"]:
                dup = f" [DUP of {c['duplicate_of']}]" if c["duplicate_of"] else ""
                lines.append(f"  - {c['name']} ({c['subpath'] or '.'}) | risk={c['risk_level']} | ~{c['metadata_tokens']} tok{dup}")
            return (res, "\n".join(lines))
        res = import_git(
            ws,
            args.url,
            subpath=args.subpath,
            ref=args.ref,
            skills=_split_csv(args.skills),
            import_all=args.import_all,
            skill_id=args.skill_id,
            category=args.category,
            force=args.force,
        )
        ids = ", ".join(x["id"] for x in res["imported"])
        return (res, f"Imported {res['imported_count']} skill(s): {ids}")

    if cmd == "import-url":
        res = import_url(ws, args.url, skill_id=args.skill_id, category=args.category, force=args.force)
        if "imported" in res:
            ids = ", ".join(x["id"] for x in res["imported"])
            return (res, f"Imported {res['imported_count']} skill(s) from URL: {ids}")
        return (res, f"Imported `{res['id']}` from URL (risk={res['risk_level']}, license={res['license']})")

    if cmd == "import-npx":
        res = import_npx(ws, args.package, skill_id=args.skill_id, category=args.category, force=args.force)
        ids = ", ".join(x["id"] for x in res["imported"])
        return (res, f"Captured {res['imported_count']} skill(s) via npx: {ids}")

    if cmd == "ingest":
        from_path = None
        target_alias = None
        if args.from_source:
            targets_cfg = read_json(ws.targets_local, {"targets": {}}) or {"targets": {}}
            if args.from_source in (targets_cfg.get("targets") or {}):
                target_alias = args.from_source
            else:
                from_path = args.from_source
        res = ingest_skills(ws, from_path=from_path, target_alias=target_alias, clean_source=args.clean_source, force=args.force)
        return (res, f"Ingested {res['imported_count']} skill(s); skipped {len(res['skipped'])}.")

    if cmd == "import-text":
        raw_text = args.text
        if raw_text is None and args.file_path:
            raw_text = Path(args.file_path).expanduser().read_text(encoding="utf-8", errors="replace")
        elif raw_text is None and not sys.stdin.isatty():
            raw_text = sys.stdin.read()
        if not raw_text:
            raise SkillBunkerError("Provide --text, --file, or pipe content via stdin.")
        res = import_text(
            ws,
            raw_text,
            skill_id=args.skill_id,
            name=args.name,
            description=args.description,
            category=args.category,
            source_url=args.source_url,
            note=args.note,
            force=args.force,
        )
        return (res, f"Imported pasted text as `{res['id']}` (risk={res['risk_level']}, ~{res['metadata_tokens']} meta tok)")

    if cmd == "backup":
        res = backup_vault(ws, output_path=args.output)
        return (res, f"Created secret-free backup ({res['file_count']} files, {res['size_bytes']} bytes) -> {res['backup_path']}")

    if cmd == "new":
        res = create_new_skill(ws, args.skill_id, description=args.description, category=args.category, license_name=args.license_name)
        return (res, f"Created original skill `{res['id']}` at {res['skill_dir']}")

    if cmd == "check-updates":
        res = check_updates(ws, skill_id=args.skill_id)
        lines = [f"Checked {res['checked_count']} git-tracked skill(s); {res['updates_count']} update(s) available."]
        for u in res["updates"]:
            lines.append(f"  - {u['id']}: {u['local_commit'][:8]} -> {u['remote_commit'][:8]}")
        return (res, "\n".join(lines))

    if cmd == "update":
        res = update_upstream(ws, args.skill_id)
        msg = f"Updated `{res['id']}` upstream (changed={res['changed']}, risk={res['risk_level']})"
        if res["upstream_updated"]:
            msg += f"\nNOTICE: Local custom/ exists; run `skill-bunker diff {res['id']} --mode 3way` to merge upstream changes."
        return (res, msg)

    if cmd == "prune-rejected":
        res = prune_rejected(ws, dry_run=args.dry_run)
        prefix = "[DRY-RUN] Would prune" if res["dry_run"] else "Pruned"
        return (res, f"{prefix} {res['pruned_count']} rejected skill(s), freeing {res['freed_bytes']} bytes (metadata & reports preserved).")

    if cmd == "audit":
        res = audit_skill(ws, args.skill_id, variant=args.variant)
        sec = res["security"]
        env = res["environment"]
        lines = [
            f"Audit `{res['id']}` ({res['variant']}): risk={sec['risk_level']} (reviewed={res['reviewed']}) | os_compat={env['os_compat']}",
            f"CLI tools — installed: {', '.join(res['local_cli']['installed']) or 'none'} | missing: {', '.join(res['local_cli']['missing']) or 'none'}",
        ]
        for f in sec["findings"]:
            lines.append(f"  [{f['severity'].upper()}] {f['rule_id']} at {f['file']}:{f['line']} — {f['plain_explanation']}")
        return (res, "\n".join(lines))

    if cmd == "risk-review":
        approved = False if args.revoke else bool(args.approved)
        res = review_risk(ws, args.skill_id, approved=approved, note=args.note)
        return (res, f"Updated security review for `{res['id']}`: reviewed={res['reviewed']}")

    if cmd == "list":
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
            v = m.get("active_variant", "upstream")
            risk = ((m.get("security") or {}).get(v) or (m.get("security") or {}).get("upstream") or {}).get("risk_level", "low")
            score = (m.get("rating") or {}).get("overall")
            score_s = f"{score}" if score is not None else "-"
            lines.append(
                f"{m['id']:28s} | {m.get('category',''):24s} | {m.get('status',''):10s} | {m.get('eval_level','L0'):2s} | {score_s:4s} | risk={risk:6s} | {m.get('summary') or m.get('description','')[:45]}"
            )
        return ({"count": len(items), "skills": items}, "\n".join(lines) or "No matching skills.")

    if cmd == "show":
        res = get_skill_detail(ws, args.skill_id)
        m = res["meta"]
        lines = [
            f"ID       : {m['id']} ({m.get('category')})",
            f"Status   : {m.get('status')} | Eval: {m.get('eval_level')} | Variant: {m.get('active_variant')} | Rating: {(m.get('rating') or {}).get('overall')}",
            f"Summary  : {m.get('summary') or '(none)'}",
            f"License  : {(m.get('source') or {}).get('license', 'Unknown')} | Source: {(m.get('source') or {}).get('url') or (m.get('source') or {}).get('type')}",
            f"Active   : {'YES' if res['active'] else 'no'} | Deployments: {len(res['deployments'])}",
            f"Reports  : {res['reports']['analysis']}",
        ]
        return (res, "\n".join(lines))

    if cmd == "meta":
        rating_dict = {}
        for k in ("overall", "safety", "quality", "reliability", "cost"):
            val = getattr(args, k)
            if val is not None:
                rating_dict[k] = val
        app_dict = {}
        if args.use_when is not None:
            app_dict["use_when"] = _split_csv(args.use_when)
        if args.avoid_when is not None:
            app_dict["avoid_when"] = _split_csv(args.avoid_when)
        if args.tech_stack is not None:
            app_dict["tech_stack"] = _split_csv(args.tech_stack)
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
        return (res, f"Updated metadata for `{res['id']}` (status={res['status']}, eval_level={res['eval_level']}, category={res['category']})")

    if cmd == "catalog-brief":
        res = export_catalog_brief(
            ws,
            include_rejected=args.include_rejected,
            category_prefix=args.category,
            statuses=_split_csv(args.status),
            pinned_only=args.pinned_only,
            compact=args.compact,
        )
        lines = [
            f"Catalog brief: {res['skill_count']} skill(s) (~{res['estimated_tokens']} tok), {len(res['rejected_pitfalls'])} rejected pitfall(s). Groups: {res['category_counts']}"
        ]
        for s in res["skills"]:
            lines.append(f"  - [{s['eval_level']}|{s['status']}|{s.get('language', 'en')}] {s['id']} ({s['category']}): {s['summary']}")
        return (res, "\n".join(lines))

    if cmd == "delete":
        res = delete_skill(
            ws,
            args.skill_id,
            confirm_name=args.confirm_name,
            force_unlock=args.force_unlock,
            purge=args.purge,
        )
        if res.get("dry_run"):
            imp = res["impact"]
            lines = [
                f"[PREVIEW ONLY] Skill `{res['skill_id']}` ({imp['size_bytes']} bytes, pinned={imp['pinned']}, custom={imp['has_custom']}, deployed={imp['deployed_targets'] or 'none'})",
            ]
            for b in res["blockers"]:
                lines.append(f"  LOCK: {b}")
            lines.append(res["hint"])
            return (res, "\n".join(lines))
        return (res, f"Deleted `{res['skill_id']}`. {res['restore_hint']}")

    if cmd == "trash":
        if args.tr_cmd == "list":
            res = trash_list(ws)
            lines = [f"Trash (`{res['trash_dir']}`): {res['count']} item(s), {res['total_bytes']} bytes"]
            for e in res["entries"]:
                lines.append(f"  - {e['trash_id']} [{e['action']}] {e['skill_id']} ({e['size_bytes']} bytes, {e['created_at']})")
            return (res, "\n".join(lines))
        if args.tr_cmd == "restore":
            res = restore_from_trash(ws, args.trash_id)
            return (res, f"Restored `{res['trash_id']}` -> {res['restored_to']}")
        res = empty_trash(ws, confirm_token=args.confirm_token)
        if res.get("dry_run"):
            return (res, f"[PREVIEW ONLY] Trash has {res['count']} item(s) ({res['total_bytes']} bytes). {res['hint']}")
        return (res, f"Permanently emptied {res['removed_count']} item(s) ({res['freed_bytes']} bytes) from vault/.trash/.")

    if cmd == "compare":
        res = compare_skills(ws, args.skill_ids, save_slug=args.save_slug, title=args.title)
        lines = [f"Compared: {', '.join(res['skills'])}", f"Common terms: {', '.join(res['common_terms'][:15]) or '(none)'}"]
        for r in res["rows"]:
            lines.append(
                f"  - {r['id']}: status={r['status']}, eval={r['eval_level']}, score={r['overall']}, tok={r['metadata_tokens']}/{r['skill_md_tokens']}/{r['total_bundle_tokens']}, risk={r['risk_level']}"
            )
        if res["saved_file"]:
            lines.append(f"Saved report: {res['saved_file']}")
        return (res, "\n".join(lines))

    if cmd == "comparisons":
        items = list_comparisons(ws)
        lines = [f"  - {c['slug']}: {c['title']} ({c['file']})" for c in items]
        return ({"count": len(items), "comparisons": items}, "\n".join(lines) or "No comparison reports yet.")

    if cmd == "supersede":
        res = supersede_skill(ws, args.old_id, args.winner_id, reason=args.reason, comparison_slug=args.comparison_slug)
        return (res, f"Marked `{res['superseded']}` as rejected and superseded by `{res['winner']}`.")

    if cmd == "recommend":
        res = recommend_for_scenario(
            ws,
            args.query,
            alt_query=args.alt_query,
            top_n=args.top,
            stage=args.stage,
            stack=args.stack,
            include_inbox=not args.verified_only,
        )
        lines = [f"Recommendations for: {res['query']}"]
        if res["recommended"]:
            lines.append("Verified Vault Picks:")
            for r in res["recommended"]:
                cav = f" | Caveats: {'; '.join(r['caveats'])}" if r["caveats"] else ""
                lines.append(f"  * [{r['eval_level']}|{r['status']}] {r['id']} (score={r['score']}, rating={r['overall_rating']}) — {r['summary']}{cav}")
        if res["vault_candidates"]:
            lines.append("Unverified Vault Candidates:")
            for r in res["vault_candidates"]:
                lines.append(f"  - [{r['eval_level']}|{r['status']}] {r['id']} (score={r['score']}) — {r['summary']}")
        if res["rejected_warnings"]:
            lines.append("Past Pitfall Warnings (Rejected):")
            for w in res["rejected_warnings"]:
                alt = f" -> Use `{w['superseded_by']}` instead" if w["superseded_by"] else ""
                lines.append(f"  ! {w['id']}: {w['rejection_reason']}{alt}")
        bh = res["bundle_health"]
        lines.append(
            f"Bundle Health: ~{bh['budget']['total_metadata_tokens']} always-on tok | {len(bh['collisions'])} collision(s) | missing CLI: {', '.join(bh['missing_cli_tools']) or 'none'}"
        )
        return (res, "\n".join(lines))

    if cmd == "activate":
        res = activate_skill(ws, args.skill_id, variant=args.variant, mode=args.mode, allow_high_risk=args.allow_high_risk)
        return (res, f"Activated `{res['id']}` ({res['variant']}, mode={res['mode']}) at {res['mount_path']}\n{res['note']}")

    if cmd == "deactivate":
        res = deactivate_skill(ws, args.skill_id, all_skills=args.all_skills)
        return (res, f"Deactivated {res['deactivated_count']} skill(s): {', '.join(res['deactivated']) or 'none'}")

    if cmd == "active":
        res = list_active(ws)
        lines = [f"  - {a['id']} ({a['variant']}, mode={a['mode']}, on_disk={a['present_on_disk']})" for a in res["active"]]
        return (res, "\n".join(lines) or "No trial skills currently activated.")

    if cmd == "customize":
        res = customize_skill(ws, args.skill_id)
        return (res, f"Prepared custom/ + base/ for `{res['id']}` at {res['custom_dir']}")

    if cmd == "diff":
        res = diff_skill(ws, args.skill_id, mode=args.mode)
        if args.mode == "3way":
            parts = []
            for label, key in (
                ("=== BASE -> UPSTREAM (What upstream changed) ===", "base_to_upstream"),
                ("=== BASE -> CUSTOM (What you customized) ===", "base_to_custom"),
                ("=== UPSTREAM -> CUSTOM (Current net diff) ===", "upstream_to_custom"),
            ):
                block = res[key]
                parts.append(label)
                if not block["has_changes"]:
                    parts.append("  (no differences)")
                else:
                    for fd in block["files"]:
                        parts.append(fd["diff"] or f"  [{fd['status']}] {fd['file']}")
            return (res, "\n".join(parts))
        block = res["diff"]
        if not block["has_changes"]:
            return (res, f"No differences for `{args.skill_id}` ({args.mode}).")
        return (res, "\n".join(fd["diff"] or f"[{fd['status']}] {fd['file']}" for fd in block["files"]))

    if cmd == "mark-merged":
        res = mark_merged(ws, args.skill_id)
        return (res, f"Advanced base/ to latest upstream/ for `{res['id']}` (upstream_updated=False).")

    if cmd == "reset-custom":
        res = reset_custom(ws, args.skill_id, confirm_name=args.confirm_name)
        if res.get("dry_run"):
            return (res, f"[PREVIEW ONLY] {res['hint']}")
        return (res, f"Reset `{res['id']}` back to upstream/ (backed up in trash: {', '.join(res.get('trashed') or [])}).")

    if cmd == "collisions":
        bunker_cfg = read_json(ws.bunker_config, default_bunker_config()) or default_bunker_config()
        metas = [i["meta"] for i in resolve_profile(ws, args.profile)["skills"]] if args.profile else [
            m for m in load_all_metas(ws) if m.get("status") != "rejected"
        ]
        cols = detect_collisions(
            metas,
            warn_threshold=float(bunker_cfg.get("collision_jaccard_warn", 0.25)),
            high_threshold=float(bunker_cfg.get("collision_jaccard_high", 0.45)),
        )
        lines = [
            f"  [{c['severity'].upper()}] {c['skill_a']} <-> {c['skill_b']} (jaccard={c['similarity']}, shared={', '.join(c['shared_terms'])})"
            for c in cols
        ]
        return ({"count": len(cols), "collisions": cols}, "\n".join(lines) or "No trigger collisions detected.")

    if cmd == "budget":
        bunker_cfg = read_json(ws.bunker_config, default_bunker_config()) or default_bunker_config()
        metas = [i["meta"] for i in resolve_profile(ws, args.profile)["skills"]] if args.profile else [
            m for m in load_all_metas(ws) if m.get("status") != "rejected"
        ]
        res = compute_budget(
            metas,
            single_desc_warn=int(bunker_cfg.get("single_description_token_warn", 150)),
            total_metadata_warn=int(bunker_cfg.get("profile_metadata_token_warn", 2500)),
        )
        lines = [
            f"Skills: {res['skill_count']} | Always-on metadata: ~{res['total_metadata_tokens']} tok | SKILL.md: ~{res['total_skill_md_tokens']} tok | Full bundle: ~{res['total_bundle_tokens']} tok"
        ]
        for w in res["warnings"]:
            lines.append(f"  WARNING: {w}")
        return (res, "\n".join(lines))

    if cmd == "reindex":
        res = rebuild_index(ws)
        return (res, f"Reindexed {res['skill_count']} skill(s) and {res['comparison_count']} comparison(s) -> {res['catalog_md']}")

    if cmd == "dashboard":
        res = generate_dashboard(ws)
        return (res, f"Generated offline dashboard: {res['dashboard_html']}")

    if cmd == "doctor":
        res = run_doctor(ws, fix=args.fix)
        lines = [f"Doctor: healthy={res['healthy']}, issues={res['issue_count']}, fixed={res['fixed_count']}"]
        for iss in res["issues"]:
            lines.append(f"  - [{iss['kind']}] {iss['message']}")
        for fx in res["fixes"]:
            lines.append(f"  + FIXED: {fx}")
        return (res, "\n".join(lines))

    if cmd == "profile":
        if args.prof_cmd == "list":
            items = list_profiles(ws)
            lines = [f"  - {p['name']} ({p['skill_count']} skills): {p['description']}" for p in items]
            return ({"profiles": items}, "\n".join(lines) or "No profiles configured.")
        if args.prof_cmd == "create":
            res = create_profile(
                ws,
                args.name,
                description=args.description,
                include=_split_csv(args.include),
                exclude=_split_csv(args.exclude),
                statuses=_split_csv(args.statuses),
                categories=_split_csv(args.categories),
                tags=_split_csv(args.tags),
                variant_preference=args.variant_preference,
                overwrite=args.overwrite,
            )
            return (res, f"Created profile `{res['name']}` ({res['resolved_skill_count']} resolved skills).")
        if args.prof_cmd == "edit":
            res = edit_profile(
                ws,
                args.name,
                description=args.description,
                add_skills=_split_csv(args.add_skills),
                remove_skills=_split_csv(args.remove_skills),
                exclude_skills=_split_csv(args.exclude_skills),
                statuses=_split_csv(args.statuses),
                categories=_split_csv(args.categories),
                tags=_split_csv(args.tags),
                variant_preference=args.variant_preference,
            )
            return (res, f"Updated profile `{res['name']}` ({res['resolved_skill_count']} resolved skills).")
        if args.prof_cmd == "delete":
            res = delete_profile(ws, args.name, confirm_name=args.confirm_name, force_builtin=args.force_builtin)
            if res.get("dry_run"):
                return (res, f"[PREVIEW ONLY] {res['hint']}")
            return (res, f"Deleted profile `{res['name']}` (snapshot saved in trash: {res['backup_trash_id']}).")
        res = check_profile(ws, args.name)
        lines = [
            f"Profile `{res['profile']}` ({res['skill_count']} skills): ~{res['budget']['total_metadata_tokens']} always-on tok | {len(res['collisions'])} collision(s) | {len(res['high_risk_unreviewed'])} high-risk",
            f"Missing local CLIs: {', '.join(res['local_cli']['missing']) or 'none'}",
        ]
        return (res, "\n".join(lines))

    if cmd == "export-curated":
        res = export_curated(ws, profile_name=args.profile, out_dir=args.out, allow_high_risk=args.allow_high_risk)
        return (res, f"Exported {res['exported_count']} skill(s) to {res['out_dir']}\nAttributions: {res['attributions_file']}")

    if cmd == "pack":
        if args.pk_cmd == "export":
            res = pack_export(ws, args.profile, output_path=args.output, pack_title=args.title, author=args.author)
            return (res, f"Exported Skill Pack ({res['skill_count']} skills) -> {res['output_path']}")
        res = pack_import(ws, args.pack_file, force=args.force)
        return (res, f"Imported Skill Pack `{res['pack_title']}`: {res['imported_count']} imported, {res['skipped_count']} skipped, {res['failed_count']} failed.")

    if cmd == "target":
        if args.tgt_cmd == "init":
            res = target_init(ws)
            return (res, f"Detected/initialized targets: added {', '.join(res['added']) or 'none'} (total {res['total_targets']}).")
        if args.tgt_cmd == "add":
            res = target_add(ws, args.alias, args.paths, mode=args.mode, scope=args.scope, description=args.description)
            lines = [f"Saved target `{res['alias']}` ({res['config']['mode']}): {', '.join(res['config']['paths'])}"]
            for w in res.get("warnings") or []:
                lines.append(f"  WARNING: {w}")
            return (res, "\n".join(lines))
        if args.tgt_cmd == "add-project":
            res = target_add_project(
                ws,
                args.alias,
                args.project_dir,
                ides=_split_csv(args.ides),
                mode=args.mode,
                description=args.description,
            )
            lines = [
                f"Registered project `{res['alias']}` ({res['project_root']}) -> {', '.join(res['config']['paths'])}",
                f"  Tech stack: {', '.join(res['tech_stack']) or 'generic'} | Git repo: {res['is_git_repo']} | Existing skills: {res['existing_skill_count']}",
            ]
            for h in res.get("hints") or []:
                lines.append(f"  💡 {h}")
            return (res, "\n".join(lines))
        items = target_list(ws)
        lines = [f"  - {t['alias']} [{t.get('scope')}|{t.get('mode')}]: {', '.join(t['paths'])}" for t in items]
        return ({"targets": items}, "\n".join(lines) or "No targets configured.")

    if cmd == "deploy":
        res = deploy_skill(
            ws,
            args.skill_id,
            args.target_alias,
            variant=args.variant,
            mode=args.mode,
            local_only=args.local_only,
            trial=args.trial,
            allow_high_risk=args.allow_high_risk,
        )
        lines = [f"Deployed `{res['skill_id']}` ({res['variant']}) -> `{res['target_alias']}` ({res['deployed_count']} path(s), local_only={res['local_only']})"]
        for w in res["warnings"]:
            lines.append(f"  WARNING: {w}")
        if res.get("next_step_hint"):
            lines.append(res["next_step_hint"])
        return (res, "\n".join(lines))

    if cmd == "deploy-profile":
        res = deploy_profile(
            ws,
            args.profile,
            args.target_alias,
            mode=args.mode,
            local_only=args.local_only,
            allow_high_risk=args.allow_high_risk,
        )
        hint = (
            res["results"][0].get("next_step_hint", "")
            if res.get("results")
            else ""
        )
        txt = f"Deployed profile `{res['profile']}` ({res['deployed_skills']} skills) -> `{res['target_alias']}`"
        if hint:
            txt += f"\n{hint}"
        return (res, txt)

    if cmd == "undeploy":
        res = undeploy_skill(ws, args.skill_id, args.target_alias, force=args.force)
        extra = f" (also cleaned overlapping ledger: {', '.join(res['also_cleaned_aliases'])})" if res.get("also_cleaned_aliases") else ""
        trash_note = f" | moved copy to trash: {', '.join(res['trashed'])}" if res.get("trashed") else ""
        return (res, f"Undeployed `{res['skill_id']}` from `{res['target_alias']}` ({len(res['removed_paths'])} path(s) removed, {res['git_exclude_cleaned']} exclude entry cleaned){extra}{trash_note}.")

    if cmd == "deploy-status":
        res = check_deployments(ws)
        lines = [f"Deployments: {res['total']} total — {res['summary']}"]
        for d in res["deployments"]:
            flags = []
            if d.get("local_only"):
                flags.append("local-only")
            if d.get("trial"):
                flags.append("trial")
            flag_s = f" [{','.join(flags)}]" if flags else ""
            lines.append(f"  - [{d['state'].upper():8s}] {d['skill_id']} ({d['variant']}) -> {d['target_alias']} ({d['mode']}){flag_s}")
        return (res, "\n".join(lines))

    if cmd == "installed":
        res = list_installed(ws, target_alias=args.target_alias)
        lines = []
        for grp in res["targets"]:
            unm = grp.get("unmanaged_count", 0)
            unm_note = f" + {unm} unmanaged" if unm else ""
            lines.append(
                f"Target `{grp['target_alias']}` ({grp['skill_count']} managed{unm_note}, ~{grp['actual_total_metadata_tokens']} actual always-on tok):"
            )
            for s in grp["skills"]:
                flags = []
                if s["local_only"]:
                    flags.append("local-only")
                if s["trial"]:
                    flags.append("trial")
                flag_s = f" [{','.join(flags)}]" if flags else ""
                lines.append(f"  - [{s['state'].upper():8s}] {s['skill_id']} (~{s['metadata_tokens']} tok){flag_s} — {s['summary']}")
            for u in grp.get("unmanaged_skills") or []:
                lines.append(f"  - [UNMANAGED] {u['name']} (~{u['metadata_tokens']} tok) — {u['hint']}")
        return (res, "\n".join(lines) or "No skills currently installed on external targets.")

    if cmd == "sync":
        res = sync_deployments(ws, target_alias=args.target_alias, skill_id=args.skill_id, force=args.force, allow_high_risk=args.allow_high_risk)
        lines = [f"Synced {res['synced_count']} deployment(s); skipped {res['skipped_drifted_count']} drifted."]
        for s in res["skipped_drifted"]:
            lines.append(f"  ! DRIFTED: {s['skill_id']} -> {s['target_alias']} ({s['hint']})")
        return (res, "\n".join(lines))

    if cmd == "pull-back":
        res = pull_back(
            ws,
            args.skill_id,
            args.target_alias,
            apply=args.apply,
            exact_path=args.exact_path,
            sync_siblings=args.sync_siblings,
        )
        if not res["applied"]:
            diff_b = res["diff"]
            if not diff_b["has_changes"]:
                return (res, f"No differences between lab and `{args.target_alias}` for `{args.skill_id}`.")
            diff_txt = "\n".join(fd["diff"] or f"[{fd['status']}] {fd['file']}" for fd in diff_b["files"])
            return (res, f"Preview pull-back `{args.skill_id}` from `{args.target_alias}` ({res['target_path']}) (pass --apply to commit into custom/):\n{diff_txt}")
        sib_note = f" | synced {len(res.get('synced_siblings') or [])} sibling path(s)" if res.get("synced_siblings") else ""
        return (res, f"Backported edits for `{res['skill_id']}` from `{args.target_alias}` ({res['target_path']}) into custom/ (risk={res['risk_level']}){sib_note}.")

    if cmd == "llm":
        if args.llm_cmd == "show":
            res = llm_show_config(ws)
            text = (
                f"Configured : {res['configured']}\n"
                f"Base URL   : {res['base_url'] or '(not set)'}\n"
                f"Model      : {res['model'] or '(not set)'}\n"
                f"API Key    : {res['api_key_masked'] or '(not set)'}\n"
                f"Config file: {res['config_path']}\n"
                f"Presets    : {', '.join(sorted(res['available_presets'].keys()))}"
            )
            return (res, text)
        if args.llm_cmd == "config":
            res = llm_configure(
                ws,
                preset=args.preset,
                base_url=args.base_url,
                api_key=args.api_key,
                model=args.model,
                timeout=args.timeout,
                temperature=args.temperature,
            )
            return (res, f"Saved LLM config ({res['model']} @ {res['base_url']}, key={res['api_key_masked']}) -> {res['config_path']}")
        res = llm_test_connection(ws)
        return (res, f"LLM connection OK! Model={res['model']} | Reply={res['reply']}")

    if cmd == "ai":
        if args.ai_cmd == "analyze":
            res = ai_analyze_skill(ws, args.skill_id, variant=args.variant, apply=not args.no_apply)
            return (res, f"AI analyzed `{res['id']}` via `{res['model']}` -> category={res['category']} | summary={res['summary']}")
        if args.ai_cmd == "triage":
            res = ai_triage_inbox(ws, limit=args.limit, apply=not args.no_apply, auto_reject=args.auto_reject)
            lines = [f"AI triaged {res['processed_count']} inbox skill(s):"]
            for it in res["results"]:
                lines.append(f"  - [{it.get('verdict')}] {it.get('id')} ({it.get('category')}): {it.get('summary')} — {it.get('reason')}")
            return (res, "\n".join(lines))
        if args.ai_cmd == "compare":
            res = ai_compare_skills(ws, args.skill_ids, save_slug=args.save_slug, title=args.title)
            text = res["ai_report_markdown"]
            if res.get("saved_file"):
                text += f"\n\nSaved to: {res['saved_file']}"
            return (res, text)
        res = ai_recommend(ws, args.query, top_n=args.top)
        return (res, res["recommendation_markdown"])

    if cmd == "profile" and args.prof_cmd == "init-enterprise":
        res = init_enterprise_profiles(ws, overwrite=args.overwrite)
        return (res, f"Enterprise role profiles: added {', '.join(res['added']) or 'none'} (total {res['total_profiles']}).")

    if cmd == "policy":
        if args.pol_cmd == "show":
            res = get_policy(ws)
            return (res, json.dumps(res, indent=2, ensure_ascii=False))
        patch: dict[str, Any] = {}
        if args.mode is not None:
            patch["mode"] = args.mode
        if args.org_name is not None:
            patch["org_name"] = args.org_name
        if args.allowed_domains is not None:
            patch["allowed_source_domains"] = _split_csv(args.allowed_domains) or []
        if args.blocked_domains is not None:
            patch["blocked_source_domains"] = _split_csv(args.blocked_domains) or []
        if args.blocked_licenses is not None:
            patch["blocked_licenses"] = _split_csv(args.blocked_licenses) or []
        if args.require_approved_for_deploy is not None:
            patch["require_approved_for_deploy"] = args.require_approved_for_deploy == "true"
        if args.require_review_for_medium is not None:
            patch["require_review_for_medium"] = args.require_review_for_medium == "true"
        if args.max_metadata_tokens is not None:
            patch["max_profile_metadata_tokens"] = args.max_metadata_tokens
        if args.max_collision_jaccard is not None:
            patch["max_collision_jaccard"] = args.max_collision_jaccard
        res = update_policy(ws, patch)
        return (res, f"Updated policy.json (mode={res['mode']}, org={res['org_name'] or '-'}).")

    if cmd == "approve":
        res = update_governance(
            ws,
            args.skill_id,
            owner=args.owner,
            department=args.department,
            roles=_split_csv(args.roles) if args.roles is not None else None,
            visibility=args.visibility,
            approval_status=args.status,
            reviewer=args.reviewer,
            review_note=args.note,
            actor=args.reviewer,
        )
        return (res, f"Governance updated for `{res['id']}`: status={res['governance']['approval_status']} | roles={res['governance']['roles']}")

    if cmd == "audit-log":
        res = list_audit_events(ws, limit=args.limit, action=args.action, actor=args.actor, target=args.target)
        lines = [f"Audit log ({res['count']} event(s)):"]
        for ev in res["events"]:
            lines.append(f"  - [{ev.get('timestamp')}] {ev.get('actor')} | {ev.get('action')} -> {ev.get('target')}")
        return (res, "\n".join(lines))

    if cmd == "eval-triggers":
        res = eval_skill_triggers(ws, skill_id=args.skill_id)
        pct = f"{res['overall_pass_rate'] * 100:.1f}%" if res["overall_pass_rate"] is not None else "N/A"
        lines = [
            f"Offline Trigger Eval: overall={pct} (pos {res['positive_hits']}/{res['positive_total']}, neg {res['negative_passes']}/{res['negative_total']})"
        ]
        for r in res["results"]:
            if not r["has_cases"]:
                lines.append(f"  - {r['skill_id']}: no eval_cases.json")
            else:
                rp = f"{r['pass_rate'] * 100:.0f}%" if r["pass_rate"] is not None else "N/A"
                lines.append(f"  - {r['skill_id']}: {rp} (pos {r['positive_hits']}/{r['positive_total']}, neg {r['negative_passes']}/{r['negative_total']})")
        return (res, "\n".join(lines))

    if cmd == "ci-check":
        res = run_ci_check(ws, profile=args.profile, strict=args.strict)
        if not res["passed"]:
            raise SkillBunkerError(
                f"CI check failed: {res['failure_count']} failure(s), {res['warning_count']} warning(s).",
                details=res,
                exit_code=2,
            )
        return (res, f"CI check PASSED ({res['checked_skills']} skills checked, {res['warning_count']} warning(s)).")

    if cmd == "insights":
        res = get_enterprise_insights(ws)
        text = (
            f"Skills: {res['total_skills']} | Policy: {res['policy_mode']} | Compliance: {res['compliance_rate'] * 100:.1f}%\n"
            f"Approval funnel: {res['approval_funnel']}\n"
            f"Role coverage: {res['role_coverage']}"
        )
        return (res, text)

    if cmd == "registry":
        if args.reg_cmd == "list":
            res = registry_list(ws)
            lines = [f"Registries ({res['count']}):"]
            for r in res["registries"]:
                lines.append(f"  - {r['name']} [{r['kind']}] {r['source']} (last={r.get('last_result') or 'never'})")
            return (res, "\n".join(lines))
        if args.reg_cmd == "add":
            res = registry_add(ws, args.name, args.source, kind=args.kind, ref=args.ref, description=args.description)
            return (res, f"Added registry `{res['name']}` ({res['kind']}) -> {res['source']}")
        if args.reg_cmd == "remove":
            res = registry_remove(ws, args.name)
            return (res, f"Removed registry `{res['removed']}`.")
        res = registry_sync(ws, name=args.name, auto_adopt=args.auto_adopt)
        return (res, f"Synced {res['synced_count']} registry(s): {res['results']}")

    if cmd == "lock":
        if args.lk_cmd == "generate":
            res = generate_lockfile(ws, profile_name=args.profile, output_path=args.output)
            return (res, f"Generated lockfile ({res['skill_count']} skills): {res['lockfile_path']}")
        res = verify_lockfile(ws, lock_path=args.lock_file)
        if not res["ok"]:
            raise SkillBunkerError(
                f"Lockfile verification FAILED: {len(res['mismatched'])} mismatched, {len(res['missing'])} missing.",
                details=res,
                exit_code=2,
            )
        return (res, f"Lockfile OK: {len(res['matched'])} matched, {len(res['extra'])} extra.")

    if cmd == "bundle":
        if args.bd_cmd == "export":
            res = export_enterprise_bundle(
                ws,
                profile_name=args.profile,
                output_path=args.output,
                include_policy=not args.no_policy,
                include_reports=not args.no_reports,
            )
            return (res, f"Exported offline bundle ({res['skill_count']} skills, {res['size_bytes']} bytes): {res['bundle_path']}")
        res = import_enterprise_bundle(
            ws,
            args.bundle_file,
            overwrite_profiles=args.overwrite_profiles,
            apply_policy=args.apply_policy,
        )
        return (res, f"Imported offline bundle: +{res['imported_count']} skills, {len(res['skipped'])} skipped, +{res['merged_profiles']} profiles.")

    if cmd in ("web", "serve"):
        from .web.server import run_web_server

        run_web_server(
            workspace_path=ws.root,
            host=args.host,
            port=args.port,
            mode=args.mode,
            admin_token=args.admin_token,
            open_browser=not args.no_open,
        )
        return ({"stopped": True}, "Web workbench stopped.")

    raise SkillBunkerError(f"Unhandled command: {cmd}")


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        payload, text = _dispatch(args)
        _emit(payload, as_json=bool(args.as_json), text=text)
        return EXIT_OK
    except SkillBunkerError as exc:
        err_payload = {"error": exc.message, "exit_code": exc.exit_code, "details": exc.details}
        if args.as_json:
            print(json.dumps(err_payload, indent=2, ensure_ascii=False), file=sys.stderr)
        else:
            print(f"Error: {exc.message}", file=sys.stderr)
            if exc.details.get("findings"):
                for f in exc.details["findings"]:
                    print(
                        f"  [{f['severity'].upper()}] {f['rule_id']} ({f['file']}:{f['line']}): {f['plain_explanation']}",
                        file=sys.stderr,
                    )
        return exc.exit_code
    except Exception as exc:
        if args.as_json:
            print(json.dumps({"error": str(exc), "exit_code": EXIT_ERROR}, ensure_ascii=False), file=sys.stderr)
        else:
            print(f"Unexpected error: {exc}", file=sys.stderr)
        return EXIT_ERROR
