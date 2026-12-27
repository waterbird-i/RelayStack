---
name: rs-finish-work
description: Close a RelayStack current work state after a fresh handoff snapshot and leave the next step as handoff or sediment. Use when the active work item is complete and its live state should be closed now.
metadata:
  version: "0.3.0"
  updated: 2026-12-27
---

# RS Finish Work

Use this skill when the active work item is complete and the live state should
be closed.

This is a thin terminal step over
`project/handoffs/current-work-state.md`. It does not archive the repository,
create a task platform, or rewrite personal notes into team truth.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Work complete | The active work item is done and a fresh snapshot still matches its live state | Run the state manager `finish` and record the closing owner. |
| Terminal next action | The closed item should point at handoff or knowledge sediment | Set `next_action`, which defaults to `sediment`. |
| Automatic execution used | A persisted `execution_result` records success | Treat it as the validation record; a successful execution already finished the state, so do not close it again. |
| Durable fact surfaced | Closing revealed a fact that belongs in team documentation | Report it and route it to its owner skill instead of promoting it from handoff. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The snapshot is missing or stale | `rs-handoff` |
| The work item is still in progress and must be claimed | `rs-continue` |
| A persisted `execution_result` records failure | retry through `rs-continue`; the state stays active |
| The live state is already finished | stop; a new live item comes from `rs-handoff` |

## Inputs（参数说明）

| Input | Required | Notes |
|---|---|---|
| fresh handoff snapshot path | required | Must still match the live state `id` / `work_id`; regenerate through `rs-handoff` if stale. |
| active `project/handoffs/current-work-state.md` | required | Must be active and carry a non-empty `context_manifest`. |
| closing claimant | required | Provide the current `--claimed-by` and the actual `--verified` result. |
| next action | optional | Defaults to `sediment`. |

## Workflow（工作流程）

```text
┌────────────────────────────┐   stale or work_id differs
│ 1. Verify the snapshot     ├──────────────► rs-handoff regenerates it
│    freshness and work_id   │
└──────────────┬─────────────┘
               ▼
┌────────────────────────────┐   finished or empty manifest
│ 2. Require an active state ├──────────────► stop, never close twice
│    with a context manifest │
└──────────────┬─────────────┘
               ▼
┌────────────────────────────┐   state manager exits non-zero
│ 3. Run the state manager   ├──────────────► leave the state untouched
│    finish command          │
└──────────────┬─────────────┘
               ▼
┌────────────────────────────┐   execution_result failed
│ 4-6. Record finished_by /  ├──────────────► keep the state active
│      finished_at, check    │
│      execution_result      │
└──────────────┬─────────────┘
               ▼
┌────────────────────────────┐   a durable fact changed
│ 7. Report the closed state ├──────────────► route to its owner skill
│    and final next_action   │
└────────────────────────────┘
```

1. Verify the snapshot is fresh and still matches the live state `id` /
   `work_id`.
2. Confirm the live state is active and carries a non-empty `context_manifest`.
3. Confirm that the current claimant completed validation and no holds
   remain. After reviewed edits refresh the live state and generate a new
   snapshot. For a failed attempt review its effects and use `recover` before
   a fresh handoff. Close manually with the real validation outcome.

```bash
python3 <relaystack-plugin>/skills/rs-handoff/scripts/manage_work_state.py \
  --state project/handoffs/current-work-state.md \
  finish \
  <snapshot.md> \
  --claimed-by "<actor>" --verified "<observed validation result>" --next-action sediment
```

4. Record `finished_by` and `finished_at` in the live state.
5. Leave the next step for handoff or knowledge sediment only if stable facts
   changed.
6. When automatic execution was used, treat persisted `execution_result` as
   the validation record; a failed execution must remain active for retry.
7. Communicate the closed state path, final next action, and unresolved durable
   facts in the form most useful for completion. Do not use a fixed response
   template; route remaining durable facts to their explicit owner skill
   instead of promoting them from handoff.

The closed state carries the fields that make up the report: `status: finished`,
`finished_by` / `finished_at` mirrored as `closed_by` / `closed_at`, the final
`next_action` with its derived `next_skill`, the `evidence_fingerprint` the
snapshot was verified against, and any persisted `execution_result`. Report
those together with unresolved durable facts, and do not invent state fields the
manager did not write.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Missing snapshot | No handoff snapshot is available for the live state | Stop and regenerate the snapshot through `rs-handoff` before closing. |
| Stale or mismatched snapshot | The snapshot is stale, or its `work_id` does not match the live state | Stop and regenerate the snapshot through `rs-handoff` before closing. |
| State manager failure | `manage_work_state.py` exits non-zero | Leave the state exactly as it is and report the message; never hand-edit `current-work-state.md` to force closure. |
| Terminal or empty state | The live state is already finished or has no context manifest | Report that and stop instead of closing it a second time. |
| Failed execution record | A persisted `execution_result` records failure | Keep the state active for retry and report the failing attempt rather than declaring the work complete. |
| Leftover durable fact | Closing surfaces a fact that belongs in a team owner doc | Report it and route to its explicit owner skill instead of promoting it from handoff. |

## Guardrails

- Do not finish from a stale snapshot.
- Do not finish a finished current-work-state again.
- Do not close a state whose `work_id` does not match the live state.
- Do not turn the live state into a history log or team journal.
