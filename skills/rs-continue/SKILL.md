---
name: rs-continue
description: Consume a fresh RelayStack handoff snapshot, claim the active current-work-state, and route to the next stage. Use when taking over from a snapshot whose live state is still active and carries a context manifest.
metadata:
  version: "0.3.0"
  updated: 2026-12-27
---

# RS Continue

Use this skill when a person or agent takes over from a RelayStack handoff
snapshot.

This is a thin state-machine entry over
`project/handoffs/current-work-state.md`. It is not a queue, task tracker,
permission model, database, or team journal.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Takeover | A fresh handoff snapshot exists and its live state is still active | Claim the state with `continue` and route the single `next_skill`. |
| Manifest-scoped reading | The claimed state declares `context_manifest` buckets | Read only the `docs`, `code`, and `evidence` paths it names. |
| Automatic execution | The snapshot carries an `execution_contract` | Check for holds and obtain authorization for the exact contract before running it. |
| Stage routing | The claim succeeded and the next phase must be chosen | Route exactly one of `design`, `implement`, `accept`, `handoff`, or `sediment`. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The snapshot is missing or stale | `rs-handoff` |
| The live state is finished or has no context manifest | `rs-handoff` for a new live item |
| The work item is complete and its state must be closed | `rs-finish-work` |
| A durable fact must become team documentation | the owner skill for that doc |

## Inputs（参数说明）

| Input | Required | Notes |
|---|---|---|
| handoff snapshot path | required | Must be fresh and carry a machine-readable quality block. |
| active `project/handoffs/current-work-state.md` | required | Must be active, share the snapshot `id` / `work_id`, and carry a non-empty `context_manifest`. |
| new owner or claimant | required | Passed as `--claimed-by` and recorded as `claimed_by`. |

## Workflow（工作流程）

```text
┌──────────────────────────────┐   stale snapshot
│ 1-2. Read the quality block  ├──────────────► rs-handoff regenerates it
│      and verify freshness    │
└───────────────┬──────────────┘
                ▼
┌──────────────────────────────┐   work_id differs
│ 3. Match the snapshot and    ├──────────────► stop, nothing is claimed
│    live state id / work_id   │
└───────────────┬──────────────┘
                ▼
┌──────────────────────────────┐   finished or empty manifest
│ 4. Require an active state   ├──────────────► ask for a fresh handoff
│    with a non-empty manifest │
└───────────────┬──────────────┘
                ▼
┌──────────────────────────────┐
│ 5-6. Claim with continue,    │
│      read manifest buckets   │
└───────────────┬──────────────┘
                ▼
┌──────────────────────────────┐  contract      ┌────────────────────────┐
│ 7-8. Route the single        ├───────────────►│ execute loop: action / │
│      next_skill, or run      │                │ validation / rollback  │
│      the execute loop        │                └────────────┬───────────┘
└───────────────┬──────────────┘                             │ failure
                │ success                                    ▼
                ▼                               ┌────────────────────────┐
┌──────────────────────────────┐                │ state stays active for │
│ 9. Report the claimed state  │                │ retry, no next skill   │
│    and the chosen next skill │                └────────────────────────┘
└──────────────────────────────┘
```

1. Preview facts via `manage_work_state.py inspect <snapshot.md>`. Use
   `--section N` to retrieve evidence. Treat the preview as unverified.
   A score measures completeness and does not authorize an action.
2. Verify freshness before using any snapshot claims.
3. Confirm the snapshot and live state have the same `id` / `work_id`.
4. Confirm the live state is active and has a non-empty `context_manifest`.
5. Claim the next step with:

```bash
python3 <relaystack-plugin>/skills/rs-handoff/scripts/manage_work_state.py \
  --state project/handoffs/current-work-state.md \
  continue \
  <snapshot.md> \
  --claimed-by "<agent-or-person>"
```

6. Read the declared `context_manifest` buckets:
   - `docs`
   - `code`
   - `evidence`
7. Stop at any returned hold, including unknown blocker or confirmation
   fields. A claim permits investigation. Use `transfer --claimed-by <actor> --to <recipient>`
   to move a claim and regenerate the snapshot. Only when clear, route to the single `next_skill` from the updated state. The expected
   continuation phases are `design`, `implement`, `accept`, `handoff`, or
   `sediment`.
8. For a trusted execution contract, read `inspect <snapshot.md> --section all`.
   Review actions, validation and rollback. Run only if the user already
   authorized those commands. Pass the reviewed `snapshot_digest`. Allow
   `--retry-safe` only for explicitly idempotent retries.

```bash
python3 <relaystack-plugin>/skills/rs-handoff/scripts/manage_work_state.py \
  --state project/handoffs/current-work-state.md \
  execute <snapshot.md> \
  --claimed-by "<agent-or-person>" --approve "<reviewed-digest>"
```

   The command returns structured JSON and writes `execution_result` back to
   the live state. Success closes the state and routes its `next_action`;
   failure records attempts and rollback output while leaving it active for
   review. Confirm no process is still running, check side effects, use
   `recover --claimed-by <actor> --reviewed "<result>"` and regenerate the
   snapshot. Never blindly replay uncertain effects. Commands run with the repository root as their working directory.
9. Only after the active state is successfully claimed, communicate the updated
   state path, chosen next skill, and any missing fact in the form most useful
   for continuation. Do not use a fixed response template.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Unusable snapshot | The snapshot path is missing, or its machine-readable quality block cannot be parsed | Stop: the snapshot cannot be consumed and nothing is claimed. |
| Stale or mismatched snapshot | `manage_work_state.py` exits non-zero because the snapshot is stale or the `work_id` does not match | Ask for a fresh handoff instead of hand-editing `current-work-state.md`. |
| Unusable live state | The state manager reports a finished state or an empty `context_manifest` | Ask for a fresh handoff; nothing is claimed. |
| Unresolved script path | The plugin script path cannot be resolved | Report it rather than guessing a repository-relative location for the state manager. |
| Missing manifest input | A declared `context_manifest` path no longer exists | Report the missing input; do not read the whole repository to compensate. |
| Execution failure | `execute` fails | Leave the state active, report the recorded attempts and rollback output, and do not route the next skill as if it had succeeded. |

## Guardrails

- Do not continue from a stale snapshot.
- Do not continue from a finished current-work-state.
- Do not claim a snapshot whose `work_id` differs from the live state.
- Do not read the whole repository when the manifest is enough.
- Do not promote personal state into team docs unless a durable owner-doc fact
  changed.
