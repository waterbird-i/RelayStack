#!/usr/bin/env python3
"""Local RelayStack work state. Snapshots are inputs, never a second live record."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from generate_snapshot import git_root
from snapshot_protocol import (
    VERSION, check, holds, inspect_snapshot, legacy_fingerprint,
    quality_block as parse_snapshot_quality, workspace,
)
from work_state_lib import (
    DEFAULT_STATE_PATH, MISSING, digest, load_current_work_state,
    normalize_execution_contract, normalize_manifest, recommended_phase,
    recommended_skill, state_lock, text_value, write_current_work_state,
)


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def state_key(state: dict) -> str:
    return text_value(state, "work_id", text_value(state, "id"))


def validate_live_state(state: dict, source: str) -> None:
    if not isinstance(state, dict) or not state:
        raise SystemExit(f"{source}: current-work-state 不存在")
    if state.get("status") == "finished" or state.get("active", True) is not True:
        raise SystemExit(f"{source}: current-work-state 已结束或非活动状态")
    if (state.get("status") not in ("active", "claimed", "failed", "executing", "interrupted")
            or state.get("lifecycle_state", "active") != "active"
            or state.get("is_finished", False) is not False):
        raise SystemExit(f"{source}: conflicting lifecycle flags")
    if (not isinstance(state.get("work_id"), str) or state_key(state) == MISSING
            or state.get("id", state_key(state)) != state_key(state)):
        raise SystemExit(f"{source}: invalid work_id")
    if not isinstance(state.get("next_action"), str) or not state["next_action"].strip():
        raise SystemExit(f"{source}: missing next action")
    if not isinstance(state.get("notes", []), list):
        raise SystemExit(f"{source}: invalid notes")
    if type(state.get("revision", 0)) is not int or state.get("revision", 0) < 0:
        raise SystemExit(f"{source}: invalid revision")
    manifest, errors = normalize_manifest(state.get("context_manifest"))
    if errors or not any(manifest.values()) or state.get("context_manifest_present", True) is not True:
        raise SystemExit(f"{source}: current-work-state 缺少 context manifest")


def load_live(root: Path, path: Path) -> dict:
    state = load_current_work_state(root, path)
    validate_live_state(state.data, str(path))
    if state.warnings:
        raise SystemExit("; ".join(state.warnings))
    return state.data


def receipt(data: dict) -> str:
    return digest({k: v for k, v in data.items() if k != "claim_receipt"})


def prepare_transition(root: Path, args: argparse.Namespace, command: str) -> tuple[dict, dict, dict]:
    quality = parse_snapshot_quality(args.snapshot)
    snapshot_state = quality.get("current_work_state")
    validate_live_state(snapshot_state, str(args.snapshot))
    if not all(snapshot_state.get(key) is True for key in ("present", "active", "context_manifest_present")):
        raise SystemExit("snapshot missing state or context manifest")
    live = load_live(root, args.state)
    if state_key(snapshot_state) != state_key(live):
        raise SystemExit("work_id mismatch")
    if live["status"] in {"executing", "interrupted", "failed"}:
        raise SystemExit("Review side effects and recover before continuing")
    actor = args.claimed_by or args.owner
    if not actor or not actor.strip() or actor.strip() == MISSING:
        raise SystemExit("identify the claimant with --claimed-by or --owner")
    args.claimed_by = actor.strip()
    if live["status"] == "claimed" and live.get("claimed_by") != args.claimed_by:
        raise SystemExit("state conflict: already claimed, explicit transfer required")
    freshness = check(root, args.snapshot, quality)
    if not freshness["fresh"]:
        raise SystemExit(json.dumps(freshness, ensure_ascii=False))
    same_claim = (
        live["status"] == "claimed" and live.get("source_id") == digest(quality)
        and live.get("claim_receipt") == receipt(live)
    )
    if quality.get("schema_version") == VERSION:
        if snapshot_state.get("fresh") is not True or snapshot_state.get("issues"):
            raise SystemExit("snapshot carries stale live state, refresh and regenerate")
        if (snapshot_state.get("state_digest") != digest(live) and not same_claim):
            raise SystemExit("state conflict: live revision changed, regenerate snapshot")
        if live.get("evidence_fingerprint") != freshness["current_fingerprint"]:
            raise SystemExit("stale live evidence, refresh and regenerate")
    else:
        if live.get("evidence_version") == VERSION:
            raise SystemExit("regenerate a v2 snapshot for the upgraded live state")
        if command == "execute" or not args.confirm_legacy:
            raise SystemExit("legacy snapshot: review manually and use --confirm-legacy or regenerate")
        if not same_claim and live["status"] != "active":
            raise SystemExit("legacy snapshot does not own this claim")
        if live.get("evidence_fingerprint") != freshness["current_fingerprint"]:
            raise SystemExit("stale legacy live evidence")
    if live["context_manifest"] != snapshot_state.get("context_manifest"):
        raise SystemExit("snapshot and live context manifest disagree")
    return freshness, quality, live


def save(path: Path, data: dict) -> None:
    data.update(revision=data.get("revision", 0) + 1, updated_at=now())
    data.pop("claim_receipt", None)
    if data["status"] == "claimed":
        data["claim_receipt"] = receipt(data)
    write_current_work_state(path, data)


def set_action(data: dict, action: str) -> None:
    data.update(next_action=action, next_phase=recommended_phase(action),
                next_skill=recommended_skill(action))


def claim(args: argparse.Namespace, data: dict, q: dict) -> None:
    fields = q.get("manual_fields", {})
    if not isinstance(fields, dict):
        raise ValueError("invalid manual fields")
    claimed_at = data.get("claimed_at") if data.get("status") == "claimed" else None
    data.update(status="claimed", active=True, lifecycle_state="active", is_finished=False,
                claimed_by=args.claimed_by, claimed_at=claimed_at or now(), source_id=digest(q),
                source_snapshot=str(args.snapshot.resolve()),
                source_snapshot_fingerprint=q["evidence_freshness"]["fingerprint"],
                context_manifest_present=True)
    if args.owner:
        data["owner"] = args.owner
    data["notes"] = list(data.get("notes") or []) + args.note
    data.setdefault("next_phase", recommended_phase(data["next_action"], data.get("stage")))
    if fields.get("validation") not in (None, "", MISSING, "未提供"):
        data["validation"] = fields["validation"]


def close(data: dict, actor: str, action: str) -> None:
    stamp = now()
    data.update(status="finished", lifecycle_state="finished", active=False, is_finished=True,
                finished_by=actor, closed_by=actor, finished_at=stamp, closed_at=stamp)
    set_action(data, action)


def command_continue(root: Path, args: argparse.Namespace) -> dict:
    freshness, quality, data = prepare_transition(root, args, "continue")
    reasons = holds(quality)
    if data.get("source_id") != digest(quality) or data["status"] != "claimed":
        claim(args, data, quality)
        save(args.state, data)
    return dict(action="continue", state=data, freshness=freshness, holds=reasons)


def command_finish(root: Path, args: argparse.Namespace) -> dict:
    freshness, quality, data = prepare_transition(root, args, "finish")
    if data["status"] != "claimed":
        raise SystemExit("claim first")
    if not args.verified or not args.verified.strip():
        raise SystemExit("record actual manual validation with --verified")
    if holds(quality) and not (args.confirm_legacy and quality.get("schema_version", 1) == 1):
        raise SystemExit("resolve blockers and confirmation before closing")
    claim(args, data, quality)
    data["manual_verification"] = args.verified
    close(data, args.claimed_by, args.next_action or "sediment")
    save(args.state, data)
    return dict(action="finish", state=data, freshness=freshness)


def manage_local(root: Path, args: argparse.Namespace) -> dict:
    path = args.state
    if args.command == "init":
        if path.exists() or path.is_symlink():
            previous = load_current_work_state(root, path).data
            if not (args.replace_finished and previous.get("status") == "finished"
                    and state_key(previous) != args.work_id):
                raise SystemExit("state exists, refusing to overwrite it")
        manifest, errors = normalize_manifest(args.manifest)
        if errors or not any(manifest.values()):
            raise SystemExit("non-empty context manifest required")
        data = dict(schema_version=1, work_id=args.work_id, id=args.work_id, status="active",
                    stage=args.stage, owner=args.owner, context_manifest=manifest,
                    context_manifest_present=True, lifecycle_state="active", active=True)
        set_action(data, args.next_action)
        validate_live_state(data, "init")
    else:
        data = load_live(root, path)
        if args.claimed_by != (data.get("claimed_by") if data["status"] != "active" else data.get("owner")):
            raise SystemExit("only the current holder can update this state")
        if args.command == "recover":
            if not args.reviewed.strip():
                raise SystemExit("record a side effect review")
            if data["status"] not in {"failed", "executing", "interrupted"}:
                raise SystemExit("no failed or interrupted execution")
            data.update(status="claimed", recovery_review=args.reviewed)
        elif data["status"] in {"failed", "executing", "interrupted"}:
            raise SystemExit("review and recover first")
        elif args.command == "transfer":
            if data["status"] != "claimed" or not args.to.strip():
                raise SystemExit("transfer requires a claimed state and a recipient")
            data.update(claimed_by=args.to, claimed_at=now(), owner=args.to)
        else:
            if args.next_action:
                set_action(data, args.next_action)
            if args.manifest is not None:
                manifest, errors = normalize_manifest(args.manifest)
                if errors or not any(manifest.values()):
                    raise SystemExit("invalid context manifest")
                data["context_manifest"] = manifest
        data.pop("source_id", None)
        data["notes"] = list(data.get("notes") or []) + args.note
    if args.command != "transfer":
        fp = workspace(root)[1]
        data.update(evidence_version=VERSION, evidence_fingerprint=fp, current_fingerprint=fp)
    save(path, data)
    return dict(action=args.command, state=data)


def _contract_command(root: Path, command: str, timeout: int = 300) -> dict:
    """Run an explicitly reviewed command in the platform shell."""
    try:
        result = subprocess.run(command, cwd=root, shell=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return dict(command=command, returncode=None, output="timeout, check side effects", ok=False)
    except (ValueError, OSError) as exc:
        return dict(command=command, returncode=None, output=str(exc), ok=False)
    return dict(command=command, returncode=result.returncode,
                output=result.stdout[-4000:], ok=result.returncode == 0)


def approved_contract(args: argparse.Namespace, quality: dict, live: dict) -> dict:
    if holds(quality):
        raise SystemExit("blocked or pending confirmation, regenerate after review")
    if live["status"] != "claimed":
        raise SystemExit("claim first")
    if args.execution_contract is None:
        if args.approve != quality.get("snapshot_digest"):
            raise SystemExit("review inspect --section all and pass its digest with --approve")
        source = quality.get("execution_contract")
    else:
        source = args.execution_contract
    contract, errors = normalize_execution_contract(source)
    if errors or not contract["actions"] or not contract["validation"]:
        raise SystemExit("valid actions and independent validation required: " + ", ".join(errors))
    existing = live["execution_contract"]
    if args.execution_contract is None and existing["actions"] and existing != contract:
        raise SystemExit("conflicting contracts, explicitly provide the reviewed --execution-contract")
    if contract["retry"] and not args.retry_safe:
        raise SystemExit("confirm idempotent retry with --retry-safe")
    return contract


def command_execute(root: Path, args: argparse.Namespace) -> dict:
    _, quality, data = prepare_transition(root, args, "execute")
    contract = approved_contract(args, quality, data)
    for key in ("docs", "code"):
        for entry in data["context_manifest"][key]:
            path = (root / entry).resolve()
            if not path.is_relative_to(root.resolve()) or not path.exists():
                raise SystemExit(f"unavailable required {key} input: {entry}")
    claim(args, data, quality)
    result = dict(status="executing", attempts=[], rollback=[], warnings=[])
    data.update(status="executing", execution_contract=contract, execution_result=result)
    save(args.state, data)
    success = False
    uncertain = False
    try:
        for number in range(contract["retry"] + 1):
            attempt = dict(attempt=number + 1, actions=[], validation=[], ok=False)
            result["attempts"].append(attempt)
            ok = True
            for phase in ("actions", "validation"):
                for command in contract[phase]:
                    step = _contract_command(root, command)
                    attempt[phase].append(step)
                    if not step["ok"]:
                        uncertain = step["returncode"] is None
                        ok = False
                        break
                if not ok:
                    break
            attempt["ok"] = ok
            success = ok
            if success or uncertain:
                break
            save(args.state, data)
        if not success and not uncertain:
            for command in contract["rollback"]:
                step = _contract_command(root, command)
                result["rollback"].append(step)
                if not step["ok"]:
                    result["warnings"].append("rollback failed, inspect side effects")
                    break
        fp = workspace(root)[1]
        data.update(evidence_version=VERSION, evidence_fingerprint=fp, current_fingerprint=fp)
    except (OSError, ValueError, KeyboardInterrupt) as exc:
        result["warnings"].append(str(exc) or "interrupted")
        success, uncertain = False, True
    result["completed_at"] = now()
    if success:
        result["status"] = "succeeded"
        close(data, args.claimed_by, args.next_action or "sediment")
    else:
        data["status"] = result["status"] = "interrupted" if uncertain else "failed"
    save(args.state, data)
    return dict(action="execute", success=success, state=data, execution=result)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Inspect and transition local RelayStack work")
    parser.add_argument("--self-test", action="store_true")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--state", type=Path)
    output.add_argument("--personal-root", type=Path)
    subs = parser.add_subparsers(dest="command")
    preview = subs.add_parser("inspect", help="preview facts without changing state or running commands")
    preview.add_argument("snapshot", type=Path)
    preview.add_argument("--section", help="numbered evidence section or all")
    preview.add_argument("--changes-since", help="committed changes to declared docs and code")
    new = subs.add_parser("init", help="create an active item without overwriting an existing one")
    for key in ("work-id", "owner", "stage", "next-action"):
        new.add_argument("--" + key, required=True)
    new.add_argument("--manifest", type=json.loads, required=True)
    new.add_argument("--replace-finished", action="store_true", help="start a different item after closure")
    for action in ("continue", "finish", "execute", "transfer", "refresh", "recover"):
        sub = subs.add_parser(action)
        sub.add_argument("--note", action="append", default=[])
        local = action in ("transfer", "refresh", "recover")
        sub.add_argument("--claimed-by", required=local)
        if not local:
            sub.add_argument("snapshot", type=Path)
            sub.add_argument("--owner")
            sub.add_argument("--confirm-legacy", action="store_true")
        if action in ("finish", "execute", "refresh"):
            sub.add_argument("--next-action")
        if action == "finish":
            sub.add_argument("--verified", help="manual verification result")
        if action == "execute":
            sub.add_argument("--execution-contract", type=json.loads, help="explicit reviewed override")
            sub.add_argument("--approve", help="reviewed snapshot digest")
            sub.add_argument("--retry-safe", action="store_true")
        if action == "transfer":
            sub.add_argument("--to", required=True)
        if action == "refresh":
            sub.add_argument("--manifest", type=json.loads)
        if action == "recover":
            sub.add_argument("--reviewed", required=True, help="result of reviewing side effects")
    return parser


def self_test() -> None:
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as temp:
        sandbox = Path(temp)
        root = Path(temp) / "repo"
        root.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        (root / ".gitignore").write_text("/project/\n", encoding="utf-8")
        (root / "README.md").write_text("test readme\n", encoding="utf-8")
        (root / "docs" / "context").mkdir(parents=True)
        (root / "docs" / "context" / "allowed.md").write_text("allowed\n", encoding="utf-8")
        subprocess.run(["git", "config", "user.name", "RelayStack Test"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.email", "relaystack@example.com"], cwd=root, check=True)
        subprocess.run(["git", "add", ".gitignore", "README.md", "docs/context/allowed.md"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "initial"], cwd=root, check=True)
        fingerprint = legacy_fingerprint(root)
        write_current_work_state(
            root / "project" / "handoffs" / "current-work-state.md",
            {
                "schema_version": 1,
                "id": "state-a",
                "work_id": "state-a",
                "stage": "design",
                "owner": "owner",
                "next_action": "implement",
                "next_phase": "implement",
                "next_skill": "rs-feat-impl",
                "status": "active",
                "lifecycle_state": "active",
                "active": True,
                "is_finished": False,
                "claimed_by": "owner",
                "claimed_at": "2000-01-01 00:00:00",
                "finished_by": "未发现",
                "finished_at": "未发现",
                "closed_by": "未发现",
                "closed_at": "未发现",
                "updated_at": "2000-01-01 00:00:00",
                "evidence_fingerprint": fingerprint,
                "current_fingerprint": fingerprint,
                "linked_docs": ["docs/context/allowed.md"],
                "backlinks": ["docs/context/allowed.md"],
                "context_manifest": {
                    "docs": ["docs/context/allowed.md"],
                    "code": ["skills/rs-handoff/scripts/manage_work_state.py"],
                    "evidence": ["git status --short"],
                },
                "context_manifest_present": True,
                "notes": ["self-test state"],
                "warnings": [],
            },
        )
        snapshot = sandbox / "snapshot.md"
        snapshot.write_text(
            "\n".join(
                [
                    "# Handoff Snapshot: 测试",
                    "",
                    "## 0. 机器可读质量评分",
                    "```json",
                    json.dumps(
                        {
                            "task": "测试",
                            "manual_fields": {"goal": "goal", "stage": "design", "owner": "owner", "next_step": "next"},
                            "current_work_state": {
                                "present": True,
                                "work_id": "state-a",
                                "id": "state-a",
                                "stage": "design",
                                "owner": "owner",
                                "next_action": "implement",
                                "next_phase": "implement",
                                "next_skill": "rs-feat-impl",
                                "status": "active",
                                "lifecycle_state": "active",
                                "active": True,
                                "is_finished": False,
                                "claimed_by": "owner",
                                "claimed_at": "2000-01-01 00:00:00",
                                "finished_by": "未发现",
                                "finished_at": "未发现",
                                "closed_by": "未发现",
                                "closed_at": "未发现",
                                "evidence_fingerprint": fingerprint,
                                "current_fingerprint": fingerprint,
                                "linked_docs": ["docs/context/allowed.md"],
                                "context_manifest": {
                                    "docs": ["docs/context/allowed.md"],
                                    "code": ["skills/rs-handoff/scripts/manage_work_state.py"],
                                    "evidence": ["git status --short"],
                                },
                                "context_manifest_present": True,
                                "warnings": [],
                            },
                            "evidence_freshness": {
                                "fingerprint": fingerprint,
                            },
                        },
                        ensure_ascii=False,
                        indent=2,
                        sort_keys=True,
                    ),
                    "```",
                ]
            ),
            encoding="utf-8",
        )

        args = build_parser().parse_args(
            [
                "--state",
                str(root / "project" / "handoffs" / "current-work-state.md"),
                "continue", "--confirm-legacy",
                str(snapshot),
                "--claimed-by",
                "agent-a",
                "--note",
                "ready",
            ]
        )
        output = command_continue(root, args)
        state_path = root / "project" / "handoffs" / "current-work-state.md"
        text = state_path.read_text(encoding="utf-8")
        assert output["action"] == "continue"
        assert '"status": "claimed"' in text
        assert '"next_skill": "rs-feat-impl"' in text
        assert '"id": "state-a"' in text
        assert '"next_phase": "implement"' in text
        assert '"lifecycle_state": "active"' in text
        assert "agent-a" in text

        fresh_state_snapshot = sandbox / "fresh-state-snapshot.md"
        fresh_snapshot_text = "\n".join(
            [
                "# Handoff Snapshot: 缺失 manifest",
                "",
                "## 0. 机器可读质量评分",
                "```json",
                json.dumps(
                    {
                        "task": "测试",
                        "manual_fields": {"goal": "goal", "stage": "design", "owner": "owner", "next_step": "next"},
                        "current_work_state": {
                            "present": True,
                            "work_id": "state-a",
                            "id": "state-a",
                            "stage": "design",
                            "owner": "owner",
                            "next_action": "implement",
                            "next_phase": "implement",
                            "next_skill": "rs-feat-impl",
                            "status": "active",
                            "lifecycle_state": "active",
                            "active": True,
                            "claimed_by": "owner",
                            "claimed_at": "2000-01-01 00:00:00",
                            "evidence_fingerprint": fingerprint,
                            "current_fingerprint": fingerprint,
                            "linked_docs": ["docs/context/allowed.md"],
                            "context_manifest": {
                                "docs": [],
                                "code": [],
                                "evidence": [],
                            },
                            "context_manifest_present": False,
                            "warnings": [],
                        },
                        "evidence_freshness": {
                            "fingerprint": fingerprint,
                        },
                    },
                    ensure_ascii=False,
                    indent=2,
                    sort_keys=True,
                ),
                "```",
            ]
        )
        fresh_state_snapshot.write_text(fresh_snapshot_text, encoding="utf-8")
        no_manifest_args = build_parser().parse_args(
            [
                "--state",
                str(state_path),
                "continue", "--confirm-legacy",
                str(fresh_state_snapshot),
            ]
        )
        try:
            command_continue(root, no_manifest_args)
        except SystemExit as exc:
            assert "context manifest" in str(exc)
        else:
            raise AssertionError("expected missing manifest rejection")

        stale_snapshot = sandbox / "stale-snapshot.md"
        stale_snapshot.write_text(snapshot.read_text(encoding="utf-8"), encoding="utf-8")
        original_readme = (root / "README.md").read_text(encoding="utf-8")
        (root / "README.md").write_text("changed readme\n", encoding="utf-8")
        stale_args = build_parser().parse_args(
            [
                "--state",
                str(state_path),
                "continue", "--confirm-legacy",
                str(stale_snapshot), "--claimed-by", "agent-a",
            ]
        )
        try:
            command_continue(root, stale_args)
        except SystemExit as exc:
            assert "snapshot is stale" in str(exc) or "fingerprint mismatch" in str(exc)
        else:
            raise AssertionError("expected stale snapshot rejection")
        (root / "README.md").write_text(original_readme, encoding="utf-8")

        finish_args = build_parser().parse_args(
            [
                "--state",
                str(state_path),
                "finish", "--confirm-legacy", "--verified", "manual checks ok",
                str(snapshot),
                "--claimed-by",
                "agent-b",
                "--next-action",
                "sediment",
                "--note",
                "done",
            ]
        )
        try:
            command_finish(root, finish_args)
        except SystemExit as exc:
            assert "already claimed" in str(exc)
        else:
            raise AssertionError("foreign claim must not be closed")
        finish_args.claimed_by = "agent-a"
        finish_output = command_finish(root, finish_args)
        finished_text = state_path.read_text(encoding="utf-8")
        assert finish_output["action"] == "finish"
        assert '"status": "finished"' in finished_text
        assert '"next_action": "sediment"' in finished_text
        assert "agent-a" in finished_text
        assert '"lifecycle_state": "finished"' in finished_text
        assert '"closed_by": "agent-a"' in finished_text

        try:
            command_finish(root, finish_args)
        except SystemExit as exc:
            assert "已结束" in str(exc) or "cannot" in str(exc)
        else:
            raise AssertionError("expected finished state rejection")



def dispatch(root: Path, args: argparse.Namespace) -> dict:
    if args.command == "inspect":
        return inspect_snapshot(root, args.snapshot, args.section, args.changes_since)
    personal = root / (args.personal_root or ".")
    args.state = root / args.state if args.state else personal / DEFAULT_STATE_PATH
    path = args.state.resolve()
    if args.state.is_relative_to(root) and not path.is_relative_to(root.resolve()):
        raise SystemExit("state directory redirects outside this repository")
    if args.personal_root and personal.resolve() != root.resolve() and path.is_relative_to(root.resolve()):
        raise SystemExit("nested personal root is not supported")
    if path.is_relative_to(root.resolve()):
        ignored = subprocess.run(["git", "check-ignore", "-q", "--", str(path.parent)],
                                 cwd=root, capture_output=True)
        if ignored.returncode:
            raise SystemExit("state directory must be ignored by Git or outside this repository")
    if not args.state.is_absolute():
        raise SystemExit("state path must resolve against repository")
    if args.state.is_symlink():
        raise SystemExit("state path cannot be a symlink")
    args.state = path
    actions = {"continue": command_continue, "finish": command_finish, "execute": command_execute}
    # Non-blocking for competing writers, including recovery during an executing contract.
    with state_lock(path):
        return actions.get(args.command, manage_local)(root, args)


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.self_test:
            self_test()
            print("self-test ok")
            return 0
        if not args.command:
            parser.error("a subcommand is required")
        result = dispatch(git_root(Path.cwd()), args)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=None if args.command == "inspect" else 2, sort_keys=True))
    return 0 if result.get("success", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
