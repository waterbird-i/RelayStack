---
name: rs-feat-design
description: Create one approved team-owned feature design under docs/design/ when the approval gate requires it.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Feat Design

## Personal Root Default

If `<personal-root>` is not provided, use the current project root: the Git
repository top-level when available, otherwise the current working directory.
Do not ask the user for a personal path. Keep personal records under the ignored
`/project/` tree.

Use this skill after a feature is clear enough to design.

A request passes the design gate when its goal, success condition, one-feature
boundary, and non-goals are clear enough to approve behavior and contracts. If
they remain unclear, route to `rs-brainstorm`. If multiple independently
deliverable slices or dependency ordering are visible, route to `rs-roadmap`.
Tiny, clear, low-risk work with no new terminology and no cross-module contract
change routes to `rs-feat-ff` instead.

Do not equate invoking this skill with a design requirement. If the approval
gate does not pass, stop before writing and route to `rs-feat-ff` (or back to
`rs-feat` for clarification).

The formal design that is reviewed, approved, and used to drive implementation
is exactly one team owner doc at `docs/design/{slug}.md`, or the existing project
naming convention within `docs/design/`. Personal feature records under
`<personal-root>/project/features/` are optional process notes only. They may
contain working evidence, but must not be the authoritative design or the sole
implementation input.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Design gate passes | Goal, success condition, one-feature boundary, and non-goals are clear enough to approve behavior and contracts | Draft or update the one team design at `docs/design/{slug}.md`. |
| Contract decision | The feature changes an API, permission, data, or cross-module contract | Design the contract explicitly instead of leaving it inside implementation notes. |
| New terminology | The feature introduces terminology the team docs do not define yet | Settle the terminology in the design and link the owning requirement. |
| Existing design conflict | A design for the same slug already exists with different content | Update that one design in place; never fork a second design file. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| Goal, boundary, or non-goals are still unclear | `rs-brainstorm` |
| Tiny, clear, low-risk work with no new terminology or contract change | `rs-feat-ff` |
| Multiple independently deliverable slices or dependency ordering are visible | `rs-roadmap` |
| A reusable user-observable capability contract is missing | `rs-req` |

## Inputs（参数说明）

Read only directly related source material:

- `docs/context/`
- the matching `current-work-state` backlinks and `context_manifest`, when
  present
- related `docs/requirements/`, `docs/architecture/`, or `docs/backlog/`
- the directly relevant existing team design under `docs/design/`
- the single optional personal feature record
  `<personal-root>/project/features/{slug}.md`

Do not read unrelated owner directories merely because they exist.

## Workflow（工作流程）

```text
┌────────────────────────┐   unclear   ┌───────────────┐
│ 1. Confirm scope /     ├────────────►│ rs-brainstorm │
│    non-goals           │             └───────────────┘
└───────────┬────────────┘
            │  many slices ─────────────────► rs-roadmap
            │  capability contract missing ─► rs-req
            ▼
┌────────────────────────┐
│ 2. Link requirements / │  link owners, never copy them
│    architecture        │
└───────────┬────────────┘
            ▼
┌────────────────────────┐
│ 3. Draft one design at │
│    docs/design/{slug}  │
└───────────┬────────────┘
            ▼
┌────────────────────────┐  not approved
│ 4. Approval gate       ├───────────────► stay in design; do not implement
└───────────┬────────────┘
            │ approved
            ▼
┌────────────────────────┐
│ 5. rs-feat-impl        │
└────────────────────────┘
```

1. Confirm one feature scope and explicit non-goals.
2. If a reusable, long-lived, user-observable capability contract is missing,
   stop and route explicitly to `rs-req`; do not create a requirements document
   as a side effect.
3. Link existing requirements for goals and acceptance criteria, and link
   existing architecture docs for technical constraints and impact. Do not copy
   either owner into the design.
4. Draft or update the one formal design in `docs/design/{slug}.md`, following
   the directory's existing naming convention when one exists.
5. Cover current behavior, target behavior, user flow, contracts, affected
   modules, rollout, acceptance criteria, risks, and verification.
6. Get the team design approved before routing to `rs-feat-impl`.
7. Do not update requirements or architecture from this skill. Record possible
   post-implementation facts as candidates for `rs-feat-accept`.
8. Keep any working evidence in the single personal feature record and label
   it non-authoritative.
9. Keep the design change traceable: state inside the design what request or
   evidence path motivated it, link the requirements and architecture owner docs
   it depends on, and leave the Git history of `docs/design/{slug}.md` as the
   approval trail.

## Communication

After the approval gate passes, communicate the approved design path and any
useful personal record or documentation impact in whatever form fits the work.
The design document remains the authoritative artifact, but the response has
no required title, field set, ordering, or placeholder values.

## Design Shape

```markdown
# Feature: {name}

## Context
## Goal
## Non-Goals
## Current Behavior
## Proposed Behavior
## User Flow
## Contracts
## Affected Areas
## Acceptance Criteria
## Rollout
## Risks
## Verification
```

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Gate not passed | Goal, success condition, boundary, or non-goals are still unclear | Stop before writing and route to `rs-brainstorm`, `rs-feat-ff`, or back to `rs-feat`. |
| Missing capability contract | No reusable user-observable requirement exists | Stop and route to `rs-req`; do not create a requirements doc as a side effect. |
| Design already exists | `docs/design/{slug}.md` is present with conflicting content | Report the conflict and update in place following the directory's naming convention; never fork a second design file. |
| Write failure | `docs/design/` cannot be created or written | Report the exact path and stop; do not fall back to `project/features/` for the formal design. |
| Multiple slices | Independently deliverable slices or dependency ordering appear | Stop and route to `rs-roadmap` before writing feature-level design. |
| Unreadable input | A linked requirements or architecture doc cannot be read | Report the gap and leave the dependent design section explicitly open rather than guessing. |

## Guardrails

- Do not place the formal or approved design in personal `project/features/`.
- Do not use a personal checklist or note as the sole implementation input.
- Do not implement from this skill.
- Do not hide contract changes inside implementation notes.
- Do not update requirements or architecture from this skill.
- If the work requires multiple independently deliverable slices, route to
  `rs-roadmap` before writing feature-level design.
