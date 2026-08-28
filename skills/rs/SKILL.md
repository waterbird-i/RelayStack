---
name: rs
description: RelayStack root router. Use when the user asks which rs-* skill to use, wants the system overview, or gives an open-ended request.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS

`rs` is the RelayStack root entry. It explains the system and routes open-ended
requests to the most appropriate `rs-*` skill or set of plausible next steps.

It does not implement work. It only routes.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Open-ended request | The user describes work without naming a skill | Run the quick scan and hand off to the smallest viable `rs-*` skill. |
| Route unclear | The user asks which `rs-*` skill applies | Match the intent against the routing table and name one route, or the genuine alternatives. |
| System overview | The user wants to understand the storage contract and skill layout | Explain the owner categories and personal records without writing files. |
| Unadopted repository | `docs/context/` or its adoption contract is missing | Report the missing contract and route to `rs-onboard`. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The needed skill is already known | Invoke that `rs-*` skill directly |
| The change should be made in this same turn | Invoke the owning `rs-*` skill directly; `rs` only routes |
| A focused code question needs investigation | `rs-explore` |
| An active work state should be resumed | `rs-continue` |

## Workflow（工作流程）

```text
┌────────────────────────┐  docs/context/ missing  ┌──────────────┐
│ 1. Quick Scan          ├────────────────────────►│ rs-onboard   │
│    root, context, live │                         └──────────────┘
│    state, ignore rule  │  live work state active ┌──────────────┐
└───────────┬────────────┴────────────────────────►│ rs-continue  │
            ▼                                      └──────────────┘
┌────────────────────────┐  more than one fits
│ 2. Match intent in the ├────────────────► name the genuine alternatives
│    Routing Table       │
└───────────┬────────────┘
            ▼
┌────────────────────────┐
│ 3. Hand off to the     ├──► rs-feat / rs-issue / rs-req / rs-arch
│    smallest viable     │    rs-roadmap / rs-explore / rs-learn / ...
│    rs-* skill          │
└───────────┬────────────┘
            ▼
┌────────────────────────┐
│ 4. Report route and    │  no file is written from this entry
│    evidence            │
└────────────────────────┘
```

1. Run the `Quick Scan` checks below to gather the cheapest evidence available:
   repository root, `docs/context/`, an applicable live work state, and whether
   Git ignores `project/`.
2. Match the user's request against the `Routing Table` intents, using the
   `Storage Contract` to see which owner or personal path the work would touch.
3. Hand off to the smallest viable `rs-*` skill, or name the plausible
   alternatives when more than one route genuinely fits.
4. Report the routing decision, the evidence behind it, and any missing fact,
   without creating files or implementing work from this entry.

## Storage Contract

- Team-maintained, committable project docs use only five owner categories:
  `docs/context/`, `docs/backlog/`, `docs/requirements/`, `docs/design/`, and
  `docs/architecture/`. Only `docs/context/` is mandatory at adoption time;
  other owner directories are created on demand.
- Roadmap bodies, Feature process notes, Issue records, raw Knowledge, and
  Handoff Snapshots are personal records under
  `<personal-root>/project/{roadmaps,features,issues,knowledge,handoffs}/`.
- `<personal-root>` defaults to the current project root: use the Git repository
  top-level when available, otherwise use the current working directory. Do not
  ask the user to choose it.
- Before writing personal records, ensure `/project/` is ignored by Git. These
  records remain personal and must not be committed.
- `docs/backlog/` may hold team-visible priorities and next steps, but not the
  roadmap body. A formal feature design belongs in `docs/design/` only when the
  work has an approval-worthy behavior, state, permission, migration,
  terminology, or cross-module contract decision.
- When stable knowledge adds durable team truth, promote it into the applicable
  team doc categories; keep raw exploration and experience in personal
  `project/knowledge/`.
- Invoking a skill does not by itself require a `docs/` update. After evidence
  is available, update zero, one, or multiple owners only for distinct durable
  facts, and never touch every owner directory merely to show that documentation
  was considered.
- A documentation-specific skill such as `rs-req`, `rs-arch`, `rs-guide`, or
  `rs-libdoc` still produces the document explicitly requested by the user.

## Quick Scan

Before routing:

1. Verify the repository root and the existence of the relevant path.
2. Read `docs/context/` first.
3. When `project/handoffs/current-work-state.md` exists and applies to the
   request, read it next and follow only its `backlinks` and
   `context_manifest` paths after checking freshness.
4. Read only slug-matched or directly related requirements, backlog, design, or
   architecture docs needed for the selected route.
5. Check whether `project/` exists and whether Git ignores it before any
   personal record is written. An ignored `project/` is personal process
   memory; a tracked or unignored one is legacy or misconfigured process memory.
6. If `docs/context/` or its adoption contract is missing, route to
   `rs-onboard`. A missing optional owner directory is not a failure.
7. Do not read every attractor directory by default. Expand reads only when a
   related contract, dependency, or acceptance fact is missing.
8. Read the user's request and pick one skill from the routing table.

## System Overview

RelayStack keeps team repositories small by converging on durable attractor
docs, while personal project notes hold heavy process memory.

```text
team repo
├── docs/context/       mandatory project-wide context
├── docs/backlog/       optional team priorities and next actions
├── docs/requirements/  optional capability constraints
├── docs/design/        optional approved feature behavior
└── docs/architecture/  optional current technical structure

personal project notes
└── project/
    ├── roadmaps/
    ├── features/
    ├── issues/
    ├── knowledge/
    └── handoffs/
```

`project/handoffs/current-work-state.md` may hold one lightweight active work
state with `id` / `work_id`, `stage`, `owner`, `next_action`, an evidence
fingerprint, `backlinks` / linked docs, and a docs/code/evidence context
manifest. `rs-continue` and `rs-finish-work` are concepts over this shared
state: continue checks freshness, verifies the active manifest, and claims the
next step; finish closes the state and routes remaining work to handoff or
knowledge sediment. They are not a task platform or separate team journal.

## Routing Table

| User intent | Route |
|---|---|
| Not sure which skill to use / wants overview | `rs` |
| Repository has not adopted attractor docs | `rs-onboard` |
| Idea is fuzzy / needs discussion | `rs-brainstorm` |
| Add a new capability | `rs-feat` |
| Design a clear feature | `rs-feat-design` |
| Implement an approved feature design | `rs-feat-impl` |
| Accept a completed feature and assess documentation impact | `rs-feat-accept` |
| Tiny clear feature, direct implementation | `rs-feat-ff` |
| Existing behavior is broken | `rs-issue` |
| Record structured reproduction evidence when explicitly needed | `rs-issue-report` |
| Diagnose an unclear or risky issue | `rs-issue-analyze` |
| Apply a confirmed issue fix | `rs-issue-fix` |
| Generate a handoff snapshot | `rs-handoff` |
| Continue from an active handoff snapshot | `rs-continue` |
| Finish an active work state | `rs-finish-work` |
| Draft or update capability requirements | `rs-req` |
| Backfill, update, or check architecture docs | `rs-arch` |
| Large work that needs decomposition | `rs-roadmap` |
| Capture a reusable lesson | `rs-learn` |
| Capture a reusable recipe or pattern | `rs-trick` |
| Record a settled decision | `rs-decide` |
| Explore code to answer a focused question | `rs-explore` |
| Write task-oriented guide docs | `rs-guide` |
| Write public API/reference docs | `rs-libdoc` |

If two routes both seem plausible, explain the alternatives or ask one short
question instead of guessing.

## Response Style

RelayStack does not prescribe a response template. Organize each response around
the user's request and the evidence available. Mention routing, verification,
documentation impact, unresolved facts, or next steps only when they are useful.
Do not add empty sections or placeholder fields for consistency.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Missing adoption contract | The repository root cannot be resolved, or `docs/context/` and its adoption contract are missing | Route to `rs-onboard` instead of guessing the project contract. A missing optional owner directory is not a failure. |
| Nonexistent path | A path named by the request or by a work state does not exist | Say so and route on the evidence that does exist; never invent an owner doc. |
| Personal tree not ignored | `project/` exists but Git does not ignore it | Report the misconfiguration and do not route personal-record writes into it. |
| Stale work state | `project/handoffs/current-work-state.md` is stale, unreadable, or unrelated to the request | Ignore its claims and report that rather than following a stale manifest. |
| Ambiguous route | Routing stays ambiguous after the quick scan | Ask one short question; do not start the work from this entry to resolve the ambiguity. |

## Rules

- Prefer one clear next skill when the evidence supports it. When several routes
  are genuinely plausible, explain the alternatives instead of forcing one.
- Do not create files from this root entry.
- Do not implement code or update team owner docs from this root entry.
- Do not route feature work into `rs-issue`, or issue work into `rs-feat`.
- If a request is too large for one feature, route to `rs-roadmap`.
- If the user asks only for an audit or judgment, do not route to a writer that
  creates files until the user confirms.
