---
name: rs-arch
description: Maintain RelayStack architecture attractor docs under docs/architecture/. Use when an implemented module boundary, data flow, or integration contract must be backfilled, updated, or checked against code.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Arch

Use this skill to maintain `docs/architecture/`.

Architecture docs describe the current technical structure, module boundaries,
data flow, and stable integration contracts after they are real in the
implementation. They do not describe future plans or merely suspected impact.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Backfill | An implemented module or system area has no architecture doc | Document its current responsibility, key modules, data flow, and contracts. |
| Update | Code changed a real module boundary, data flow, or integration contract | Refresh the affected doc with current facts only. |
| Check | Docs, design, and code may have drifted apart | Compare them and report inconsistencies with file references and suggested fixes. |
| Planned change | The request describes a structure that is not implemented yet | Stop and route to `rs-roadmap`. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The structure is planned, not real | `rs-roadmap` |
| The fact is a user-observable capability contract | `rs-req` |
| The fact is approval-worthy feature behavior | `rs-feat-design` |
| Code itself must change | `rs-feat-impl` |

## Modes（核心能力）

- `backfill`: document an existing module or system area.
- `update`: refresh architecture after code changed.
- `check`: compare docs, design, and code for consistency.

## Workflow（工作流程）

```text
┌──────────────────────────────┐
│ 1. Read context / doc /      │
│    design / source files     │
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐  structure not real yet
│ 2. Lock one target + mode    ├───────────────────────► rs-roadmap
└──────────────┬───────────────┘
               ▼
        ┌──────┴───────┐
        │  which mode? │
        └──┬────────┬──┘
  backfill │        │ check
    update │        ▼
           │    ┌──────────────────────────────┐
           │    │ 4. Report drift: file refs   │
           │    │    + suggested fixes         │
           │    └──────────────────────────────┘
           ▼
┌──────────────────────────────┐
│ 3. Write current facts into  │
│    docs/architecture/        │
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐
│ 5. Record change trail:      │
│    evidence + linked owner   │
└──────────────────────────────┘
```

1. Read `docs/context/`, the directly related architecture doc when it exists,
   linked design sections, and the real source files for the target area.
2. Lock one target and one mode.
3. For backfill/update, write current facts only.
4. For check, report inconsistencies with file references and suggested fixes.
5. Leave a change trail in the doc itself: the update date, the source paths or
   commit the claims rest on, and the linked requirement or design owner, so a
   later reader can audit what changed and on what evidence.
6. Route planned architecture changes to `rs-roadmap`.

## Suggested Shape

```markdown
# Architecture Area

## Current Responsibility

## Key Modules

## Data Flow

## Contracts

## Boundaries

## Verification
```

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Missing adoption contract | `docs/context/` or its adoption contract is missing | Stop and route to `rs-onboard` before writing any architecture doc. |
| Unverifiable claim | The target structure cannot be confirmed against real source files | Do not document it; route to `rs-explore` to gather evidence first. |
| Doc write failure | `docs/architecture/` cannot be created or written | Return the intended content in the response and report that nothing was persisted. |
| Future state request | The target structure is planned rather than implemented | Stop and route to `rs-roadmap`; current-state docs must not carry target state. |
| Wrong owner | The fact is a capability contract or approval-worthy feature behavior | Route to `rs-req` or `rs-feat-design` and link to it instead of copying. |
| Scope too large | The request implies a broad multi-area rewrite in one pass | Narrow to one target area and report the remaining areas as follow-ups. |

## Rules

- Current state only. Future target state belongs in `rs-roadmap`.
- Anchor important claims to code or existing docs.
- Do not change code from this skill.
- Do not create broad architecture rewrites in one pass.
- Do not copy capability goals or feature behavior; link to their canonical
  requirements or design owner.
- Use this explicit route after implementation when a real boundary, data flow,
  or integration contract changed; touching code alone is not an architecture
  trigger.

Communicate the architecture update or consistency findings in the form most
useful for the request. Include the affected owner path and evidence when
relevant, without a fixed response template.
