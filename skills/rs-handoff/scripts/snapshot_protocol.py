"""Shared, repo-independent snapshot reader and workspace checks for installed skills."""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
from pathlib import Path

from work_state_lib import MISSING, digest, normalize_manifest, phase_candidates, recommended_skill

QUALITY_HEADING = "## 0. 机器可读质量评分"
FENCE = "```"
VERSION = 2


def workspace(root: Path) -> tuple[str, str]:
    """Capture HEAD, staged objects and dirty bytes without loading file bodies into RAM."""
    result = subprocess.run(
        ["git", "--no-optional-locks", "status", "--porcelain=v2", "--branch", "-z",
         "--no-renames", "--untracked-files=all", "--ignore-submodules=none"],
        cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if result.returncode:
        raise ValueError("Git evidence unavailable")
    h = hashlib.sha256()
    branch = MISSING
    for entry in result.stdout.split(b"\0"):
        if not entry or entry.startswith((b"# branch.upstream ", b"# branch.ab ", b"# stash ")):
            continue
        h.update(entry + b"\0")
        if entry.startswith(b"# branch.head "):
            branch = entry[14:].decode("utf-8", "replace")
        if entry.startswith(b"# "):
            continue
        if entry.startswith(b"? "):
            name = entry[2:]
        elif entry.startswith(b"1 "):
            parts = entry.split(b" ", 8)
            if parts[2].startswith(b"S") and parts[2] != b"S...":
                raise ValueError("Dirty submodule requires separate review")
            if parts[1][1:] in (b".", b"D"):
                continue
            name = parts[-1]
        else:
            raise ValueError("Unmerged or unsupported Git status")
        path = root / os.fsdecode(name)
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            content = hashlib.sha256(os.fsencode(os.readlink(path)))
        elif stat.S_ISREG(info.st_mode):
            content = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(65536), b""):
                    content.update(chunk)
        elif stat.S_ISDIR(info.st_mode) and entry.startswith(b"1 "):
            continue  # submodule checkout is represented by the S... flag
        else:
            raise ValueError(f"Unsupported workspace entry: {path}")
        h.update(content.digest())
    return branch, h.hexdigest()


def legacy_digest(branch: str, status: str, stat: str, names: str) -> str:
    return hashlib.sha256("\n".join((branch, status, stat, names)).encode()).hexdigest()


def legacy_fingerprint(root: Path, exclude: Path | None = None) -> str:
    """Read the original, weaker format for old snapshots only."""
    fields = []
    for args in (["branch", "--show-current"], ["status", "--short"],
                 ["diff", "--stat"], ["diff", "--name-only"]):
        result = subprocess.run(["git", *args], cwd=root, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE)
        if result.returncode:
            raise ValueError("Git evidence unavailable")
        value = result.stdout.strip()
        if exclude and exclude.is_relative_to(root):
            path = exclude.relative_to(root).as_posix()
            value = "\n".join(line for line in value.splitlines() if line != f"?? {path}")
        fields.append(value or MISSING)
    return legacy_digest(*fields)


def seal(quality: dict, body: str) -> str:
    # Detect inconsistent machine and human views. This is NOT authentication.
    fields = {k: v for k, v in quality.items() if k != "snapshot_digest"}
    return digest([fields, body.replace("\r\n", "\n").replace("\r", "\n")])


def read_snapshot(snapshot: Path, *, header_only: bool = False) -> tuple[dict, str]:
    with snapshot.open(encoding="utf-8") as stream:
        for line in stream:
            if line.rstrip() == QUALITY_HEADING:
                break
        else:
            raise ValueError("missing machine-readable quality block")
        if stream.readline().strip() != FENCE + "json":
            raise ValueError("missing JSON fence")
        lines = []
        for line in stream:
            if line.strip() == FENCE:
                break
            lines.append(line)
        else:
            raise ValueError("unterminated quality block")
        quality = json.loads("".join(lines))
        if not isinstance(quality, dict):
            raise ValueError("quality block must be an object")
        body = "" if header_only else stream.read()
    if type(quality.get("schema_version", 1)) is not int or quality.get("schema_version", 1) not in (1, VERSION):
        raise ValueError("unknown snapshot version")
    if not header_only and quality.get("schema_version") == VERSION:
        if quality.get("snapshot_digest") != seal(quality, body):
            raise ValueError("snapshot fields or body changed, regenerate snapshot")
    return quality, body


def quality_block(snapshot: Path) -> dict:
    return read_snapshot(snapshot)[0]


def check(root: Path, snapshot: Path, quality: dict | None = None) -> dict:
    payload = dict(snapshot=str(snapshot), status="malformed_snapshot", fresh=False,
                   snapshot_fingerprint=None, current_fingerprint=None,
                   current_work_state_present=False, context_manifest_present=False)
    try:
        if quality is None:
            quality = quality_block(snapshot)
    except FileNotFoundError:
        return dict(payload, status="missing_snapshot", reason="snapshot file not found")
    except OSError as exc:
        return dict(payload, status="unreadable_snapshot", reason=str(exc))
    except ValueError as exc:
        return dict(payload, reason=str(exc))
    state = quality.get("current_work_state")
    if isinstance(state, dict):
        manifest, errors = normalize_manifest(state.get("context_manifest"))
        payload.update(current_work_state_present=state.get("present") is True,
                       context_manifest_present=not errors and any(manifest.values()))
    freshness = quality.get("evidence_freshness", {})
    if not isinstance(freshness, dict):
        return dict(payload, status="missing_freshness", reason="missing evidence_freshness object")
    expected = freshness.get("fingerprint")
    if not expected or expected == MISSING:
        return dict(payload, status="missing_fingerprint", reason="missing evidence_freshness.fingerprint")
    payload["snapshot_fingerprint"] = expected
    try:
        if quality.get("schema_version") == VERSION:
            current = workspace(root)[1]
        else:
            current = legacy_fingerprint(root, snapshot.resolve())
    except (OSError, ValueError) as exc:
        return dict(payload, status="unavailable", reason=str(exc))
    if current != expected:
        return dict(payload, status="stale", reason="fingerprint mismatch", current_fingerprint=current)
    return dict(payload, status="fresh", fresh=True, reason="matching fingerprint", current_fingerprint=current)


def holds(quality: dict) -> list[str]:
    """Reasons to withhold action. Claiming for investigation is still allowed."""
    fields = quality.get("manual_fields", {})
    if not isinstance(fields, dict):
        raise ValueError("invalid manual_fields")
    reasons = [name for name in ("blocker", "needs_confirmation") if fields.get(name) != MISSING]
    state = quality.get("current_work_state")
    if isinstance(state, dict) and state.get("present") is True:
        action = state.get("next_action")
        if (len(phase_candidates(action)) > 1
                or state.get("next_skill") != recommended_skill(action, state.get("stage"))):
            reasons.append("ambiguous_route")
    return reasons


def inspect_snapshot(root: Path, snapshot: Path, section: str | None, since: str | None) -> dict:
    """A cheap preview grants no permissions. Transitions always check the full snapshot."""
    q, body = read_snapshot(snapshot, header_only=section is None)
    state = q.get("current_work_state") or {}
    if not isinstance(state, dict):
        raise ValueError("invalid current_work_state")
    keys = ("present", "fresh", "fresh_reason", "work_id", "revision", "owner",
            "claimed_by", "stage", "status", "next_action",
            "next_skill", "context_manifest", "issues")
    view = {
        "task": q.get("task"), "schema_version": q.get("schema_version", 1),
        "preview_only": True, "snapshot_digest": q.get("snapshot_digest"),
        "holds": holds(q), "facts": q.get("manual_fields", {}),
        "state": {k: state[k] for k in keys if k in state},
        "execution_contract": q.get("execution_contract"),
    }
    if section is not None:
        if section == "all":
            view["body"] = body
        else:
            match = re.search(rf"^## {re.escape(section)}\. .*?(?=^## \d+\. |\Z)", body, re.M | re.S)
            if not match:
                raise ValueError("section unavailable, use --section all")
            view["body"] = match.group().rstrip()
    if since:
        manifest, errors = normalize_manifest(state.get("context_manifest"))
        paths = manifest["code"] + manifest["docs"]
        if errors or not paths or any(not Path(p).parts or Path(p).anchor or ".." in Path(p).parts for p in paths):
            raise ValueError("scoped comparison requires repository-relative manifest paths")
        rev = subprocess.run(["git", "rev-parse", "--verify", "--end-of-options", since + "^{commit}"],
                             cwd=root, capture_output=True, text=True)
        if rev.returncode:
            raise ValueError("unknown base commit")
        result = subprocess.run(["git", "--literal-pathspecs", "diff", "--no-renames", "--name-only",
                                 "-z", rev.stdout.strip(), "HEAD", "--", *paths], cwd=root,
                                capture_output=True)
        if result.returncode:
            raise ValueError("scoped Git comparison failed")
        view["committed_changes_in_manifest"] = [
            os.fsdecode(path) for path in result.stdout.split(b"\0") if path
        ]
    return view
