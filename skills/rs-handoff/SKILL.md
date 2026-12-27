---
name: rs-handoff
description: Generate a personal RelayStack handoff snapshot from current workspace evidence. Use when another person or agent must take over and needs verifiable local evidence plus the active current-work-state.
metadata:
  version: "0.4.0"
  updated: 2026-12-27
---

# RS Handoff

## Personal Root Default

If neither `<personal-root>` nor an explicit external output directory is
provided, use the current project root: the Git repository top-level when
available, otherwise the current working directory. Do not ask the user for a
personal path. Write personal records under the ignored `/project/` tree; those
records are not team project documentation and must not be committed.

Use this skill to turn the current workspace state into a verifiable personal
handoff snapshot. It must contain real local evidence another owner can use.
Handoff snapshots are personal transfer artifacts, not team project docs or a
second process record.

`rs-handoff` also owns the lightweight live `current-work-state` protocol for a
single active work item. That state lives at
`<personal-root>/project/handoffs/current-work-state.md` and records:

- `id` / `work_id`
- `stage`
- `owner`
- `next_action`
- `evidence_fingerprint`
- `backlinks` / `linked_docs`
- `context_manifest` split into `docs` / `code` / `evidence`
- optional claim metadata such as `claimed_by` and `claimed_at`

The state must already be active and carry a non-empty context manifest before
`rs-continue` or `rs-finish-work` can consume it; a finished state is terminal
until a new live item is created.

A snapshot may still be generated without creating or updating live state. In
that case it remains a read-only transfer artifact; report the snapshot path
without claiming a live-state update.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Owner change | Another person or agent must take over the work in progress | Generate a snapshot from real workspace evidence and report its path. |
| Live state needed | A single active work item needs `stage`, `owner`, `next_action`, and a context manifest recorded | Use `init` or `refresh` in the state manager, then regenerate the snapshot. |
| Stage transition | The next owner is ready to claim or close the item | Check freshness first, then run the state manager `continue` or `finish`. |
| Read-only checkpoint | Current evidence should be captured without touching live state | Produce the snapshot only and report that no live-state update was claimed. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| A fresh snapshot exists and its active state must be claimed | `rs-continue` |
| The work item is complete and its live state must be closed | `rs-finish-work` |
| A durable fact should become team documentation | the owner skill for that doc |
| The repository has no `docs/context/` adoption contract yet | `rs-onboard` |

## Inputs（参数说明）

| Input | Required | Notes |
|---|---|---|
| repository root | required | The generator must run from the target repository root. |
| manual fields: task, goal, stage, owner, next action, validation | required | Ask for any that cannot be inferred safely; never invent them. |
| manual fields: blockers, risks | optional | Mark unknown rather than guessing. |
| live `current-work-state` file | optional | When present, its `next_action`, `backlinks`, and `context_manifest` select the docs to read. |
| `--context-doc` paths | optional | Repeatable, for related owner docs not yet listed in the live state. |
| `--agent-record` paths | optional | Repeatable, one per available agent record. |
| `--personal-root` / `--output-dir` | optional | Defaults to the current project root's ignored `/project/handoffs/`. |

## Workflow（工作流程）

```text
┌────────────────────────────┐
│ 1. Collect the manual      │
│    handoff fields          │
└──────────────┬─────────────┘
               ▼
┌────────────────────────────┐   no docs/context/ contract
│ 2. Read docs/context/ and  ├──────────────► rs-onboard
│    the live manifest       │
└──────────────┬─────────────┘
               ▼
┌────────────────────────────┐   generator exits non-zero
│ 3-4. Run the generator     ├──────────────► stop: no snapshot yet
│      from the repo root    │
└──────────────┬─────────────┘
               ▼
┌────────────────────────────┐   stale or work_id differs
│ 5. Check freshness before  ├──────────────► regenerate the snapshot
│    any state transition    │
└──────────────┬─────────────┘
               ▼
┌────────────────────────────┐  next owner    ┌───────────────────────────┐
│ 6-7. Verify the evidence   ├───────────────►│ continue ► rs-continue    │
│      and context manifest  │                │ finish   ► rs-finish-work │
└──────────────┬─────────────┘                └───────────────────────────┘
               │ no takeover
               ▼
┌────────────────────────────┐
│ 8. Report the snapshot     │
│    path and any unknowns   │
└────────────────────────────┘
```

1. Collect the manual handoff fields from the conversation.
2. Read `docs/context/` first. When a live `current-work-state` exists, use its
   `next_action`, `next_skill`, `backlinks`, and `context_manifest` to select
   only the related docs, code, and evidence for this handoff.
3. Ask only for missing facts that cannot be inferred safely.
4. Run the generator from the target repository root.
5. If the next owner is taking over, check freshness first, then use the lightweight state manager to `continue` or `finish` the live state.
6. Pass each available agent record with `--agent-record`.
7. Read the generated snapshot and verify concrete evidence, the context manifest, and next actions.
8. Report the snapshot path and remaining unknowns in the form most useful to
   the next owner.

The written artifacts are the only audit trail of a handoff: the snapshot under
`<personal-root>/project/handoffs/` records the manual fields, its
machine-readable quality block, and the `context_manifest` paths it was built
from, while `current-work-state.md` records `evidence_fingerprint`, `backlinks`
to the owner docs this round relied on, and each transition's `claimed_by` /
`claimed_at` or `finished_by` / `finished_at`. Do not keep handoff history
anywhere else.

## Command

A read-only snapshot needs no live state. Standalone generation retains
the v1 Git summary unless you supply `--v2`. Initializing or refreshing an
item enables v2 evidence and decision fields for it. For a new work item run
`manage_work_state.py init --work-id <id> --stage <phase> --owner <actor> --next-action <phase> --manifest <JSON>`.
Use a nonempty manifest with lists of docs, code or evidence. Keep required
input files distinct from planned new output paths. Pass the same personal
root to both commands. The holder should use `refresh --claimed-by <actor>`
after reviewing local changes, then generate a fresh snapshot.
Omitted blocker and confirmation fields mean unknown. Include both flags
in the example below only after checking that neither is outstanding.
Use `inspect <snapshot.md>` for a preview and `--section all` for details.


插件安装后，请使用当前已安装 RelayStack 插件目录下的脚本；下面的
`<relaystack-plugin>` 表示插件安装目录，不是当前业务仓库：

```bash
python3 <relaystack-plugin>/skills/rs-handoff/scripts/generate_snapshot.py \
  --task "RelayStack MVP" \
  --goal "Generate one useful handoff snapshot" \
  --stage "MVP implementation" \
  --owner "current agent" \
  --blocker 未发现 --needs-confirmation 未发现 \
  --next-step "Give the snapshot to the next owner" \
  --validation "Read the snapshot and answer the handoff questions"
```

```bash
python3 <relaystack-plugin>/skills/rs-handoff/scripts/manage_work_state.py \
  --state project/handoffs/current-work-state.md \
  continue \
  <snapshot.md> --claimed-by "<actor>"

python3 <relaystack-plugin>/skills/rs-handoff/scripts/manage_work_state.py \
  --state project/handoffs/current-work-state.md \
  finish \
  <snapshot.md> \
  --claimed-by "<actor>" --verified "<observed validation result>" --next-action sediment
```

`--personal-root` writes to `<personal-root>/project/handoffs`. It may equal the
repository root only when `/project/` is ignored by Git; other repository-local
personal roots are rejected. For compatibility, `--output-dir` may name an
explicit external directory. Relative `--output-dir` values are resolved from
the repository root and rejected because they remain inside it. When neither
output option is supplied, the command defaults to the current project root and
writes under its ignored `/project/handoffs/` directory.

## Snapshot Contract

The snapshot reads `docs/context/` and only the owner-doc paths named by the
current work state's manifest, backlinks, or the current work item's slug. The
five categories (`docs/context/`, `docs/backlog/`, `docs/requirements/`,
`docs/design/`, and `docs/architecture/`) are an allowlist for those selected
paths, not a default scan. Its docs source does not include `handoff/**`.

The snapshot also carries the current work state's `context_manifest` so the
next owner can read only the docs, code, and evidence that this round needs.
When a live state exists, its `id` should reuse the canonical slug or file stem,
its `backlinks` should point at the stable related docs or records, and the live
state must stay active for consume to proceed.

Communicate the snapshot path, evidence quality, current-state impact, and any
unknowns in the form best suited to the transfer. Do not use a fixed response
template.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Plugin not located | The installed plugin directory cannot be located | Stop and report it. Never substitute a business-repository-relative path for the plugin script path. |
| Generator failure | `generate_snapshot.py` exits non-zero | Report its message and the rejected output target; there is no snapshot to hand over until it succeeds. |
| Refused output target | The target resolves inside the repository, or `/project/` is not ignored by Git | Fix the path or stop; never write a snapshot into team documentation. |
| Refused state transition | `manage_work_state.py` refuses `continue`, `finish`, or `execute` because the snapshot is stale, the `work_id` differs, the state is finished, or the context manifest is empty | Report that verdict and regenerate the snapshot instead of hand-editing `current-work-state.md`. |
| Missing manual field | A required manual field cannot be inferred safely | Ask for it or mark it unknown in the snapshot; do not invent evidence, validation, or conclusions. |
| Missing agent record | An `--agent-record` path does not exist | Mark it unknown in the snapshot; do not invent agent conclusions. |

## Guardrails

- When the repository root is the personal root, write only under the ignored
  `project/handoffs/` directory and never commit it.
- Do not use `--output-dir` to write snapshots into the repository.
- Do not describe `project/handoffs/` as a team project directory.
- Do not move or delete legacy repo-local handoff files unless explicitly asked.
- Do not invent completed work, validation, blockers, risks, or agent conclusions.
- Do not turn `current-work-state` into a task platform or team journal.
- Do not create a second persistent workflow-state or navigation artifact.
- Do not include secrets, tokens, credentials, or private keys.
- Do not replace local Git evidence with chat memory.
