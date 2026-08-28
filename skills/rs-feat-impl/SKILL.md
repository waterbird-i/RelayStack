---
name: rs-feat-impl
description: Implement and verify a feature from an approved team-owned design under docs/design/. Use when that design is already approved and the slice must be built and verified in the approved order.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Feat Impl

## Personal Root Default

If `<personal-root>` is not provided, use the current project root: the Git
repository top-level when available, otherwise the current working directory.
Do not ask the user for a personal path. Keep personal records under the ignored
`/project/` tree.

Use this skill when the formal feature design under `docs/design/` is approved.
That team owner doc is the authoritative implementation input. Personal records
under `<personal-root>/project/features/` may assist execution but cannot replace
or override the approved design.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Approved design ready | An approved team design under `docs/design/` describes the slice to build | Implement in the approved order with the smallest possible diff. |
| Prescribed order | The design states an implementation or dependency order | Follow that order instead of reordering for convenience. |
| Reality contradicts design | Implementation shows the approved design cannot hold | Stop, update the design through `rs-feat-design`, then continue. |
| Slice verified | The smallest checks that prove the slice pass | Summarize changed files, checks, and candidate durable facts, then route to `rs-feat-accept`. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| No approved team design exists yet | `rs-feat-design` |
| The change is tiny, clear, and needs no design | `rs-feat-ff` |
| Existing behavior is broken | `rs-issue` |
| Durable team documentation must change | `rs-feat-accept` |

## Inputs（参数说明）

- approved `docs/design/{slug}.md`, or the project's existing design filename
- only related owner-doc sections needed to resolve implementation contracts
- the single optional personal feature record
  `<personal-root>/project/features/{slug}.md`

## Workflow（工作流程）

```text
┌────────────────────────┐   missing   ┌────────────────┐
│ 1. Read approved       ├────────────►│ rs-feat-design │
│    docs/design/{slug}  │             └────────────────┘
└───────────┬────────────┘
            ▼
┌────────────────────────┐
│ 2. Read only related   │  backlinks / context_manifest first
│    owner sections      │
└───────────┬────────────┘
            ▼
┌────────────────────────┐
│ 3. Implement in order  ├──── design contradicted ─► rs-feat-design
│    (smallest diff)     ├──── unrelated bug ───────► rs-issue
└───────────┬────────────┘
            ▼
┌────────────────────────┐  fails
│ 4. Smallest checks     ├─────────► fix root cause or revert the slice
└───────────┬────────────┘
            ▼
┌────────────────────────┐
│ 5. rs-feat-accept      │  no team doc is written here
└────────────────────────┘
```

1. Read the approved team design under `docs/design/`.
2. Read the matching current-work-state backlinks and `context_manifest` when
   present, then only the related requirements, architecture, backlog, and
   context sections needed for implementation.
3. Implement in the approved design order.
4. Stop if reality contradicts the design; update the team design through
   `rs-feat-design` before continuing.
5. Keep the diff as small as possible.
6. Run the smallest checks that prove the slice works.
7. Summarize changed files, checks, and candidate durable facts discovered by
   the implementation.
8. Append implementation evidence, if needed, only to the existing or explicitly
   requested `<personal-root>/project/features/{slug}.md` record. Do not create a
   record for a one-turn implementation merely because this skill ran.
9. Route the completed implementation to `rs-feat-accept`.

`rs-feat-impl` never creates or updates team docs.

## Communication

Summarize the implementation in the form that best fits the change. Include
changed files, verification, candidate durable facts, or personal-record
impact when useful, but do not follow a fixed heading, field list, or order.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Missing approved design | No approved `docs/design/{slug}.md` covers the slice | Stop and route to `rs-feat-design`; never implement from a personal note alone. |
| Design contradicted | Implementation shows the approved design cannot hold | Stop and update the team design through `rs-feat-design` before continuing. |
| Verification failure | The smallest checks fail or cannot be run | Fix the root cause or revert the partial slice; do not report unverified work as done. |
| Unreadable input | A linked requirements, architecture, or context section cannot be read | Report the exact path and leave the dependent implementation step open instead of guessing. |
| Unrelated defect | A bug outside the slice surfaces during implementation | Report it and route to `rs-issue` instead of widening the diff. |
| Record write failure | `<personal-root>/project/features/{slug}.md` cannot be written | Report the implementation summary in the response and note that nothing was persisted. |

## Guardrails

- Do not implement from a personal brainstorm, checklist, or feature note alone.
- Do not expand scope during implementation.
- Do not fix unrelated bugs; route them to `rs-issue`.
- Do not create or update team docs.
- Do not skip verification because the diff is small.
- Implement on the branch or worktree the user is already on; do not create
  branches, commit, or push unless the user asks.
- Do not widen the diff to work around a stop condition; report exactly what was
  already changed, and revert the partial slice when verification cannot pass.
- Treat `rs-feat-accept` as the only gate that decides acceptance and
  documentation impact for this slice.
