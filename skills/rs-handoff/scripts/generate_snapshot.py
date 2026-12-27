#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from snapshot_protocol import VERSION, holds, legacy_digest, seal, workspace
from work_state_lib import (
    load_current_work_state,
    normalize_list,
    summarize_current_work_state,
    write_current_work_state,
)


MISSING = "未发现"
NOT_PROVIDED = "未提供"
SAFE_TIMESTAMP = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
TEAM_DOC_DIRS = (
    "docs/context",
    "docs/backlog",
    "docs/requirements",
    "docs/design",
    "docs/architecture",
)


def run(command: list[str], cwd: Path) -> str:
    result = subprocess.run(
        command,
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode != 0:
        return MISSING
    return result.stdout.strip() or MISSING


def git_root(cwd: Path) -> Path:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    if result.returncode == 0 and result.stdout.strip():
        return Path(result.stdout.strip())
    return cwd


def first_existing_branch(root: Path) -> str:
    return run(["git", "branch", "--show-current"], root)


def project_files(root: Path, names: tuple[str, ...]) -> str:
    files: set[str] = set()
    for name in names:
        path = root / name
        if path.is_file() and path.name != ".gitkeep":
            files.add(path.relative_to(root).as_posix())
            continue
        if not path.is_dir():
            continue
        for child in path.rglob("*"):
            if child.is_file() and child.name != ".gitkeep":
                files.add(child.relative_to(root).as_posix())
    return "\n".join(sorted(files)) if files else MISSING


def owner_doc_path(root: Path, value: str) -> str | None:
    candidate = Path(value)
    if candidate.is_absolute():
        return None
    resolved_root = root.resolve()
    resolved = (root / candidate).resolve()
    try:
        relative = resolved.relative_to(resolved_root)
    except ValueError:
        return None
    if not relative.parts:
        return None
    owner_root = "/".join(relative.parts[:2]) if len(relative.parts) >= 2 else relative.parts[0]
    if owner_root not in TEAM_DOC_DIRS:
        return None
    return str(relative)


def selected_owner_docs(
    root: Path,
    work_state: object | None = None,
    explicit_paths: list[str] | None = None,
) -> tuple[str, ...]:
    """Select only context plus paths named by the active work item."""
    selected: set[str] = {"docs/context"}
    for value in explicit_paths or []:
        path = owner_doc_path(root, value)
        if path:
            selected.add(path)

    data = getattr(work_state, "data", {})
    if not isinstance(data, dict):
        data = {}
    manifest = data.get("context_manifest", {})
    if isinstance(manifest, dict):
        for value in normalize_list(manifest.get("docs")):
            path = owner_doc_path(root, value)
            if path:
                selected.add(path)
    for value in normalize_list(data.get("linked_docs") or data.get("backlinks")):
        path = owner_doc_path(root, value)
        if path:
            selected.add(path)

    # A state id is a cheap exact lookup for the matching owner document. It
    # avoids scanning optional owner directories while still finding a related
    # design or architecture file when the manifest is being bootstrapped.
    for key in ("id", "work_id"):
        slug = str(data.get(key) or "").strip()
        if not slug or slug in {MISSING, NOT_PROVIDED} or Path(slug).name != slug:
            continue
        for owner_dir in TEAM_DOC_DIRS:
            candidate = root / owner_dir / f"{slug}.md"
            if candidate.is_file():
                selected.add(str(candidate.relative_to(root)))
    return tuple(sorted(selected))


def status_files(status: str) -> list[str]:
    if status == MISSING:
        return []
    paths: list[str] = []
    for line in status.splitlines():
        # run() strips the first line's leading space from porcelain output.
        if len(line) >= 3 and line[0] in "MARCUD" and line[1] == " " and line[2] != " ":
            line = " " + line
        if len(line) < 4:
            continue
        path = line[3:].strip()
        if " -> " in path:
            path = path.rsplit(" -> ", 1)[1]
        if path:
            paths.append(path)
    return paths


def unique_lines(*values: str, extra: list[str] | None = None) -> str:
    seen: set[str] = set()
    lines: list[str] = []
    for value in values:
        if value == MISSING:
            continue
        for line in value.splitlines():
            item = line.strip()
            if item and item not in seen:
                seen.add(item)
                lines.append(item)
    for item in extra or []:
        if item and item not in seen:
            seen.add(item)
            lines.append(item)
    return "\n".join(lines) if lines else MISSING


def bullet(items: list[str] | None) -> str:
    clean = [item.strip() for item in items or [] if item.strip()]
    if not clean:
        return f"- {MISSING}"
    return "\n".join(f"- {item}" for item in clean)


def code_block(value: str) -> str:
    if value == MISSING:
        return MISSING
    return f"```text\n{value}\n```"


@dataclass
class Evidence:
    root: Path
    branch: str
    log: str
    status: str
    diff_stat: str
    diff_names: str
    changed_files: str
    docs: str
    fingerprint: str = MISSING
    version: int = VERSION


@dataclass
class AgentRecord:
    source: str
    agent: str
    role: str
    task: str
    input: str
    output: str
    conclusion: str
    adopted_output: str
    rejected_reason: str
    write_scope: list[str]
    status: str
    adoption: str
    conflicts: list[str]
    verification: list[str]
    warnings: list[str]


AGENT_RECORD_SCHEMA_PATH = Path("schemas/agent-record.schema.json")


def present(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip() not in {"", MISSING, NOT_PROVIDED}
    if isinstance(value, list):
        return any(present(item) for item in value)
    return True


def collect_evidence(root: Path, doc_paths: tuple[str, ...] | None = None,
                     *, version: int = VERSION) -> Evidence:
    status = run(["git", "status", "--short"], root)
    diff_names = run(["git", "diff", "--name-only"], root)
    diff_stat = run(["git", "diff", "--stat"], root)
    if version == 1:
        branch = first_existing_branch(root)
        fingerprint = legacy_digest(branch, status, diff_stat, diff_names)
    else:
        try:
            branch, fingerprint = workspace(root)
        except (OSError, ValueError):
            branch, fingerprint = first_existing_branch(root), MISSING
    return Evidence(
        root=root,
        branch=branch,
        fingerprint=fingerprint, version=version,
        log=run(["git", "log", "--oneline", "-n", "5"], root),
        status=status,
        diff_stat=diff_stat,
        diff_names=diff_names,
        changed_files=unique_lines(diff_names, extra=status_files(status)),
        docs=project_files(root, doc_paths or ("docs/context",)),
    )


def evidence_fingerprint(evidence: Evidence) -> str:
    return evidence.fingerprint


def validate_agent_record_shape(data: dict[str, object], source_path: Path) -> list[str]:
    warnings: list[str] = []
    required = ["agent", "role", "task", "status", "adoption", "write_scope", "verification"]
    for key in required:
        if not present(data.get(key)):
            warnings.append(f"{source_path}: 缺少 AgentRecord 字段 `{key}`")
    for key in ["write_scope", "conflicts", "verification"]:
        if key in data and data[key] is not None and not isinstance(data[key], list):
            warnings.append(f"{source_path}: `{key}` 应为数组")
    return warnings


def list_value(value: object) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    return [str(value)]


def text_value(data: dict[str, object], key: str, default: str = MISSING) -> str:
    value = data.get(key)
    if value is None or value == "":
        return default
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    return str(value)


def record_from_data(data: dict[str, object], source_path: Path, warnings: list[str] | None = None) -> AgentRecord:
    shape_warnings = validate_agent_record_shape(data, source_path)
    return AgentRecord(
        source=text_value(data, "source", "agent-record"),
        agent=text_value(data, "agent", source_path.stem),
        role=text_value(data, "role", "unknown"),
        task=text_value(data, "task"),
        input=text_value(data, "input"),
        output=text_value(data, "output"),
        conclusion=text_value(data, "conclusion"),
        adopted_output=text_value(data, "adopted_output"),
        rejected_reason=text_value(data, "rejected_reason"),
        write_scope=list_value(data.get("write_scope")),
        status=text_value(data, "status", "unknown"),
        adoption=text_value(data, "adoption", "unknown"),
        conflicts=list_value(data.get("conflicts")),
        verification=list_value(data.get("verification")),
        warnings=[*(warnings or []), *shape_warnings],
    )


def parse_frontmatter(text: str) -> tuple[dict[str, object], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end == -1:
        return {}, text
    meta: dict[str, object] = {}
    current_key: str | None = None
    for raw_line in text[4:end].splitlines():
        line = raw_line.rstrip()
        if not line:
            continue
        if line.startswith("  - ") and current_key:
            meta.setdefault(current_key, [])
            if isinstance(meta[current_key], list):
                meta[current_key].append(line[4:].strip())
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        current_key = key.strip()
        value = value.strip()
        if value == "[]":
            meta[current_key] = []
        elif value:
            meta[current_key] = value.strip("\"'")
        else:
            meta[current_key] = []
    return meta, text[end + 4 :].lstrip()


def markdown_section(body: str, heading: str) -> str:
    pattern = rf"(?ims)^#\s+{re.escape(heading)}\s*\n(.*?)(?=^#\s+|\Z)"
    match = re.search(pattern, body)
    if not match:
        return MISSING
    return match.group(1).strip() or MISSING


def parse_markdown_record(path: Path, text: str) -> AgentRecord:
    meta, body = parse_frontmatter(text)
    data = dict(meta)
    data.setdefault("task", markdown_section(body, "Task"))
    data.setdefault("output", markdown_section(body, "Output"))
    data.setdefault("conclusion", markdown_section(body, "Conclusion"))
    return record_from_data(data, path)


def parse_agent_record(path_text: str, root: Path) -> AgentRecord:
    path = Path(path_text)
    if not path.is_absolute():
        path = root / path
    if not path.exists() or not path.is_file():
        return record_from_data(
            {"agent": Path(path_text).stem, "source": "unknown"},
            path,
            [f"记录文件不存在：{path_text}"],
        )

    text = path.read_text(encoding="utf-8", errors="replace").strip()
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            return record_from_data(
                {"agent": path.stem, "source": "unknown"},
                path,
                [f"JSON 无法解析：{exc.msg}"],
            )
        if not isinstance(data, dict):
            return record_from_data(
                {"agent": path.stem, "source": "unknown"},
                path,
                ["JSON 顶层必须是对象"],
            )
        return record_from_data(data, path)

    return parse_markdown_record(path, text)


def collect_agent_records(paths: list[str], root: Path) -> list[AgentRecord]:
    return [parse_agent_record(path, root) for path in paths]


def agent_record_markdown(records: list[AgentRecord]) -> str:
    if not records:
        return MISSING
    chunks: list[str] = []
    for record in records:
        chunks.append(
            "\n".join(
                [
                    f"### {record.agent}",
                    f"- 来源：{record.source}",
                    f"- 角色：{record.role}",
                    f"- 状态：{record.status}",
                    f"- 采纳状态：{record.adoption}",
                    f"- 任务：{record.task}",
                    f"- 输入：{record.input}",
                    f"- 输出：{record.output}",
                    f"- 结论：{record.conclusion}",
                    f"- 已采纳输出：{record.adopted_output}",
                    f"- 未采纳原因：{record.rejected_reason}",
                    f"- 写入范围：{', '.join(record.write_scope) if record.write_scope else MISSING}",
                    f"- 冲突：{', '.join(record.conflicts) if record.conflicts else MISSING}",
                    f"- 验证：{', '.join(record.verification) if record.verification else MISSING}",
                    f"- 警告：{', '.join(record.warnings) if record.warnings else MISSING}",
                ]
            )
        )
    return "\n\n".join(chunks)


def overlapping_scopes(records: list[AgentRecord]) -> list[str]:
    owners: dict[str, list[str]] = {}
    for record in records:
        for scope in record.write_scope:
            path = os.path.normcase(os.path.normpath(scope.replace("\\", "/")))
            owners.setdefault(path.replace("\\", "/"), []).append(record.agent)
    conflicts: list[str] = []
    for scope, agents in sorted(owners.items()):
        participants = set(agents)
        for parent in Path(scope).parents:
            participants.update(owners.get(parent.as_posix(), []))
        unique_agents = sorted(participants)
        if len(unique_agents) > 1:
            conflicts.append(f"{scope}：{', '.join(unique_agents)}")
    return conflicts


def boundary_markdown(records: list[AgentRecord]) -> str:
    if not records:
        return MISSING
    # 单条记录的角色、写入范围、采纳与验证详情已由「Agent 交接信息」完整渲染，
    # 这里只保留跨 agent 的并行边界分析，避免同一批字段重复出现。
    scope_conflicts = overlapping_scopes(records)
    failed = [record.agent for record in records if record.status == "failed"]
    rejected = [record.agent for record in records if record.adoption == "rejected"]
    return "\n".join(
        [
            "- 单条记录的角色、写入范围、采纳与验证详情见「Agent 交接信息」。",
            f"- 潜在写入冲突：{', '.join(scope_conflicts) if scope_conflicts else MISSING}",
            f"- 失败记录观察项：{', '.join(failed) if failed else MISSING}",
            f"- 未采纳记录观察项：{', '.join(rejected) if rejected else MISSING}",
        ]
    )


def inline_items(items: object) -> str:
    clean = normalize_list(items)
    return ", ".join(clean) if clean else MISSING


def current_work_state_markdown(work_state: dict[str, object]) -> str:
    fresh = work_state.get("fresh")
    freshness = "fresh" if fresh else "stale"
    if not work_state.get("present"):
        freshness = MISSING
    return "\n".join(
        [
            f"- 状态文件：{work_state.get('path', MISSING)}",
            f"- ID：{work_state.get('id', MISSING)}",
            f"- 工作 ID：{work_state.get('work_id', MISSING)}",
            f"- 阶段：{work_state.get('stage', MISSING)}",
            f"- 状态：{work_state.get('status', MISSING)}",
            f"- 生命周期：{work_state.get('lifecycle_state', MISSING)}",
            f"- 负责人：{work_state.get('owner', MISSING)}",
            f"- 下一步：{work_state.get('next_action', MISSING)}",
            f"- 下一阶段：{work_state.get('next_phase', MISSING)}",
            f"- 推荐 skill：{work_state.get('next_skill', MISSING)}",
            f"- 认领人：{work_state.get('claimed_by', MISSING)}",
            f"- 认领时间：{work_state.get('claimed_at', MISSING)}",
            f"- 关联 docs：{inline_items(work_state.get('linked_docs'))}",
            f"- 新鲜度：{freshness} ({work_state.get('fresh_reason', MISSING)})",
            f"- 警告：{inline_items(work_state.get('warnings'))}",
        ]
    )


def context_manifest_markdown(work_state: dict[str, object]) -> str:
    manifest = work_state.get("context_manifest", {})
    if not isinstance(manifest, dict):
        manifest = {}
    return "\n".join(
        [
            f"- docs：{inline_items(manifest.get('docs'))}",
            f"- code：{inline_items(manifest.get('code'))}",
            f"- evidence：{inline_items(manifest.get('evidence'))}",
        ]
    )


def evidence_map_markdown(
    args: argparse.Namespace,
    evidence: Evidence,
    records: list[AgentRecord],
    work_state: dict[str, object],
) -> str:
    changed_source = "git diff --name-only + git status --short"
    agent_source = "--agent-record" if records else MISSING
    state_source = work_state.get("path", "project/handoffs/current-work-state.md")
    manifest_present = bool(work_state.get("context_manifest_present"))
    return "\n".join(
        [
            f"- 当前目标：{args.goal}",
            "  - 证据来源：用户输入 `--goal`",
            "  - 可信度：高" if args.goal != NOT_PROVIDED else "  - 可信度：未验证",
            f"- 当前阶段：{args.stage}",
            "  - 证据来源：用户输入 `--stage`",
            "  - 可信度：高" if args.stage != NOT_PROVIDED else "  - 可信度：未验证",
            f"- 当前工作状态：{state_source}",
            "  - 证据来源：current-work-state 机器可读状态块"
            if work_state.get("present")
            else "  - 证据来源：未发现",
            "  - 可信度：高" if work_state.get("present") else "  - 可信度：未验证",
            f"- Context Manifest：docs/code/evidence = {context_manifest_markdown(work_state).replace(chr(10), '; ')}",
            "  - 证据来源：current-work-state.context_manifest"
            if manifest_present
            else "  - 证据来源：未发现",
            "  - 可信度：高" if manifest_present else "  - 可信度：未验证",
            f"- 主要改动文件：{evidence.changed_files}",
            f"  - 证据来源：{changed_source}",
            "  - 可信度：高" if evidence.changed_files != MISSING else "  - 可信度：未验证",
            f"- 选中的 owner docs：{evidence.docs}",
            "  - 证据来源：docs/context、current-work-state manifest/backlinks 或 work-id 精确匹配",
            "  - 可信度：高" if evidence.docs != MISSING else "  - 可信度：未验证",
            f"- Agent 记录：{agent_source}",
            "  - 证据来源：本地 agent record 文件" if records else "  - 证据来源：未发现",
            "  - 可信度：高" if records else "  - 可信度：未验证",
        ]
    )


def risk_register_markdown(args: argparse.Namespace) -> str:
    risk = args.risk or MISSING
    if risk == MISSING:
        return f"- 风险：{risk}"
    # 缓解动作不能回退到下一步：两者语义不同，缺省时如实标注未提供。
    mitigation = args.risk_mitigation or NOT_PROVIDED
    return "\n".join(
        [
            f"- 风险：{risk}",
            f"- 触发条件：{args.risk_trigger}",
            f"- 影响：{args.risk_impact}",
            f"- 缓解动作：{mitigation}",
        ]
    )


def next_action_contract_markdown(args: argparse.Namespace) -> str:
    return "\n".join(
        [
            f"- 下一步动作：{args.next_step}",
            f"- 输入：{', '.join(args.next_input) if args.next_input else NOT_PROVIDED}",
            f"- 触达文件：{', '.join(args.next_file) if args.next_file else NOT_PROVIDED}",
            f"- 验证命令：{args.validation}",
            f"- 完成标志：{args.done_when}",
        ]
    )


def quality_report(
    args: argparse.Namespace,
    evidence: Evidence,
    records: list[AgentRecord],
    work_state: dict[str, object],
) -> dict[str, object]:
    handoff_questions = {
        "current_goal": present(args.goal),
        "completed_work": present(args.completed),
        "changed_files": evidence.changed_files != MISSING,
        "why": present(args.why),
        "risks_or_blockers": args.blocker not in ("", NOT_PROVIDED) or args.risk != MISSING,
        "next_step": present(args.next_step),
        "validation": present(args.validation),
    }
    evidence_claims = {
        "current_goal": present(args.goal),
        "current_stage": present(args.stage),
        "changed_files": evidence.changed_files != MISSING,
        "selected_owner_docs": evidence.docs != MISSING,
        "current_work_state": bool(work_state.get("present")),
        "context_manifest": bool(work_state.get("context_manifest_present")),
    }
    if records:
        evidence_claims["agent_records"] = True
    next_required = {
        "next_step": present(args.next_step),
        "validation": present(args.validation),
        "done_when": present(args.done_when),
    }
    missing_questions = [key for key, ok in handoff_questions.items() if not ok]
    missing_claims = [key for key, ok in evidence_claims.items() if not ok]
    missing_next = [key for key, ok in next_required.items() if not ok]
    optional_next_missing = [key for key, ok in {"next_input": present(args.next_input), "next_file": present(args.next_file)}.items() if not ok]
    score_parts = [
        (len(handoff_questions) - len(missing_questions)) / len(handoff_questions),
        (len(evidence_claims) - len(missing_claims)) / len(evidence_claims),
        (len(next_required) - len(missing_next)) / len(next_required),
    ]
    fields = ("goal", "stage", "owner", "next_step")
    if evidence.version == VERSION:
        fields += ("next_input", "next_file", "blocker", "needs_confirmation", "validation",
                   "done_when", "why", "risk", "risk_trigger", "risk_impact", "risk_mitigation",
                   "completed", "unfinished")
    return {
        "schema_version": evidence.version,
        "task": args.task,
        "manual_fields": {key: getattr(args, key) for key in fields},
        "score": round(sum(score_parts) / len(score_parts) * 100),
        "handoff_questions": {
            "total": len(handoff_questions),
            "missing_count": len(missing_questions),
            "missing": missing_questions,
            "answers": handoff_questions,
        },
        "evidence_map": {
            "core_claims": sorted(evidence_claims),
            "covered": not missing_claims,
            "missing": missing_claims,
        },
        "next_action_contract": {
            "complete": not missing_next,
            "missing_required": missing_next,
            "missing_optional": optional_next_missing,
        },
        "execution_contract": (args.execution_contract if args.execution_contract is not None
                               else work_state.get("execution_contract", {})),
        "agent_record_schema": {
            "schema": AGENT_RECORD_SCHEMA_PATH.as_posix(),
            "records": len(records),
            "warnings": [warning for record in records for warning in record.warnings],
        },
        "current_work_state": work_state,
        "context_manifest": work_state.get("context_manifest", {"docs": [], "code": [], "evidence": []}),
        "evidence_freshness": {
            "status": "fresh_at_generation" if evidence.fingerprint != MISSING else "unavailable",
            "fingerprint": evidence_fingerprint(evidence),
            "source": ("git status v2, HEAD, index and dirty file contents" if evidence.version == VERSION
                       else "git branch + git status --short + git diff --stat + git diff --name-only"),
            "check_command": "python3 scripts/check_snapshot_freshness.py <snapshot.md>",
        },
    }


def render(
    args: argparse.Namespace,
    evidence: Evidence,
    agent_records: list[AgentRecord],
    work_state: dict[str, object],
) -> str:
    quality = quality_report(args, evidence, agent_records, work_state)
    blocker = args.blocker or NOT_PROVIDED
    if blocker != MISSING:
        can_continue = "待核对阻塞" if blocker == NOT_PROVIDED else "需要处理阻塞"
    elif args.needs_confirmation != MISSING:
        can_continue = "需要确认" if args.needs_confirmation != NOT_PROVIDED else "待核对确认项"
    elif not work_state.get("present"):
        can_continue = "需要先建立 current-work-state"
    elif not work_state.get("context_manifest_present"):
        can_continue = "需要先补齐 current-work-state.context_manifest"
    elif not work_state.get("fresh"):
        can_continue = "需要先刷新 current-work-state"
    elif work_state.get("lifecycle_state") == "finished" or work_state.get("status") == "finished":
        can_continue = "当前状态已关闭"
    elif (work_state.get("status") in ("executing", "failed", "interrupted")
          or work_state.get("issues") or (evidence.version == VERSION and holds(quality))):
        can_continue = "需要核对当前工作状态"
    else:
        can_continue = "是"
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    body = f"""
## 1. 当前目标
- 本轮目标：{args.goal}
- 当前阶段：{args.stage}
- 负责人：{args.owner}
- 是否可继续：{can_continue}

## 2. 当前工作状态
{current_work_state_markdown(work_state)}

## 3. 工作区状态
- 工作区：`{evidence.root}`
- 分支：{evidence.branch}
- 最近提交：
{code_block(evidence.log)}
- 未提交变更：
{code_block(evidence.status)}
- diff 统计：
{code_block(evidence.diff_stat)}
- 主要改动文件：
{code_block(evidence.changed_files)}

## 4. 已完成
{bullet(args.completed)}

## 5. 未完成
{bullet(args.unfinished)}

## 6. 阻塞与风险
- 阻塞：{blocker}
{risk_register_markdown(args)}
- 需要用户确认：{args.needs_confirmation}

## 7. Context Manifest
{context_manifest_markdown(work_state)}

## 8. Evidence Map
{evidence_map_markdown(args, evidence, agent_records, work_state)}

## 9. Next Action Contract
{next_action_contract_markdown(args)}

## 10. Agent 交接信息
- 参与代理与结论：
{bullet(args.agent_summary)}
- Agent records：
{agent_record_markdown(agent_records)}
- 可复用发现：
{bullet(args.reusable_finding)}
- 修改原因：{args.why}

## 11. 复现命令
```bash
git status --short
git diff --stat
git diff --name-only
git log --oneline -n 5
```

## 12. Agent 并行边界
{boundary_markdown(agent_records)}
"""
    if evidence.version == VERSION:
        quality["snapshot_digest"] = seal(quality, body)
    title = " ".join(args.task.splitlines())
    return (
        f"# Handoff Snapshot: {title}\n\n生成时间：{generated_at}\n\n"
        "## 0. 机器可读质量评分\n```json\n"
        + json.dumps(quality, ensure_ascii=False, sort_keys=True)
        + "\n```\n" + body
    )


def ensure_output_location(
    path: Path,
    root: Path,
    allow_repo_personal: bool = False,
) -> Path:
    resolved = path.resolve()
    resolved_root = root.resolve()
    repo_personal_dir = (resolved_root / "project" / "handoffs").resolve()
    if allow_repo_personal and repo_personal_dir != resolved_root / "project" / "handoffs":
        raise ValueError("repo-local personal archive must not redirect through links")
    if allow_repo_personal and resolved == repo_personal_dir:
        ignored = subprocess.run(
            ["git", "check-ignore", "-q", "--", "project/handoffs"],
            cwd=resolved_root,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if ignored.returncode != 0:
            raise ValueError("repo-local personal archive must be ignored by Git at /project/")
        return resolved
    if resolved == resolved_root or resolved_root in resolved.parents:
        raise ValueError("snapshot output must be outside the repository root")
    return resolved


def resolve_output_dir(args: argparse.Namespace, root: Path) -> tuple[Path, bool]:
    allow_repo_personal = False
    if args.output_dir:
        output_dir = Path(args.output_dir).expanduser()
        if not output_dir.is_absolute():
            output_dir = root / output_dir
    elif args.personal_root:
        personal_root = Path(args.personal_root).expanduser()
        if not personal_root.is_absolute():
            personal_root = root / personal_root
        personal_root = personal_root.resolve()
        allow_repo_personal = personal_root == root.resolve()
        output_dir = personal_root / "project" / "handoffs"
    else:
        allow_repo_personal = True
        output_dir = root.resolve() / "project" / "handoffs"

    return ensure_output_location(output_dir, root, allow_repo_personal), allow_repo_personal


def validate_timestamp(value: str) -> str:
    if value in {".", ".."} or not SAFE_TIMESTAMP.fullmatch(value):
        raise ValueError(
            "timestamp must match [A-Za-z0-9][A-Za-z0-9._-]* and cannot be . or .."
        )
    return value


def write_snapshot(args: argparse.Namespace, root: Path) -> Path:
    if args.state and args.personal_root:
        raise ValueError("--state and --personal-root cannot be combined")
    timestamp = validate_timestamp(
        args.timestamp or datetime.now().strftime("%Y%m%d-%H%M%S")
    )
    output_dir, allow_repo_personal = resolve_output_dir(args, root)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_dir = ensure_output_location(output_dir, root, allow_repo_personal)
    if output_dir.is_symlink() or not output_dir.is_dir():
        raise ValueError("snapshot output directory must be a real directory")

    output = output_dir / f"snapshot-{timestamp}.md"
    if output.exists() or output.is_symlink():
        raise ValueError(f"snapshot target already exists or is a symlink: {output}")

    state_path = output_dir / "current-work-state.md" if args.personal_root else args.state
    work_state = load_current_work_state(root, state_path)
    selected_docs = selected_owner_docs(root, work_state, args.context_doc)
    # The more expensive byte scan is opt-in until resource parity is established.
    version = VERSION if args.v2 or work_state.data.get("evidence_version") == VERSION else 1
    evidence = collect_evidence(root, selected_docs, version=version)
    work_state_summary = summarize_current_work_state(work_state, root, evidence_fingerprint(evidence))
    agent_records = collect_agent_records(args.agent_record, root)
    content = render(args, evidence, agent_records, work_state_summary)
    output_dir = ensure_output_location(output_dir, root, allow_repo_personal)

    file_flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    dir_flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        file_flags |= os.O_NOFOLLOW
        dir_flags |= os.O_NOFOLLOW
    if hasattr(os, "O_DIRECTORY"):
        dir_flags |= os.O_DIRECTORY

    if os.name == "nt":
        from windows_snapshot import write_exclusive

        write_exclusive(output, content)
        return output

    try:
        dir_fd = os.open(output_dir, dir_flags)
    except OSError as exc:
        raise ValueError(f"cannot open snapshot output directory safely: {exc}") from exc

    try:
        opened_dir = os.fstat(dir_fd)
        path_dir = output_dir.stat(follow_symlinks=False)
        if (opened_dir.st_dev, opened_dir.st_ino) != (path_dir.st_dev, path_dir.st_ino):
            raise ValueError("snapshot output directory changed during validation")
        fd = os.open(output.name, file_flags, 0o600, dir_fd=dir_fd)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        output_dir = ensure_output_location(output_dir, root, allow_repo_personal)
        path_dir = output_dir.stat(follow_symlinks=False)
        if (opened_dir.st_dev, opened_dir.st_ino) != (path_dir.st_dev, path_dir.st_ino):
            raise ValueError("snapshot output directory changed during write")
    except FileExistsError as exc:
        raise ValueError(
            f"snapshot target already exists or is a symlink: {output}"
        ) from exc
    except OSError as exc:
        raise ValueError(f"cannot create snapshot target safely: {output}: {exc}") from exc
    finally:
        os.close(dir_fd)

    return output


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Generate a RelayStack handoff snapshot.")
    p.add_argument("--v2", action="store_true",
                   help="include decision fields and hash dirty bytes, automatic after init or refresh")
    p.add_argument("--task", default="当前任务")
    p.add_argument("--goal", default=NOT_PROVIDED)
    p.add_argument("--stage", default=NOT_PROVIDED)
    p.add_argument("--owner", default=NOT_PROVIDED)
    p.add_argument("--why", default=NOT_PROVIDED)
    p.add_argument("--next-step", default=NOT_PROVIDED)
    p.add_argument("--blocker", default=NOT_PROVIDED)
    p.add_argument("--risk", default=MISSING)
    p.add_argument("--risk-trigger", default=NOT_PROVIDED)
    p.add_argument("--risk-impact", default=NOT_PROVIDED)
    p.add_argument("--risk-mitigation", default=NOT_PROVIDED)
    p.add_argument("--needs-confirmation", default=NOT_PROVIDED)
    p.add_argument("--validation", default=NOT_PROVIDED)
    p.add_argument("--done-when", default=NOT_PROVIDED)
    p.add_argument(
        "--execution-contract",
        type=json.loads,
        default=None,
        help='机器执行契约 JSON，例如 {"actions":["..."],"validation":["..."]}',
    )
    p.add_argument("--next-input", action="append", default=[])
    p.add_argument("--next-file", action="append", default=[])
    p.add_argument("--completed", action="append", default=[])
    p.add_argument("--unfinished", action="append", default=[])
    p.add_argument("--agent-record", action="append", default=[])
    p.add_argument("--agent-summary", action="append", default=[])
    p.add_argument("--reusable-finding", action="append", default=[])
    p.add_argument(
        "--context-doc",
        action="append",
        default=[],
        help="explicit related owner-doc path; may be repeated",
    )
    p.add_argument("--state", type=Path, help="custom live state path, paired with manager --state")
    output_group = p.add_mutually_exclusive_group()
    output_group.add_argument(
        "--personal-root",
        help=(
            "personal root; writes to <personal-root>/project/handoffs; "
            "the Git root is allowed only when /project/ is ignored"
        ),
    )
    output_group.add_argument(
        "--output-dir",
        help="explicit snapshot output directory outside the repository",
    )
    p.add_argument(
        "--timestamp",
        help="safe filename fragment: [A-Za-z0-9][A-Za-z0-9._-]*",
    )
    p.add_argument("--self-test", action="store_true")
    return p


def self_test() -> None:
    with tempfile.TemporaryDirectory() as temp:
        sandbox = Path(temp)
        root = sandbox / "repo"
        root.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        (root / ".gitignore").write_text("/project/\n", encoding="utf-8")
        (root / "docs" / "context").mkdir(parents=True)
        (root / "docs" / "context" / "allowed.md").write_text("allowed\n", encoding="utf-8")
        (root / "docs" / "dev").mkdir(parents=True)
        (root / "docs" / "dev" / "excluded.md").write_text("excluded\n", encoding="utf-8")
        (root / "docs" / "design").mkdir(parents=True)
        (root / "docs" / "design" / "unselected.md").write_text("unselected\n", encoding="utf-8")
        json_record = root / "worker-a.json"
        json_record.write_text(
            json.dumps(
                {
                    "source": "agent-record",
                    "agent": "worker_a",
                    "role": "worker",
                    "task": "实现 Agent record 输入",
                    "output": "新增 --agent-record",
                    "conclusion": "可以作为 handoff 证据",
                    "adopted_output": "保留 agent record schema",
                    "write_scope": ["skills/rs-handoff/scripts/generate_snapshot.py"],
                    "status": "completed",
                    "adoption": "adopted",
                    "verification": ["self-test"],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        md_record = root / "reviewer.md"
        md_record.write_text(
            """---
source: agent-record
agent: reviewer_a
role: reviewer
status: completed
adoption: reference
write_scope:
  - skills/rs-handoff/scripts/generate_snapshot.py
conflicts: []
verification:
  - read snapshot
---

# Task
审查快照内容。

# Output
确认 record 可进入快照。

# Conclusion
Markdown record 可解析。
""",
            encoding="utf-8",
        )
        initial_evidence = collect_evidence(root)
        initial_fingerprint = evidence_fingerprint(initial_evidence)
        write_current_work_state(
            root / "project" / "handoffs" / "current-work-state.md",
            {
                "schema_version": 1,
                "work_id": "snapshot-contract",
                "evidence_version": VERSION,
                "stage": "implement",
                "owner": "current agent",
                "next_action": "accept",
                "next_skill": "rs-feat-accept",
                "status": "active",
                "claimed_by": "current agent",
                "claimed_at": "2000-01-01 00:00:00",
                "updated_at": "2000-01-01 00:00:00",
                "evidence_fingerprint": initial_fingerprint,
                "current_fingerprint": initial_fingerprint,
                "linked_docs": ["docs/context/allowed.md"],
                "backlinks": ["docs/context/allowed.md"],
                "context_manifest": {
                    "docs": ["docs/context/allowed.md"],
                    "code": ["skills/rs-handoff/scripts/generate_snapshot.py"],
                    "evidence": ["git status --short", "git diff --stat"],
                },
                "context_manifest_present": True,
                "notes": ["self-test state"],
                "warnings": [],
            },
        )
        args = parser().parse_args(
            [
                "--task",
                "测试任务",
                "--blocker", MISSING,
                "--needs-confirmation", MISSING,
                "--goal",
                "生成交接快照",
                "--stage",
                "自检",
                "--completed",
                "完成脚本渲染",
                "--next-step",
                "读取快照",
                "--validation",
                "检查必要章节",
                "--done-when",
                "snapshot 包含证据、风险和下一步契约",
                "--risk",
                "交接信息不完整",
                "--risk-trigger",
                "下一个 owner 只读 snapshot",
                "--risk-impact",
                "重复探索或误判状态",
                "--risk-mitigation",
                "为关键结论附证据来源",
                "--next-input",
                "snapshot-benchmark.md",
                "--next-file",
                "skills/rs-handoff/scripts/generate_snapshot.py",
                "--agent-record",
                str(json_record),
                "--agent-record",
                str(md_record),
                "--agent-record",
                "missing.json",
                "--output-dir",
                str(sandbox / "handoffs"),
                "--timestamp",
                "20000101-000000",
            ]
        )
        output = write_snapshot(args, root)
        text = output.read_text(encoding="utf-8")
        assert output.name == "snapshot-20000101-000000.md"
        assert "# Handoff Snapshot: 测试任务" in text
        assert "## 0. 机器可读质量评分" in text
        assert '"missing_count": 1' in text
        assert '"evidence_freshness"' in text
        assert "scripts/check_snapshot_freshness.py" in text
        assert "schemas/agent-record.schema.json" in text
        assert "- 是否可继续：是" in text
        assert "## 2. 当前工作状态" in text
        assert "snapshot-contract" in text
        assert '"id": "snapshot-contract"' in text
        assert '"next_phase": "accept"' in text
        assert '"lifecycle_state": "active"' in text
        assert "rs-feat-accept" in text
        assert "## 3. 工作区状态" in text
        assert "## 6. 阻塞与风险" in text
        assert "## 7. Context Manifest" in text
        assert "## 8. Evidence Map" in text
        assert "docs/context/**" not in text
        assert "handoff/**" not in text
        assert "docs/context/allowed.md" in text
        assert "docs/design/unselected.md" not in text
        assert "docs/dev/excluded.md" not in text
        assert status_files("M .gitignore\n?? docs/new.md") == [
            ".gitignore",
            "docs/new.md",
        ]
        # 风险只出现一次：Risk Register 已并入「阻塞与风险」。
        assert text.count("- 风险：") == 1
        assert "触发条件" in text
        assert "缓解动作" in text
        assert "## 9. Risk Register" not in text
        # 下一步只出现一次：下一步已并入 Next Action Contract。
        assert "## 9. Next Action Contract" in text
        assert text.count("下一步动作：") == 1
        assert "## 13. 下一步" not in text
        assert "## 10. Agent 交接信息" in text
        # 项目上下文已移除：README/owner-doc/skills 内容由同仓库的接手方直接读取，
        # 作用域证据由 Evidence Map 的「选中的 owner docs」与 Context Manifest 承担。
        assert "## 10. 项目上下文" not in text
        assert "git status --short" in text
        assert "完成脚本渲染" in text
        assert "为关键结论附证据来源" in text
        assert "snapshot 包含证据、风险和下一步契约" in text
        assert "worker_a" in text
        assert "reviewer_a" in text
        assert "记录文件不存在：missing.json" in text
        assert "已采纳输出" in text
        assert "## 12. Agent 并行边界" in text
        assert "潜在写入冲突" in text
        assert "reviewer_a, worker_a" in text

        repo_args = parser().parse_args(["--timestamp", "repo-personal"])
        repo_output = write_snapshot(repo_args, root)
        assert repo_output == (root / "project" / "handoffs" / "snapshot-repo-personal.md").resolve()
        assert repo_output.is_file()

        unignored_root = sandbox / "unignored-repo"
        unignored_root.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=unignored_root, check=True)
        try:
            write_snapshot(parser().parse_args([]), unignored_root)
        except ValueError as exc:
            assert "must be ignored by Git" in str(exc)
        else:
            raise AssertionError("expected default repo-local output ignore rejection")

        external_personal_args = parser().parse_args(
            [
                "--personal-root",
                str(sandbox / "personal"),
                "--timestamp",
                "external-personal",
            ]
        )
        external_personal_output = write_snapshot(external_personal_args, root)
        assert external_personal_output == (
            sandbox / "personal" / "project" / "handoffs" / "snapshot-external-personal.md"
        ).resolve()

        for invalid_args in [
            ["--output-dir", str(root / "project" / "handoffs")],
            ["--personal-root", str(root / "nested")],
        ]:
            try:
                write_snapshot(parser().parse_args(invalid_args), root)
            except ValueError:
                pass
            else:
                raise AssertionError(f"expected repository-local output rejection: {invalid_args}")


def main() -> int:
    argument_parser = parser()
    args = argument_parser.parse_args()
    if args.self_test:
        self_test()
        print("self-test ok")
        return 0
    root = git_root(Path.cwd())
    try:
        output = write_snapshot(args, root)
    except (ValueError, OSError) as exc:
        argument_parser.error(str(exc))
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
