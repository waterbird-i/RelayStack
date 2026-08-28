---
name: rs-brainstorm
description: RelayStack discussion entry for unclear ideas. Triage to rs-feat-ff, rs-feat-design, or rs-roadmap with one optional personal record. Use when an idea is too fuzzy to design or build because goal, boundary, or success is unclear.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Brainstorm

## Personal Root Default

If `<personal-root>` is not provided, use the current project root: the Git
repository top-level when available, otherwise the current working directory.
Do not ask the user for a personal path. Keep personal records under the ignored
`/project/` tree.

Use this skill when the idea is not clear enough to design or build.

The goal is to clarify intent without polluting the team repository with raw
discussion. RelayStack follows AGE: team docs keep durable attractors; messy
thinking stays in `<personal-root>/project/features/` or
`<personal-root>/project/roadmaps/`. Personal brainstorm notes are optional and
non-authoritative; once the feature is clear, `rs-feat-design` writes the formal
team design under `docs/design/`.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Fuzzy proposal | Goal, boundary, or success condition is unclear | Reframe the request as the underlying problem before any design starts. |
| Competing directions | Several solutions look plausible and none is decided | Name the trade-offs and the unresolved terminology or contract questions. |
| Unclear size | It is unknown whether the work is one feature or several slices | Use the Triage table to pick `rs-feat-design` or `rs-roadmap`. |
| Cross-round thinking | The discussion must survive more than one turn | Keep at most one personal record under `project/features/{slug}.md`. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| Goal, behavior, success, and non-goals are already known | `rs-feat-design` |
| The slices and their dependency ordering are already visible | `rs-roadmap` |
| The change is tiny and needs no design phase | `rs-feat-ff` |
| Existing behavior is broken, incorrect, or risky | `rs-issue` |

## HARD-GATE（硬约束）

These constraints are mandatory; brainstorming stops when any of them fails.

- MUST reframe the proposal as the underlying problem before recommending a route.
- MUST route a broken existing behavior to `rs-issue` instead of brainstorming it.
- MUST NOT put brainstorm material anywhere except the single ignored personal
  record `<personal-root>/project/features/{slug}.md`, and MUST NOT write or
  update tracked team docs under `docs/` from this skill.
- MUST NOT start implementation from this skill.
- MUST NOT force a clear request through brainstorming.

## Triage

| Case | Signal | Route |
|---|---|---|
| Clear enough | goal, behavior, success, and non-goals are known | `rs-feat-design` |
| Small feature, still fuzzy | one feature can hold it, but solution or boundary is unclear | optionally write a personal brainstorm note, then create the formal team design with `rs-feat-design` |
| Large work, decomposition ready | multiple slices or modules are already visible | `rs-roadmap` |
| Large work, still fuzzy | broad idea needs grilling before decomposition | personal brainstorm note, then `rs-roadmap` |

## Workflow（工作流程）

```text
┌──────────────────────────────┐   broken existing behavior
│ 1-2. Read docs/context/ and  ├──────────────► rs-issue
│      reframe the problem     │
└───────────────┬──────────────┘
                ▼
┌──────────────────────────────┐   goal and boundary are clear
│ 3. Name the goal, success,   ├──────────────► rs-feat-design
│    non-goals, open questions │
└───────────────┬──────────────┘
                ▼
┌──────────────────────────────┐   still too fuzzy to classify
│ 4. Triage the case           ├──────────────► 5. one personal record
│    against the Triage table  │                 project/features/{slug}.md
└──────┬────────────────┬──────┘
       │ one feature    │ many slices
       ▼                ▼
 ┌────────────────┐  ┌────────────────┐
 │ rs-feat-design │  │ rs-roadmap     │
 └────────────────┘  └────────────────┘
   6. team docs are never written from this skill
```

1. Read `docs/context/` and only directly related owner docs needed to
   understand the proposal.
2. Reframe the user's proposal as the underlying problem.
3. Identify goal, success condition, non-goals, scope, and unresolved
   terminology or contract questions.
4. Decide the triage case:
   - one coherent feature with a clear boundary -> `rs-feat-design`;
   - multiple independently deliverable slices or dependency ordering ->
     `rs-roadmap`;
   - still too ambiguous to classify -> keep the discussion in the single
     personal feature record.
5. Keep discussion evidence in at most one
   `<personal-root>/project/features/{slug}.md` record only when cross-round
   memory is useful. Do not create one for a one-turn clarification.
6. Do not update team docs from brainstorming. A later write-capable stage
   assesses whether stable documentation is needed.

## Usage Example（使用示例）

Input:

> We should probably do something about how skills get published. It feels messy
> today, but I cannot say what the actual change is.

Output:

> Reframed problem: publishing has no single verified path, so every release
> rediscovers the steps. Goal: one repeatable publish path. Success: a new
> contributor publishes without asking. Non-goals: changing the platform API.
> Open question: does one path cover both first publish and update? Two
> independently deliverable slices are already visible, so this routes to
> `rs-roadmap`. Discussion kept in `project/features/skill-publish.md`; no team
> doc written.

Typical misuse to avoid:

> ✗ "The goal, behavior, and non-goals are agreed, but let's brainstorm it
> anyway." Forcing a clear request through brainstorming only delays it; route
> straight to `rs-feat-design`, or to `rs-feat-ff` when the change is tiny.
>
> ✗ Leaving the discussion draft in `docs/design/` so the team can follow along.
> Team docs hold approved durable facts only; raw thinking stays in the single
> personal record.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Wrong skill | The request is broken existing behavior, not an unclear idea | Stop and route to `rs-issue`. |
| Already clear | Goal, behavior, success, and non-goals are already known | Skip brainstorming and route to `rs-feat-design`, or `rs-feat-ff` for a tiny change. |
| Missing project context | `docs/context/` or its adoption contract is absent | Report the gap and route to `rs-onboard` before relying on team docs. |
| Record write failure | `<personal-root>/project/features/` cannot be written | Return the clarified framing in the response and report that nothing was persisted. |
| Path not ignored | `project/` exists but Git does not ignore it | Stop before writing and route to `rs-onboard` to fix the ignore rule. |
| Still unclassifiable | The discussion ends without a clear boundary or size | Keep it in the single personal record and name the open question instead of routing. |

## Rules

- Keep brainstorm material only in the single ignored personal record
  `<personal-root>/project/features/{slug}.md`, never in tracked team docs.
- The personal record is non-authoritative and cannot replace
  `docs/design/{slug}.md`.
- Do not start implementation from this skill.
- Do not force a clear request through brainstorming.
- If the idea is a broken existing behavior, route to `rs-issue`.

Present the clarified idea and routing advice in the form most useful to the
conversation. Mention evidence, unresolved questions, personal notes, or the
next skill only when relevant; do not follow a fixed response template.
