---
name: rs-issue-analyze
description: Optionally diagnose an unclear or risky RelayStack issue and propose a fix without requiring a report record. Use when the root cause is unclear, risky, or has multiple candidates and code must be traced before any edit.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Issue Analyze

## Personal Root Default

If `<personal-root>` is not provided, use the current project root: the Git
repository top-level when available, otherwise the current working directory.
Do not ask the user for a personal path. Keep personal records under the ignored
`/project/` tree.

Use this optional helper when the root cause is unclear, risky, or has multiple
candidates. It can start from the user's description, current code evidence, or
an existing issue record; a report section is not required.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Unclear root cause | The failure has no obvious cause, or several candidates compete | Trace the real code path and name the cause only with file references. |
| Risky blast radius | The suspected fix sits in shared code | Assess blast radius and regression risk before proposing any option. |
| Existing issue record | A record already holds report evidence for this slug | Read it, then append the `Analysis` section back to the same record. |
| Options requested | The user wants alternatives before any edit | Offer 2-3 fix options, recommend one, and wait for confirmation. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| Root cause and fix direction are already confirmed | `rs-issue-fix` |
| Expected behavior is not established anywhere | `rs-req` |
| The request is a new capability, not a defect | `rs-feat` |
| Only reproduction evidence needs structuring | `rs-issue-report` |

## Workflow（工作流程）

```text
┌────────────────────────┐   context missing
│ 1. Read docs/context/  ├──────────────────► diagnose from code only
│    and related owners  │
└───────────┬────────────┘
            ▼
┌────────────────────────┐   none exists
│ 2. Read issue record   ├──────────────────► start from the description
└───────────┬────────────┘
            ▼
┌────────────────────────┐   contract missing
│ 3. Trace the code path ├──────────────────► rs-req
└───────────┬────────────┘
            ▼
┌────────────────────────┐   no code evidence
│ 4. Name the root cause ├──────────────────► report the dead end, name none
└───────────┬────────────┘
            ▼
┌────────────────────────┐
│ 5. Blast radius, then  │  2-3 options, one recommendation
│    fix options         │
└───────────┬────────────┘
            ▼
┌────────────────────────┐
│ 6. Append Analysis to  │  existing or explicitly requested record only
│    the issue record    │
└───────────┬────────────┘
            ▼
   wait for confirmation ──────────────────► rs-issue-fix
```

1. Read `docs/context/`, current-work-state when relevant, its backlinks and
   context manifest, and only related requirements, design, or architecture
   sections needed to establish expected behavior and blast radius.
2. Read an existing issue record when one is available; do not require one.
3. Trace the real code path.
4. Identify the root cause with file references.
5. Assess blast radius and regression risk.
6. Offer 2-3 fix options and recommend one.
7. Append the analysis only to an existing or explicitly requested
   `<personal-root>/project/issues/{slug}.md` record.
8. Wait for user confirmation before editing.

Communicate the diagnosis, evidence, alternatives, recommendation, and
remaining uncertainty in the form most useful for the issue. If analysis is
persisted, append the useful facts to the existing issue record without
requiring a fixed response template.

Keep a persisted analysis traceable: state where the diagnosis came from, the
file and line references it rests on, the issue record path it was appended to,
and any owner doc it links to, so a later reader can retrace the evidence
without repeating the investigation.

## Usage Example（使用示例）

An illustrative exchange.

Input:

> The retry wrapper sometimes fires the request twice. I do not know why yet,
> and nothing should be edited before we agree on the fix.

Output:

> Diagnosis: the retry handler is registered twice — once by the transport
> factory and once by the request builder, so a single failure schedules two
> retries. Evidence: both registration sites, quoted with file and line, plus
> the reproduction in the existing `project/issues/{slug}.md` record.
> Blast radius: every caller of the shared transport. Options: (1) register only
> in the factory, (2) make registration idempotent, (3) guard in the builder.
> Recommendation: option 1, smallest and closest to the root cause.
> Remaining uncertainty: whether any caller depends on the builder registration.
> Analysis appended to the existing record; no code changed. Confirm to proceed
> with `rs-issue-fix`.

Typical misuse to avoid:

> ✗ "It is probably a race condition in the retry logic; let me just add a lock."
> — no code was traced, no candidate was ruled out, and the fix starts before
> confirmation. Trace the real path and cite file references first, or report the
> dead end instead of naming a cause.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Missing context | `docs/context/` or a linked owner doc is absent or unreadable | Report the gap and diagnose from code evidence only; do not infer team conventions. |
| Issue record absent | No `project/issues/{slug}.md` exists | Proceed from the user's description and current code; do not create a record just to run this helper. |
| Append failure | The existing issue record cannot be updated | Return the diagnosis in the response and report that nothing was persisted. |
| Code path untraceable | The failure path cannot be reached from source | Report the dead end and the candidates ruled out; do not name a root cause without evidence. |
| Missing expected behavior | Requirements, design, and code do not establish the contract | Stop and route to `rs-req` instead of asserting intended behavior. |
| Edit requested early | A fix is asked for before confirmation | Stop and route to `rs-issue-fix`; never change code from this skill. |

## Rules

- Do not guess root cause without reading code.
- Do not change code from this skill.
- Do not create a separate analysis file for an existing issue record.
- Do not create a personal record merely because diagnosis was performed.
- If expected behavior is missing, route to `rs-req`.
