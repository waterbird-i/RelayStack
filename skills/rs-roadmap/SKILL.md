---
name: rs-roadmap
description: Plan RelayStack work that is too large for one feature, keeping roadmap prose personal and docs/backlog team-facing. Use when a goal needs multiple independently deliverable slices or explicit dependency ordering.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Roadmap

## Personal Root Default

If `<personal-root>` is not provided, use the current project root: the Git
repository top-level when available, otherwise the current working directory.
Do not ask the user for a personal path. Keep personal records under the ignored
`/project/` tree.

Use this skill when a request is too large for one `rs-feat` pass.

Do not use it just because a feature touches several modules. A single coherent
behavior with API, type, permission, and documentation impact should start with
`rs-feat-design`.

Use this skill only for a genuine multi-slice goal. In that case the roadmap
body is the one personal process record at
`<personal-root>/project/roadmaps/{slug}.md`, never a team project directory.
Do not create a roadmap record for work that fits one feature; route to
`rs-feat` instead.
`docs/backlog/` may carry a concise team-visible priority, status, and next step
that links to stable requirements, design, or architecture facts.

New roadmap records should start with the shared personal record header. Use the
file stem as `id`, and use `backlinks` for related backlog, requirements,
design, architecture, feature, issue, or handoff records. Do not rename
historical records merely to backfill the header.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Multi-slice goal | The goal needs several independently deliverable feature slices | Split it, order by dependency, and write the one personal roadmap body. |
| Dependency ordering | Slices only become useful in a specific order | Define the minimum cross-feature contracts and the earliest useful value. |
| Team-visible priority | The decomposition creates or changes priority, owner, status, or next step | Update `docs/backlog/` with a concise entry linking stable facts. |
| First slice handoff | A slice is ready to start | Hand it to `rs-feat-design`, or `rs-feat-ff` when it independently passes the fast-path gate. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The work fits one coherent feature | `rs-feat` |
| One coherent behavior merely touches several modules | `rs-feat-design` |
| The slice is tiny and clear enough for direct implementation | `rs-feat-ff` |
| The repository has not adopted attractor docs | `rs-onboard` |

## Inputs（参数说明）

- the resolved personal root
- `docs/context/`
- only related requirements, architecture, or backlog entries needed to
  understand durable constraints and team-visible priority

## Workflow（工作流程）

```text
┌──────────────────────────────┐
│ 1. Clarify goal / users /    │
│    boundary / success signal │
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐  fits one feature
│ 2. Cross-feature contracts   ├───────────────────────► rs-feat
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐
│ 3-4. Split into slices,      │
│      order by dependency     │
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐
│ 5. Write one roadmap body    │  project/roadmaps/{slug}.md
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐  priority or status changed
│ 6. Backlog impact?           ├───────────────────────► docs/backlog/
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐  fast-path gate passes
│ 7. Hand off the first slice  ├───────────────────────► rs-feat-ff
└──────────────┬───────────────┘
               ▼
        rs-feat-design
```

1. Clarify the goal, users, boundaries, and success signal.
2. Define stable cross-feature contracts only where necessary.
3. Split the goal into independently deliverable feature slices.
4. Order by dependency and earliest useful value.
5. Write the one roadmap body to
   `<personal-root>/project/roadmaps/{slug}.md`; do not create a second roadmap,
   checklist, or feature record for the same decomposition.
6. Update `docs/backlog/` only when the roadmap creates or changes a
   team-visible priority, owner, status, or next step. Communicate that impact
   when useful. Do not update requirements or architecture from roadmap
   planning.
7. Hand the first slice to `rs-feat-design`; use `rs-feat-ff` only when that
   slice independently passes the fast-path gate.

Communicate the roadmap path, first useful slice, dependencies, and any backlog
impact in the form most useful for the work. Do not use a fixed response
template.

## Usage Example（使用示例）

Input:

> We want offline export: the user picks a date range, we build the file in the
> background, and they download it later. This feels bigger than one feature.

Output:

> Multi-slice goal confirmed. Roadmap body written to
> `project/roadmaps/offline-export.md` with one shared contract (the export job
> record and its status values) and three slices ordered by earliest useful
> value: (1) synchronous export of a single date range, (2) background job with
> status polling, (3) retention and cleanup. Slice 1 carries a state and
> permission decision, so it goes to `rs-feat-design` rather than `rs-feat-ff`.
> `docs/backlog/` gets one entry with priority, status, and next step linked to
> the export requirement. No requirements or architecture docs were written from
> this pass.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Missing adoption contract | `docs/context/` or its adoption contract is missing | Stop and route to `rs-onboard` before writing any roadmap body. |
| Unresolvable personal root | The personal root cannot be resolved, or `/project/` is not ignored by Git | Report that and write nothing; never fall back to a team project directory. |
| Roadmap write failure | `<personal-root>/project/roadmaps/` cannot be written | Return the decomposition in the response and report that nothing was persisted. |
| Wrong skill | The goal turns out to fit one feature slice | Stop and route to `rs-feat` instead of leaving a half-written roadmap record behind. |
| Unknown constraint | A cross-feature contract, dependency, or success signal is genuinely unknown | Name the missing fact and ask; do not invent slices around it. |
| Duplicate roadmap | A roadmap record already covers the same decomposition | Update that one record instead of creating a second roadmap, checklist, or feature record. |

## Guardrails

- Do not write the roadmap body into `docs/backlog/` or any team-maintained
  project directory. A repo-root personal archive must stay under ignored
  `project/roadmaps/`.
- Do not describe `project/roadmaps/` as a team project directory.
- Do not create speculative implementation details for every slice.
- Do not treat the roadmap as architecture truth.
- Do not write roadmap-derived requirements or architecture; route a stable
  fact to its explicit owner skill when it becomes real.
- Do not split by technical layer when a user-visible vertical slice is possible.
