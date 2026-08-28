---
name: rs-issue-fix
description: Apply a confirmed issue fix, verify it, and assess documentation impact. Use when the root cause and fix direction are already confirmed and the narrowest change can be made now.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Issue Fix

## Personal Root Default

If `<personal-root>` is not provided, use the current project root: the Git
repository top-level when available, otherwise the current working directory.
Do not ask the user for a personal path. Keep personal records under the ignored
`/project/` tree.

Use this skill when the root cause and fix direction are confirmed.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Confirmed fix | Root cause and fix direction are already agreed | Make the narrowest root-cause change and verify the original reproduction. |
| Verification pending | A change exists but reproduction and regressions are unchecked | Re-run the reproduction, then scoped regression checks for the impact area. |
| Documentation impact | The verified fix changed a durable team fact | Update only the minimal owner paths and link across owners instead of copying. |
| Cross-round record | An issue record already exists, or one is explicitly requested | Append `Fix` and `Verification` sections to that single record. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| Root cause is unclear | `rs-issue-analyze` |
| Expected behavior is missing | `rs-req` |
| The problem is actually a new capability gap | `rs-feat` |

## Workflow（工作流程）

```text
┌──────────────────────────┐
│ 1. Read report, analysis │
│    and docs/context/     │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐  root cause turns out unclear
│ 2. Narrowest root-cause  ├──────────────────────────► rs-issue-analyze
│    fix                   │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐  still failing
│ 3. Re-run reproduction   ├──────────────────────────► back to step 2
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ 4. Scoped regression     │  impact area only
│    checks                │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ 5. Assess doc impact     │
└────────────┬─────────────┘
             ├── task-local fix ───────► no team doc
             ├── capability contract ──► docs/requirements/
             ├── approved behavior ────► docs/design/
             ├── stable boundary ──────► docs/architecture/
             ├── coordination need ────► docs/backlog/
             └── project-wide rule ────► docs/context/
```

1. Read the issue report and analysis when available.
2. Read `docs/context/`, current-work-state when relevant, its backlinks and
   context manifest, then only the owner docs directly affected by the fix.
3. Make the narrowest root-cause fix.
4. Verify the original reproduction no longer fails.
5. Run scoped regression checks for the impact area.
6. Append Fix and Verification sections only to an existing or explicitly
   requested single `<personal-root>/project/issues/{slug}.md` record. A
   one-turn fix normally creates no process record.
7. After verification, assess documentation impact:
   - task-local fix -> no team doc;
   - changed a reusable user-observable capability contract ->
     `docs/requirements/`;
   - corrected an existing approved feature behavior or state -> `docs/design/`;
   - exposed a stable implemented technical boundary or contract ->
     `docs/architecture/`;
   - created an ongoing team coordination need -> `docs/backlog/`;
   - changed a project-wide rule or verification contract -> `docs/context/`.
   Update only the minimal owner paths and link across owners instead of copying
   the same fact.

## Communication

Describe the fix and verification in the form most useful for the issue.
Mention changed files, documentation impact, remaining risks, or a next skill
when relevant, without a fixed heading, field list, or order.

## Usage Example（使用示例）

An illustrative exchange.

Input:

> Confirmed: the duplicate retry comes from the request builder registering the
> handler a second time. Apply the fix.

Output:

> Removed the duplicate registration in the request builder; the transport
> factory stays the only registration site. Reproduction re-run: a single
> failure now schedules one retry. Scoped regression checks: the transport and
> retry suites pass; nothing else was touched. Documentation impact: none — the
> user-observable contract did not change, so no owner doc was updated.
> Appended `Fix` and `Verification` to the existing
> `project/issues/{slug}.md` record. Remaining risk: callers that relied on the
> builder registration would now register none, which the transport suite covers.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Reproduction still fails | The original reproduction still fails after the change | Keep the change narrow, report what was tried, and route back to `rs-issue-analyze`. |
| Regression check fails | A scoped check in the impact area breaks | Fix the root cause in production code; never adjust the check to pass. |
| Record append failure | The single `<personal-root>/project/issues/{slug}.md` record cannot be updated | Report the fix and verification in the response and state that nothing was persisted. |
| Path not ignored | `project/` exists but Git does not ignore it | Stop before writing the record and route to `rs-onboard` to fix the ignore rule. |
| Ambiguous doc owner | No single owner category holds the durable fact | Update no doc, report the candidate owners, and ask which one should own it. |
| New capability gap | The fix would add a capability instead of restoring behavior | Stop and route the gap to `rs-feat`. |

## Rules

- Do not include unrelated cleanup.
- Do not update docs solely because this skill ran.
- Do not create separate report, analysis, or fix files for one issue.
- Do not introduce a new abstraction unless it is required to fix the root cause.
- If the fix reveals a new capability gap, route that gap to `rs-feat`.
