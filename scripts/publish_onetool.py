#!/usr/bin/env python3
"""Publish RelayStack skills to the OneTool platform through the skkill CLI.

The publish list lives in `.onetool/manifest.json`: authored, committed metadata
only. Each entry is resolved into one non-interactive `skkill publish` call. The
skill is staged into the skkill install root, published, and every
platform-assigned id (skill id, list id, workspace id) is stored in the ignored
`.onetool/state.json` so later runs update instead of creating duplicates and no
internal id is committed.

After publishing, the same skill ids are pushed into the platform 清单 named by
`manifest.list`, so the platform list mirrors the repository list.

Dry run by default. Pass --yes to publish for real.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / ".onetool" / "manifest.json"
STATE_PATH = ROOT / ".onetool" / "state.json"
STATE_KEYS = ("skillId", "url", "publishedAt")
DEFAULT_INSTALL_ROOT = Path.home() / ".skkill" / "skills"
ONESKILL_FALLBACK = Path.home() / ".oneskill-cli" / "bin" / "oneskill"
BRIEF_DESC_LIMIT = 100
VALID_SCOPES = ("workspace", "hub")
VALID_LIST_SCOPES = ("PUBLIC", "EMAIL_GROUP", "NULL")
STAGE_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", ".git")
INSTALL_HINT = "curl -fsSL https://bj.bcebos.com/onetool/oneskill-cli/install.sh | bash"
LOGIN_HINT = "oneskill login --token <ugate-token>  # token 从内网 OneTool 平台获取"
HUB_NOTICE = (
    "广场 (hub) 发布会触发平台安全扫描，结果在 OneTool 平台查看；"
    "扫描不通过会通过如流 OneTool 机器人通知。"
)
TRANSIENT_MARKERS = (
    "E_BACKEND_UNAVAILABLE",
    "connection reset by peer",
    "connection refused",
    "i/o timeout",
    "context deadline exceeded",
    "Client.Timeout",
    "code: 500",
    "code: 502",
    "code: 503",
    "code: 504",
    "Skill未发布",
)


@dataclass(frozen=True)
class PublishPlan:
    """Resolved publish parameters for one manifest entry."""

    name: str
    display_name: str
    brief_desc: str
    detail_doc: str
    tag_ids: tuple[int, ...]
    scope: str
    workspace_id: int | None
    skill_id: int | None

    @property
    def is_update(self) -> bool:
        return self.skill_id is not None


def parse_frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path}: missing YAML frontmatter")
    end = text.find("\n---", 4)
    if end == -1:
        raise ValueError(f"{path}: unterminated YAML frontmatter")

    fields: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip().strip('"')
    return fields


def discover_skills(root: Path = ROOT) -> list[str]:
    skills_root = root / "skills"
    names = [
        path.name
        for path in sorted(skills_root.iterdir())
        if path.is_dir() and (path / "SKILL.md").is_file()
    ]
    if not names:
        raise SystemExit(f"No skills found under {skills_root}")
    return names


def load_manifest(path: Path = MANIFEST_PATH) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Missing publish manifest: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid publish manifest {path}: {exc}") from exc


def save_manifest(manifest: dict, path: Path = MANIFEST_PATH) -> None:
    payload = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    path.write_text(payload, encoding="utf-8")


def load_state(path: Path = STATE_PATH) -> dict:
    """Read local publish state; platform ids never live in the committed manifest."""
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"stateVersion": 1, "skills": {}}
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid publish state {path}: {exc}") from exc
    if not isinstance(state, dict):
        raise SystemExit(f"Invalid publish state {path}: expected a JSON object")
    state.setdefault("stateVersion", 1)
    if not isinstance(state.setdefault("skills", {}), dict):
        raise SystemExit(f"Invalid publish state {path}: skills must be an object")
    return state


def save_state(state: dict, path: Path = STATE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state, indent=2, ensure_ascii=False) + "\n"
    path.write_text(payload, encoding="utf-8")


def skill_state(state: dict, name: str, create: bool = False) -> dict:
    skills = state.setdefault("skills", {})
    if create:
        return skills.setdefault(name, {})
    record = skills.get(name)
    return record if isinstance(record, dict) else {}


def published_ids(manifest: dict, state: dict) -> list[int]:
    """Skill ids known for manifest entries, in manifest order."""
    ids: list[int] = []
    for entry in manifest.get("skills", []):
        skill_id = skill_state(state, entry.get("name", "")).get("skillId")
        if isinstance(skill_id, int) and skill_id not in ids:
            ids.append(skill_id)
    return ids


def resolve_install_root() -> Path:
    """Mirror skkill's install root resolution: env > config.yaml > default."""
    env_value = os.environ.get("SKKILL_INSTALL_ROOT")
    if env_value:
        return Path(env_value).expanduser()

    config = Path.home() / ".skkill" / "config.yaml"
    if config.is_file():
        for line in config.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("#") or not stripped.startswith("installRoot:"):
                continue
            value = stripped.split(":", 1)[1].strip().strip('"').strip("'")
            if value:
                return Path(value).expanduser()
    return DEFAULT_INSTALL_ROOT


def validate_manifest(manifest: dict, skills: list[str]) -> list[str]:
    """Check the publish list against skills/ and the platform field limits."""
    errors: list[str] = []
    entries = manifest.get("skills")
    if not isinstance(entries, list) or not entries:
        return ["manifest has no skills list"]

    listed = [entry.get("name", "") for entry in entries]
    for name in sorted(set(skills) - set(listed)):
        errors.append(f"{name}: present in skills/ but missing from the manifest")
    for name in sorted(set(listed) - set(skills)):
        errors.append(f"{name}: listed in the manifest but missing from skills/")
    for name in sorted({n for n in listed if listed.count(n) > 1}):
        errors.append(f"{name}: duplicate manifest entry")

    for entry in entries:
        name = entry.get("name", "<unnamed>")
        brief = (entry.get("briefDesc") or "").strip()
        if not brief:
            errors.append(f"{name}: briefDesc is required")
        elif len(brief) > BRIEF_DESC_LIMIT:
            errors.append(
                f"{name}: briefDesc has {len(brief)} chars, limit is {BRIEF_DESC_LIMIT}"
            )
        if not (entry.get("displayName") or "").strip():
            errors.append(f"{name}: displayName is required")
        scope = entry.get("publishScope")
        if scope is not None and scope not in VALID_SCOPES:
            errors.append(f"{name}: publishScope must be one of {VALID_SCOPES}")
        tag_ids = entry.get("tagIds") or []
        if not all(isinstance(tag, int) and tag > 0 for tag in tag_ids):
            errors.append(f"{name}: tagIds must be positive integers")
        legacy = [key for key in STATE_KEYS if key in entry]
        if legacy:
            errors.append(
                f"{name}: platform state {', '.join(legacy)} belongs in "
                f".onetool/state.json; run --refresh to move it"
            )

    list_config = manifest.get("list")
    if list_config is not None:
        if not isinstance(list_config, dict) or not (list_config.get("name") or "").strip():
            errors.append("list.name is required when the manifest declares a list")
        elif list_config.get("scopeType") not in VALID_LIST_SCOPES:
            errors.append(f"list.scopeType must be one of {VALID_LIST_SCOPES}")
    return errors


def refresh_manifest(manifest: dict, skills: list[str], state: dict | None = None) -> list[str]:
    """Add missing entries, drop removed ones, move platform state out of the list."""
    entries = manifest.setdefault("skills", [])
    known = {entry.get("name") for entry in entries}
    changes: list[str] = []

    for name in skills:
        if name in known:
            continue
        metadata = parse_frontmatter(ROOT / "skills" / name / "SKILL.md")
        entries.append(
            {
                "name": name,
                "displayName": name,
                "group": "Unsorted",
                "briefDesc": truncate_brief(metadata.get("description", name)),
                "whenToUse": [],
                "tagIds": [],
                "publishScope": None,
            }
        )
        changes.append(f"added {name} (review displayName / briefDesc / whenToUse)")

    stale = [entry for entry in entries if entry.get("name") not in skills]
    for entry in stale:
        entries.remove(entry)
        changes.append(f"removed {entry.get('name')} (no longer in skills/)")

    for entry in entries:
        name = entry.get("name", "")
        for key in STATE_KEYS:
            if key not in entry:
                continue
            value = entry.pop(key)
            if state is not None and value not in (None, ""):
                skill_state(state, name, create=True).setdefault(key, value)
            changes.append(f"{name}: moved {key} out of the manifest into .onetool/state.json")

    defaults = manifest.get("defaults") or {}
    if defaults.get("workspaceId") is not None:
        if state is not None:
            state.setdefault("workspaceId", defaults["workspaceId"])
        defaults["workspaceId"] = None
        changes.append("defaults.workspaceId: moved into .onetool/state.json")

    return changes


def truncate_brief(description: str) -> str:
    text = description.strip()
    if len(text) <= BRIEF_DESC_LIMIT:
        return text
    return text[: BRIEF_DESC_LIMIT - 1].rstrip() + "…"


def compose_detail_doc(entry: dict, metadata: dict[str, str], bundle: dict) -> str:
    """Build the platform detail page from manifest metadata plus SKILL.md facts."""
    name = entry["name"]
    repository = (bundle.get("repository") or "").rstrip("/")
    source_url = f"{repository}/tree/main/skills/{name}" if repository else ""
    scenarios = [item for item in (entry.get("whenToUse") or []) if item.strip()]

    lines = ["## 功能简介", "", entry["briefDesc"], "", "## 适用场景", ""]
    lines += [f"- {item}" for item in scenarios] if scenarios else ["- 见 SKILL.md 正文。"]
    lines += [
        "",
        "## 使用方式",
        "",
        f"1. 在支持 SKILL.md 的 Agent（Claude Code / Codex / Comate 等）中说 `{name}`，"
        "或让 Agent 按描述自动触发。",
        f"2. 从仓库安装单个技能：`python3 scripts/install_skills.py --select {name}`。",
        "",
        "## 依赖要求",
        "",
        "| 项目 | 说明 |",
        "| --- | --- |",
        "| Agent | 需支持 SKILL.md 技能格式 |",
        "| Python | 3.10+（仅 rs-handoff 附带脚本需要） |",
        "",
        "## 来源",
        "",
        f"- 技能包：{bundle.get('displayName', bundle.get('name', 'RelayStack'))}"
        f" · {name} v{metadata.get('version', 'unknown')}",
    ]
    if source_url:
        lines.append(f"- 源码：{source_url}")
    description = metadata.get("description", "").strip()
    if description:
        lines.append(f"- SKILL.md description：{description}")
    return "\n".join(lines) + "\n"


def resolve_plan(
    entry: dict,
    manifest: dict,
    overrides: argparse.Namespace,
    state: dict,
) -> PublishPlan:
    defaults = manifest.get("defaults", {})
    bundle = manifest.get("bundle", {})
    name = entry["name"]
    metadata = parse_frontmatter(ROOT / "skills" / name / "SKILL.md")

    scope = overrides.scope or entry.get("publishScope") or defaults.get("publishScope") or "workspace"
    if scope not in VALID_SCOPES:
        raise SystemExit(f"{name}: invalid scope {scope!r}, expected one of {VALID_SCOPES}")

    tag_ids = tuple(overrides.tag_ids or entry.get("tagIds") or defaults.get("tagIds") or ())
    workspace_id = resolve_workspace_id(manifest, state, overrides)

    return PublishPlan(
        name=name,
        display_name=(entry.get("displayName") or name).strip(),
        brief_desc=entry["briefDesc"].strip(),
        detail_doc=compose_detail_doc(entry, metadata, bundle),
        tag_ids=tag_ids,
        scope=scope,
        workspace_id=workspace_id,
        skill_id=skill_state(state, name).get("skillId"),
    )


def resolve_workspace_id(manifest: dict, state: dict, overrides: argparse.Namespace) -> int | None:
    """CLI wins, then local state, then the manifest default."""
    if overrides.workspace_id is not None:
        return overrides.workspace_id
    from_state = state.get("workspaceId")
    if isinstance(from_state, int):
        return from_state
    return (manifest.get("defaults") or {}).get("workspaceId")


def build_command(plan: PublishPlan) -> list[str]:
    """Build the non-interactive skkill publish command for one skill."""
    command = ["skkill", "publish", plan.name]
    if plan.is_update:
        command += ["--update"]
    else:
        command += ["--display-name", plan.display_name]
        command += ["--tags", ",".join(str(tag) for tag in plan.tag_ids)]
        if plan.workspace_id is not None:
            command += ["--workspace-id", str(plan.workspace_id)]
    command += [
        "--brief-desc",
        plan.brief_desc,
        "--detail-doc",
        plan.detail_doc,
        "--scope",
        plan.scope,
        "--yes",
    ]
    return command


def stage_skill(name: str, install_root: Path, skill_id: int | None, source_root: Path = ROOT) -> Path:
    """Copy the repository skill into the skkill install root without moving it."""
    source = source_root / "skills" / name
    if not (source / "SKILL.md").is_file():
        raise SystemExit(f"{name}: missing {source / 'SKILL.md'}")

    install_root.mkdir(parents=True, exist_ok=True)
    target = install_root / name
    if target.is_symlink() or target.is_file():
        target.unlink()
    elif target.is_dir():
        shutil.rmtree(target)
    shutil.copytree(source, target, ignore=STAGE_IGNORE)

    if skill_id is not None:
        meta = target / ".skill-meta.json"
        payload = {"skill_id": skill_id, "skill_name": name}
        meta.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target


def read_stage_meta(staged: Path) -> dict:
    meta = staged / ".skill-meta.json"
    if not meta.is_file():
        return {}
    try:
        return json.loads(meta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def record_result(state: dict, name: str, meta: dict) -> None:
    record = skill_state(state, name, create=True)
    skill_id = meta.get("skill_id")
    if isinstance(skill_id, int):
        record["skillId"] = skill_id
    if meta.get("url"):
        record["url"] = meta["url"]
    record["publishedAt"] = meta.get("published_at") or datetime.now(timezone.utc).isoformat()


def find_tool(name: str, extra: Path | None = None) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    if extra is not None and extra.is_file() and os.access(extra, os.X_OK):
        return str(extra)
    return None


def oneskill_binary() -> str:
    found = find_tool("oneskill", ONESKILL_FALLBACK)
    if found is None:
        raise SystemExit(f"oneskill 未安装（ID 与清单同步需要它）：{INSTALL_HINT}")
    return found


def is_transient(text: str) -> bool:
    """Tell a flaky intranet API failure apart from a real rejection."""
    return any(marker in text for marker in TRANSIENT_MARKERS)


def run_oneskill(arguments: list[str], attempts: int = 3) -> str:
    """Run one oneskill command and return its stdout, retrying transient failures."""
    label = shlex.join(["oneskill", *arguments])
    command = [oneskill_binary(), *arguments]
    last_error = ""
    for attempt in range(1, attempts + 1):
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode == 0:
            return (result.stdout or "").strip()
        last_error = (result.stderr or result.stdout or "").strip() or f"退出码 {result.returncode}"
        if not is_transient(last_error):
            break
        if attempt < attempts:
            time.sleep(attempt)
    raise SystemExit(f"{label} 失败: {last_error}")


def run_oneskill_json(arguments: list[str], attempts: int = 3) -> object:
    """Run one oneskill query and parse its JSON payload."""
    label = shlex.join(["oneskill", *arguments])
    output = run_oneskill(arguments, attempts=attempts)
    starts = [index for index in (output.find("{"), output.find("[")) if index != -1]
    if not starts:
        raise SystemExit(f"{label} 未返回 JSON: {output[:200] or '(空输出)'}")
    try:
        return json.loads(output[min(starts):])
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{label} 返回的 JSON 无法解析: {exc}") from exc


def match_skill_id(payload: object, name: str) -> int | None:
    """Pick the exact match out of an `oneskill info` search result."""
    if not isinstance(payload, list):
        return None
    identity_keys = ("newSkillIdentifier", "skillIdentifier", "skillName")
    for item in payload:
        if not isinstance(item, dict):
            continue
        if not any(item.get(key) == name for key in identity_keys):
            continue
        skill_id = item.get("skillId")
        if isinstance(skill_id, int):
            return skill_id
    return None


def collect_skill_ids(payload: object) -> list[int]:
    """Pull every skillId out of a nested oneskill payload."""
    found: set[int] = set()
    stack = [payload]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            value = node.get("skillId")
            if isinstance(value, int):
                found.add(value)
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return sorted(found)


def detect_skill_ids(names: list[str], state: dict) -> list[str]:
    """Learn ids of already published skills so a re-run updates instead of duplicating."""
    changes: list[str] = []
    for name in names:
        payload = run_oneskill_json(["info", "--skill-path", str(ROOT / "skills" / name)])
        skill_id = match_skill_id(payload, name)
        if skill_id is None:
            continue
        record = skill_state(state, name, create=True)
        if record.get("skillId") == skill_id:
            continue
        record["skillId"] = skill_id
        changes.append(f"{name}: 平台已存在 skillId={skill_id}，本轮走更新")
    return changes


def probe_skill_id(name: str) -> int | None:
    """Ask the platform for one skill id, tolerating a failed query."""
    try:
        payload = run_oneskill_json(["info", "--skill-path", str(ROOT / "skills" / name)], attempts=2)
    except SystemExit:
        return None
    return match_skill_id(payload, name)


def add_skills_to_list(list_id: int, skill_ids: list[int]) -> list[int]:
    """Add ids to one 清单, falling back to single adds so one bad id cannot block the rest."""
    joined = ",".join(str(skill_id) for skill_id in skill_ids)
    try:
        run_oneskill(["list-add-skills", "--list-ids", str(list_id), "--skill-ids", joined])
        return []
    except SystemExit as exc:
        if len(skill_ids) == 1:
            print(f"  ✖ skillId={skill_ids[0]} 未能加入: {exc}")
            return list(skill_ids)
        print(f"! 批量加入失败，改为逐个加入: {exc}")
    failed: list[int] = []
    for skill_id in skill_ids:
        failed += add_skills_to_list(list_id, [skill_id])
    return failed


def build_create_list_command(manifest: dict, skill_ids: list[int], workspace_id: int | None) -> list[str]:
    config = manifest.get("list") or {}
    command = [
        "create-list",
        "--name",
        (config.get("name") or "").strip(),
        "--scope-type",
        config.get("scopeType") or "NULL",
    ]
    description = (config.get("description") or "").strip()
    if description:
        command += ["--description", description]
    if skill_ids:
        command += ["--skill-ids", ",".join(str(skill_id) for skill_id in skill_ids)]
    if workspace_id is not None:
        command += ["--workspace-ids", str(workspace_id)]
    return command


def resolve_list_id(manifest: dict, state: dict) -> int | None:
    """Find the platform 清单 whose name matches the manifest list name."""
    wanted = ((manifest.get("list") or {}).get("name") or "").strip()
    if not wanted:
        return None
    payload = run_oneskill_json(["skill-lists", "--editable", "--all"])
    items = payload.get("list") if isinstance(payload, dict) else None
    for item in items or []:
        if not isinstance(item, dict) or item.get("listName") != wanted:
            continue
        list_id = item.get("id")
        if isinstance(list_id, int):
            state["listId"] = list_id
            state["listName"] = wanted
            return list_id
    return None


def sync_list(
    manifest: dict,
    state: dict,
    skill_ids: list[int],
    workspace_id: int | None,
    apply_changes: bool,
) -> int:
    """Make the platform 清单 hold every skill id this repository has published."""
    name = ((manifest.get("list") or {}).get("name") or "").strip()
    if not name:
        print("· 清单未在 manifest.list 中声明，跳过清单同步。")
        return 0
    if not skill_ids:
        print("! 还没有任何已发布的 skillId，跳过清单同步。")
        return 0

    joined = ",".join(str(skill_id) for skill_id in skill_ids)
    if not apply_changes:
        cached = state.get("listId")
        target = f"清单 #{cached}" if isinstance(cached, int) else f"按名称解析清单 '{name}'"
        print(f"dry-run: {target}，待加入 {len(skill_ids)} 个 skillId: {joined}")
        print("未修改任何清单。确认无误后加 --yes 真正同步。")
        return 0

    list_id = resolve_list_id(manifest, state)
    if list_id is None:
        run_oneskill(build_create_list_command(manifest, skill_ids, workspace_id))
        list_id = resolve_list_id(manifest, state)
        if list_id is None:
            print(f"✖ 清单 '{name}' 创建后仍无法解析 ID。")
            return 1
        print(f"✔ 已创建清单 #{list_id} '{name}'")
    state["listId"] = list_id
    state["listName"] = name
    save_state(state)

    rejected = add_skills_to_list(list_id, skill_ids)
    added = len(skill_ids) - len(rejected)
    print(f"✔ 清单 #{list_id} '{name}': {added}/{len(skill_ids)} 个技能已加入")

    present = collect_skill_ids(run_oneskill_json(["list-detail", "--list-id", str(list_id), "--mode", "edit"]))
    missing = [skill_id for skill_id in skill_ids if skill_id not in present]
    if missing:
        print(
            f"✖ 清单 #{list_id} 仍缺少 skillId: {', '.join(str(item) for item in missing)}"
            "（广场发布的技能需通过安全扫描后才能入清单，可稍后重跑 --sync-list --yes）"
        )
        return 1
    print(f"· 清单 #{list_id} 已包含 {len(present)} 个技能")
    return 0


def preflight() -> list[str]:
    """Report missing publish prerequisites without touching the network."""
    problems: list[str] = []
    if find_tool("skkill") is None:
        problems.append("skkill 未安装：npm i -g @steven-y/skkill")
    oneskill = find_tool("oneskill", Path.home() / ".oneskill-cli" / "bin" / "oneskill")
    if oneskill is None:
        problems.append(f"oneskill 未安装（skkill publish 依赖它）：{INSTALL_HINT}")
    else:
        problems.append(f"oneskill 已就绪：{oneskill}，若未登录先执行 {LOGIN_HINT}")
    return problems


def select_entries(manifest: dict, select_all: bool, raw_selection: str | None) -> list[dict]:
    entries = manifest.get("skills", [])
    if select_all or raw_selection in {None, "all", "*"}:
        return list(entries)

    wanted = [part.strip() for part in raw_selection.split(",") if part.strip()]
    by_name = {entry["name"]: entry for entry in entries}
    unknown = [name for name in wanted if name not in by_name]
    if unknown:
        raise SystemExit(f"Unknown skill(s) in --select: {', '.join(unknown)}")
    return [by_name[name] for name in wanted]


def print_checklist(manifest: dict, state: dict) -> None:
    entries = manifest.get("skills", [])
    bundle = manifest.get("bundle", {})
    defaults = manifest.get("defaults", {})
    list_config = manifest.get("list") or {}
    workspace_id = state.get("workspaceId") if state.get("workspaceId") is not None else defaults.get("workspaceId")
    print(f"# {bundle.get('displayName', 'RelayStack')} OneTool 发布清单 ({len(entries)} 个技能)")
    print(f"默认发布范围: {defaults.get('publishScope', 'workspace')} | "
          f"默认标签: {defaults.get('tagIds') or '(未设置)'} | "
          f"工作空间: {workspace_id if workspace_id is not None else '(隐藏空间)'}")
    if list_config:
        list_id = state.get("listId")
        print(f"平台清单: {list_config.get('name')} "
              f"({f'#{list_id}' if isinstance(list_id, int) else '未解析'}) | "
              f"广场范围: {list_config.get('scopeType')}")
    print()
    print("| 分组 | 技能 | 展示名称 | 简要描述 | 平台状态 |")
    print("| --- | --- | --- | --- | --- |")
    for entry in entries:
        skill_id = skill_state(state, entry.get("name", "")).get("skillId")
        state_label = f"#{skill_id}" if isinstance(skill_id, int) else "未发布"
        print(
            f"| {entry.get('group', '')} | `{entry['name']}` | {entry.get('displayName', '')} "
            f"| {entry.get('briefDesc', '')} | {state_label} |"
        )


def run_skkill_validate(names: list[str], strict: bool) -> int:
    """Run `skkill validate` per skill and report findings; returns failure count."""
    if find_tool("skkill") is None:
        raise SystemExit("skkill 未安装：npm i -g @steven-y/skkill")

    failures = 0
    for name in names:
        command = ["skkill", "validate", str(ROOT / "skills" / name)]
        if strict:
            command.append("--strict")
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        findings = [
            line.strip()
            for line in result.stdout.splitlines()
            if line.strip().startswith(("⚠", "✖"))
        ]
        status = "ok" if result.returncode == 0 else "failed"
        print(f"{name}: {status}")
        for finding in findings:
            print(f"  {finding}")
        if result.returncode != 0:
            failures += 1
    return failures


def publish_one(plan: PublishPlan, install_root: Path, attempts: int = 3) -> tuple[bool, Path]:
    """Publish one skill, retrying when the intranet API fails in a transient way."""
    staged = install_root / plan.name
    for attempt in range(1, attempts + 1):
        staged = stage_skill(plan.name, install_root, plan.skill_id)
        mode = f"update #{plan.skill_id}" if plan.is_update else "create"
        retry = f" [重试 {attempt}/{attempts}]" if attempt > 1 else ""
        print(f"→ {plan.name}: {mode} (scope={plan.scope}){retry}")
        result = subprocess.run(build_command(plan), capture_output=True, text=True, check=False)
        output = (result.stdout or "") + (result.stderr or "")
        if output:
            print(output if output.endswith("\n") else output + "\n", end="")
        if result.returncode == 0:
            return True, staged
        print(f"✖ {plan.name}: skkill publish 退出码 {result.returncode}")
        if attempt == attempts or not is_transient(output):
            return False, staged
        recovered = probe_skill_id(plan.name)
        if recovered is not None and plan.skill_id != recovered:
            print(f"· {plan.name}: 平台已存在 skillId={recovered}，重试改走更新")
            plan = replace(plan, skill_id=recovered)
        time.sleep(attempt * 2)
    return False, staged


def publish_entries(
    manifest: dict,
    state: dict,
    entries: list[dict],
    args: argparse.Namespace,
    install_root: Path,
) -> int:
    if not args.no_sync_ids:
        try:
            changes = detect_skill_ids([entry["name"] for entry in entries], state)
        except SystemExit as exc:
            if args.yes:
                raise
            print(f"! 跳过 skillId 自动探测: {exc}\n")
        else:
            for change in changes:
                print(f"· {change}")
            if changes:
                save_state(state)
                print()

    plans = [resolve_plan(entry, manifest, args, state) for entry in entries]
    workspace_id = resolve_workspace_id(manifest, state, args)

    missing_tags = [plan.name for plan in plans if not plan.is_update and not plan.tag_ids]
    if missing_tags:
        message = (
            "以下技能是首次发布但没有场景标签: "
            + ", ".join(missing_tags)
            + "\n用 `oneskill tags` 查看可用标签，再通过 --tags 1,2 或清单里的 defaults.tagIds / tagIds 指定。"
        )
        if args.yes:
            raise SystemExit(message)
        print(f"! {message}\n")

    if not args.yes:
        print(f"dry-run: {len(plans)} 个技能，暂存目录 {install_root}")
        for plan in plans:
            mode = f"update #{plan.skill_id}" if plan.is_update else "create"
            tags = ",".join(str(tag) for tag in plan.tag_ids) or "-"
            print(
                f"  {plan.name}: {mode} | scope={plan.scope} | tags={tags} "
                f"| workspace={plan.workspace_id if plan.workspace_id is not None else '-'} "
                f"| display={plan.display_name} | detail={len(plan.detail_doc)} chars"
            )
            if args.print_commands:
                print(f"    $ {shlex.join(build_command(plan))}")
        print("\n未发布任何内容。确认无误后加 --yes 真正发布。")
        if not args.no_sync_list:
            print()
            sync_list(manifest, state, published_ids(manifest, state), workspace_id, False)
        return 0

    if any(plan.scope == "hub" for plan in plans):
        print(HUB_NOTICE + "\n")

    failures = 0
    for plan in plans:
        published, staged = publish_one(plan, install_root)
        if not published:
            failures += 1
            if not args.keep_going:
                print("已停止；用 --keep-going 可以跳过失败项继续。")
                break
            continue
        record_result(state, plan.name, read_stage_meta(staged))
        save_state(state)
        print(f"✔ {plan.name}: 已发布 (skillId={skill_state(state, plan.name).get('skillId')})")

    if not args.no_sync_list:
        print()
        failures += sync_list(manifest, state, published_ids(manifest, state), workspace_id, True)
    return failures


def parse_tag_ids(raw: str) -> tuple[int, ...]:
    tags: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if not part.isdigit() or int(part) <= 0:
            raise argparse.ArgumentTypeError(f"--tags 需要正整数列表，如 1,2,3，收到: {raw}")
        tags.append(int(part))
    if not tags:
        raise argparse.ArgumentTypeError("--tags 不能为空")
    return tuple(tags)


def self_test() -> None:
    assert truncate_brief("x" * 120).endswith("…")
    assert len(truncate_brief("x" * 120)) == BRIEF_DESC_LIMIT
    assert truncate_brief("  short  ") == "short"

    entry = {
        "name": "rs-demo",
        "displayName": "rs-demo（示例）",
        "briefDesc": "示例技能。",
        "whenToUse": ["场景一"],
    }
    bundle = {"displayName": "RelayStack", "repository": "https://example.com/repo/"}
    detail = compose_detail_doc(entry, {"version": "9.9.9", "description": "Demo."}, bundle)
    for section in ("## 功能简介", "## 适用场景", "## 使用方式", "## 依赖要求", "## 来源"):
        assert section in detail, section
    assert "场景一" in detail and "rs-demo v9.9.9" in detail
    assert "https://example.com/repo/tree/main/skills/rs-demo" in detail

    create = build_command(
        PublishPlan("rs-demo", "示例", "brief", "detail", (1, 2), "workspace", 7, None)
    )
    assert create[:3] == ["skkill", "publish", "rs-demo"]
    assert "--update" not in create
    assert create[create.index("--tags") + 1] == "1,2"
    assert create[create.index("--workspace-id") + 1] == "7"
    assert create[-1] == "--yes"
    update = build_command(
        PublishPlan("rs-demo", "示例", "brief", "detail", (), "hub", None, 42)
    )
    assert "--update" in update and "--tags" not in update
    assert update[update.index("--scope") + 1] == "hub"

    assert parse_tag_ids(" 1, 2 ") == (1, 2)
    for bad in ("0", "a", ""):
        try:
            parse_tag_ids(bad)
        except argparse.ArgumentTypeError:
            pass
        else:
            raise AssertionError(f"parse_tag_ids should reject {bad!r}")

    manifest = {
        "bundle": bundle,
        "defaults": {"publishScope": "workspace", "tagIds": [3]},
        "list": {"name": "RelayStack", "description": "d", "scopeType": "PUBLIC"},
        "skills": [
            dict(entry, briefDesc="x" * 120, skillId=11),
            {"name": "rs-gone", "briefDesc": "b"},
        ],
    }
    errors = validate_manifest(manifest, ["rs-demo", "rs-new"])
    assert any("rs-new" in err and "missing from the manifest" in err for err in errors), errors
    assert any("rs-gone" in err for err in errors), errors
    assert any("briefDesc has 120 chars" in err for err in errors), errors
    assert any("rs-gone: displayName is required" in err for err in errors), errors
    assert any("state.json" in err and "rs-demo" in err for err in errors), errors
    assert any(
        "list.scopeType" in err
        for err in validate_manifest(dict(manifest, list={"name": "x", "scopeType": "BAD"}), [])
    )

    assert [e["name"] for e in select_entries(manifest, False, "rs-gone")] == ["rs-gone"]
    assert len(select_entries(manifest, True, None)) == 2
    try:
        select_entries(manifest, False, "nope")
    except SystemExit:
        pass
    else:
        raise AssertionError("select_entries should reject unknown names")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, description in (("rs-demo", "Demo skill."), ("rs-new", "New skill.")):
            skill_dir = root / "skills" / name
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text(
                f'---\nname: {name}\ndescription: {description}\nversion: "0.1.0"\n---\n',
                encoding="utf-8",
            )
        assert discover_skills(root) == ["rs-demo", "rs-new"]

        staged_manifest = {
            "skills": [
                {"name": "rs-demo", "displayName": "d", "briefDesc": "b", "skillId": 15, "url": None},
            ],
            "defaults": {"workspaceId": 176},
        }
        staged_state = {"stateVersion": 1, "skills": {}}
        global ROOT
        original_root, ROOT = ROOT, root
        try:
            changes = refresh_manifest(staged_manifest, discover_skills(root), staged_state)
        finally:
            ROOT = original_root
        assert [e["name"] for e in staged_manifest["skills"]] == ["rs-demo", "rs-new"], changes
        assert staged_manifest["skills"][1]["briefDesc"] == "New skill."
        assert not any(key in staged_manifest["skills"][0] for key in STATE_KEYS), staged_manifest
        assert staged_state["skills"]["rs-demo"]["skillId"] == 15
        assert staged_state["workspaceId"] == 176
        assert staged_manifest["defaults"]["workspaceId"] is None
        assert not validate_manifest(staged_manifest, ["rs-demo", "rs-new"]), staged_manifest

        install_root = root / "install"
        staged = stage_skill("rs-demo", install_root, None, source_root=root)
        assert (staged / "SKILL.md").is_file()
        assert not (staged / ".skill-meta.json").exists()
        staged = stage_skill("rs-demo", install_root, 42, source_root=root)
        assert read_stage_meta(staged)["skill_id"] == 42

        live_state = {"stateVersion": 1, "skills": {}}
        record_result(live_state, "rs-demo", {"skill_id": 7, "url": "https://onetool.example/7"})
        assert skill_state(live_state, "rs-demo")["skillId"] == 7
        assert skill_state(live_state, "rs-demo")["publishedAt"]
        assert skill_state(live_state, "rs-missing") == {}
        assert "rs-missing" not in live_state["skills"]
        state_path = root / "state.json"
        save_state(live_state, state_path)
        assert load_state(state_path)["skills"]["rs-demo"]["skillId"] == 7
        assert load_state(root / "absent.json") == {"stateVersion": 1, "skills": {}}
        assert published_ids(staged_manifest, staged_state) == [15]

        os.environ["SKKILL_INSTALL_ROOT"] = str(root / "env-root")
        try:
            assert resolve_install_root() == root / "env-root"
        finally:
            del os.environ["SKKILL_INSTALL_ROOT"]

    assert match_skill_id([{"skillName": "rs", "skillId": 15314}, {"skillName": "x"}], "rs") == 15314
    assert match_skill_id([{"skillName": "rs-x", "skillId": 1}], "rs") is None
    assert match_skill_id([], "rs") is None
    assert collect_skill_ids({"list": [{"skillId": 3}, {"nested": {"skillId": 1}}]}) == [1, 3]
    assert collect_skill_ids({"skillId": "nope"}) == []

    list_manifest = {"list": {"name": "RelayStack", "description": "d", "scopeType": "PUBLIC"}}
    create_list = build_create_list_command(list_manifest, [1, 2], 176)
    assert create_list[0] == "create-list"
    assert create_list[create_list.index("--scope-type") + 1] == "PUBLIC"
    assert create_list[create_list.index("--skill-ids") + 1] == "1,2"
    assert create_list[create_list.index("--workspace-ids") + 1] == "176"
    assert "--workspace-ids" not in build_create_list_command(list_manifest, [], None)

    assert is_transient("error: 请求失败: read: connection reset by peer  [E_BACKEND_UNAVAILABLE]")
    assert is_transient("error: API 请求失败 (code: 500): Skill未发布")
    assert not is_transient("error: 校验失败: brief-desc 超长")
    assert match_skill_id([{"skillId": 7, "newSkillIdentifier": "rs-req", "skillName": "rs-req（需求文档）"}], "rs-req") == 7
    assert match_skill_id([{"skillId": 7, "skillName": "rs-req-x"}], "rs-req") is None

    class _Overrides:
        workspace_id = None

    assert resolve_workspace_id({"defaults": {"workspaceId": 5}}, {}, _Overrides()) == 5
    assert resolve_workspace_id({"defaults": {"workspaceId": 5}}, {"workspaceId": 9}, _Overrides()) == 9
    _Overrides.workspace_id = 1
    assert resolve_workspace_id({"defaults": {"workspaceId": 5}}, {"workspaceId": 9}, _Overrides()) == 1

    live_errors = validate_manifest(load_manifest(), discover_skills())
    assert not live_errors, live_errors

    print("self-test ok")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Publish the RelayStack skill list to OneTool through skkill."
    )
    parser.add_argument("--list", action="store_true", help="打印发布清单后退出")
    parser.add_argument("--refresh", action="store_true", help="用 skills/ 同步清单条目后退出")
    parser.add_argument("--check", action="store_true", help="对选中技能跑 skkill validate")
    parser.add_argument("--strict", action="store_true", help="--check 时把 warning 视为失败")
    parser.add_argument("--sync-ids", action="store_true", help="只探测平台已有 skillId 并写入本地状态")
    parser.add_argument("--sync-list", action="store_true", help="只把已发布技能同步进平台清单")
    parser.add_argument("--no-sync-ids", action="store_true", help="发布前不自动探测已有 skillId")
    parser.add_argument("--no-sync-list", action="store_true", help="发布后不同步平台清单")
    parser.add_argument("--all", action="store_true", help="选择清单中的全部技能（默认行为）")
    parser.add_argument("--select", help="按名称选择，如 rs-feat,rs-handoff，或 all")
    parser.add_argument("--tags", dest="tag_ids", type=parse_tag_ids, help="场景标签 ID，如 1,2")
    parser.add_argument("--scope", choices=VALID_SCOPES, help="发布范围，覆盖清单设置")
    parser.add_argument("--workspace-id", type=int, help="关联工作空间 ID（存入本地状态，不写清单）")
    parser.add_argument("--install-root", type=Path, help="skkill 暂存目录（默认跟随 skkill 配置）")
    parser.add_argument("--print-commands", action="store_true", help="dry-run 时打印完整命令")
    parser.add_argument("--keep-going", action="store_true", help="某个技能失败后继续下一个")
    parser.add_argument("--yes", action="store_true", help="真正发布（默认只做 dry-run）")
    parser.add_argument("--self-test", action="store_true", help="运行离线自检")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.self_test:
        self_test()
        return

    manifest = load_manifest()
    state = load_state()
    skills = discover_skills()

    if args.workspace_id is not None and state.get("workspaceId") != args.workspace_id:
        state["workspaceId"] = args.workspace_id
        save_state(state)

    if args.refresh:
        changes = refresh_manifest(manifest, skills, state)
        if changes:
            save_manifest(manifest)
            save_state(state)
            for change in changes:
                print(change)
        else:
            print("清单已与 skills/ 一致，无需改动。")
        return

    errors = validate_manifest(manifest, skills)
    if errors:
        for error in errors:
            print(f"✖ {error}", file=sys.stderr)
        raise SystemExit("清单校验失败；先修正清单或运行 --refresh。")

    if args.list:
        print_checklist(manifest, state)
        return

    entries = select_entries(manifest, args.all, args.select)
    if args.check:
        failures = run_skkill_validate([entry["name"] for entry in entries], args.strict)
        if failures:
            raise SystemExit(f"{failures} 个技能未通过 skkill validate。")
        return

    if args.sync_ids:
        try:
            changes = detect_skill_ids([entry["name"] for entry in entries], state)
        finally:
            save_state(state)
        for change in changes:
            print(f"· {change}")
        print(f"已知 skillId: {len(published_ids(manifest, state))} / {len(manifest.get('skills', []))}")
        return

    if args.sync_list:
        workspace_id = resolve_workspace_id(manifest, state, args)
        failures = sync_list(manifest, state, published_ids(manifest, state), workspace_id, args.yes)
        if failures:
            raise SystemExit("清单同步失败。")
        return

    for note in preflight():
        print(f"· {note}")
    install_root = (args.install_root or resolve_install_root()).expanduser()
    failures = publish_entries(manifest, state, entries, args, install_root)
    if failures:
        raise SystemExit(f"{failures} 个技能发布或清单同步失败。")


if __name__ == "__main__":
    main()
