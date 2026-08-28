---
name: rs-issue
description: Route a RelayStack issue to the smallest safe diagnostic or fix path without implementing or writing owner docs. Use when existing behavior is broken, incorrect, or risky and the next diagnostic or fix step is undecided.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Issue

## Personal Root Default

If `<personal-root>` is not provided, use the current project root: the Git
repository top-level when available, otherwise the current working directory.
Do not ask the user for a personal path. Keep personal records under the ignored
`/project/` tree.

Use this skill when existing behavior is broken, incorrect, or risky.

Issue work may leave two kinds of memory when they are explicitly useful:

- personal process memory in `<personal-root>/project/issues/`
- durable team truth in the attractor docs

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Broken behavior | Existing behavior is broken, incorrect, or risky and the next diagnostic or fix step is undecided | Establish the expected behavior, collect the cheapest local evidence, then route to exactly one downstream skill. |
| Missing contract | Requirements, design, and code do not establish the expected user-observable behavior | Stop routing and send the contract gap to `rs-req` instead of guessing. |
| Cross-round issue | Another owner must continue, or evidence must survive more than one turn | Keep at most one personal record under `<personal-root>/project/issues/{slug}.md`. |
| Undecided entry point | Reporting, diagnosis, and fixing all look plausible as the next step | Pick the cheapest path the evidence supports and ask at most one clarifying question. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The problem is a new capability request | `rs-feat` |
| The user explicitly asks for structured reproduction evidence | `rs-issue-report` |
| Root cause and fix direction are already confirmed | `rs-issue-fix` |

## HARD-GATE（硬约束）

These constraints are mandatory; stop routing when any of them would be broken.

- MUST establish the expected behavior from requirements, design, or code before
  routing to a fix, or route to `rs-req` when it cannot be established.
- MUST NOT start more than one downstream path.
- MUST NOT implement the fix or edit code from this skill.
- MUST NOT update team owner docs from this routing skill.
- MUST NOT keep more than one process record for the same issue.

## Workflow（工作流程）

```text
┌──────────────────────────┐
│ 1. Read docs/context/ &  │
│    related owner docs    │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐  contract missing
│ 2. Define expected       ├───────────────────► rs-req
│    behavior              │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ 3. Reproduce or inspect  │  cheapest local evidence
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ 4. Route on the evidence │
└────────────┬─────────────┘
             ├── evidence must be structured ──► rs-issue-report
             ├── root cause unclear or risky ──► rs-issue-analyze
             ├── root cause and fix confirmed ─► rs-issue-fix
             └── another owner must continue ──► rs-handoff
```

1. Read `docs/context/`, current-work-state when relevant, its backlinks and
   context manifest, and only directly related owner docs.
2. Define the expected behavior from requirements, design, or current code. If
   the reusable user-observable contract is missing, route explicitly to
   `rs-req` instead of guessing.
3. Reproduce or inspect the failure with the cheapest local evidence available.
4. Route by the user's need and the evidence available:
   - structured reproduction evidence is requested or needed for handoff ->
     `rs-issue-report`;
   - root cause is unclear, risky, or has multiple candidates ->
     `rs-issue-analyze`;
   - root cause and fix direction are confirmed -> `rs-issue-fix`;
   - another owner must continue -> `rs-handoff`.
5. Do not implement or update team docs from this routing skill.

## Routes

| Current state | Route |
|---|---|
| structured reproduction evidence is needed | `rs-issue-report` |
| root cause is unclear or risky | `rs-issue-analyze` |
| root cause and fix are confirmed | `rs-issue-fix` |
| fix is complete and needs handoff | `rs-handoff` |
| problem is actually a new capability | `rs-feat` |

## Shared Issue Record Contract

For an issue that explicitly needs a persistent process record, use at most one
file:

```text
<personal-root>/project/issues/{slug}.md
```

Append only the sections that are useful, in this order: `Report`, `Analysis`,
`Fix`, `Verification`. New issue process records should start with the shared
personal record header: use the file stem as `id`, and use `backlinks` for
related reports, analyses, fix notes, handoff snapshots, or owner docs.

Read `references/issue-record.md` for the full subsection layout before creating
or extending a record file.

The record is personal, ignored, and non-authoritative. Do not create separate
report, analysis, or fix files for the same issue, and do not mass-migrate old
records.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Record write failure | `<personal-root>/project/issues/{slug}.md` cannot be created or updated | Return the route and evidence in the response, report that nothing was persisted, and never fall back to a team doc path. |
| Path not ignored | `project/` exists but Git does not ignore it | Stop before writing and report it; route to `rs-onboard` to fix the ignore rule. |
| Missing expected behavior | Requirements, design, and code do not establish the contract | Stop routing and hand off to `rs-req` instead of guessing the intended behavior. |
| Not reproducible | The failure cannot be reproduced or inspected locally | Report what was tried and route to `rs-issue-analyze` rather than assuming a cause. |
| Ambiguous route | Two routes are equally reasonable | Ask exactly one clarifying question; do not start both paths. |
| Wrong skill | The request is a new capability, not a defect | Stop and route to `rs-feat`. |

## Rules

- Create at most one issue process record under
  `<personal-root>/project/issues/{slug}.md` only when the user requests a
  record, another owner must continue, or cross-round evidence is genuinely
  useful. A one-turn issue defaults to no record.
- Do not treat `project/issues/` records as team-maintained docs.
- Do not update team docs from this routing skill; the confirmed fix assesses
  any documentation impact.
- Do not hide a behavior or architecture change only in the private notes.
- Do not broaden the fix into a new feature. Open a feature path instead.
- If the fix changes a reusable user-observable capability contract, route the
  requirements update through `rs-req`.
- If the fix changes an implemented stable boundary, route the architecture
  update through `rs-arch`.
- Do not update attractor docs with guesses. Only write stable facts.
- Keep validation scoped. Do not run full TypeScript checks unless the user asks.

Present the route in whatever form best fits the issue. Make the evidence,
confidence, missing facts, and next step clear when they matter; do not use a
fixed heading, field list, or order.
