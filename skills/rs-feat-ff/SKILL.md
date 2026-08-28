---
name: rs-feat-ff
description: Fast RelayStack feature path for tiny changes that do not need a design phase. Use when one small slice has a clear goal, no new terminology, no cross-module contract change, and direct implementation is wanted.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Feat FF

Use this skill when the request is small, clear, and low risk.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| One small slice | The whole change is one small, complete slice | Implement it directly, with no design phase. |
| Clear goal | The goal and success condition are already stated | Confirm the fast-path gates, then make the smallest working change. |
| Known terminology | The change reuses terminology the team docs already define | Stay on the fast path; no team doc is written here. |
| No contract change | No cross-module contract, permission, API, or architecture change is expected | Implement, run the smallest useful check, and route to `rs-feat-accept`. |
| Direct implementation wanted | The user asks for the change to be made now rather than designed first | Confirm the remaining gates, then implement. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The scope needs design, new terminology, or contract changes | `rs-feat-design` |
| Existing behavior is broken | `rs-issue` |
| The task is multi-step or ambiguous | `rs-feat` |

## Inputs（参数说明）

This skill takes no flags; its inputs are the current request and the context
docs it points at.

| Input | Required | Notes |
|---|---|---|
| the user request with its goal and success condition | required | Taken from the current turn; the fast path is not entered without a stated success condition. |
| `docs/context/` | required | Read to confirm scope, terminology, and existing contracts before implementing. |
| the matching current-work-state | optional | Read when one exists; follow its backlinks and context manifest. |
| the one directly related owner doc | optional | Read only when scope, terminology, or a contract cannot be confirmed from context alone. |
| `<personal-root>/project/features/{slug}.md` | optional | At most one process record; a one-turn change defaults to none. |

## Workflow（工作流程）

```text
┌────────────────────────┐  scope unconfirmable
│ 1. Read docs/context/  ├─────────────────────► ask before implementing
└───────────┬────────────┘
            ▼
┌────────────────────────┐  any gate fails  ┌────────────────┐
│ 2. Confirm fast-path   ├─────────────────►│ rs-feat-design │
│    gates               │                  └────────────────┘
└───────────┬────────────┘
            ▼
┌────────────────────────┐
│ 3. Smallest working    │  a gate may still fail mid-change
│    change              │
└───────────┬────────────┘
            ▼
┌────────────────────────┐  fails
│ 4. Smallest check      ├─────────► fix the root cause or revert
└───────────┬────────────┘
            ▼
┌────────────────────────┐
│ 5. rs-feat-accept      │  no team doc is written here
└────────────────────────┘
```

1. Read `docs/context/`; if a matching current-work-state exists, follow its
   backlinks and context manifest; then read only the directly related owner
   doc needed to confirm scope, terminology, and existing contracts.
2. Confirm all fast-path gates:
   - one small complete slice;
   - clear goal and success condition;
   - no new terminology;
   - no cross-module contract, permission, API, or architecture change;
   - no unresolved ambiguity.
3. If any gate fails, stop and route to `rs-feat-design`.
4. Implement the smallest working change.
5. Run the smallest useful check.
6. Route the completed change to `rs-feat-accept`; do not update team docs here.
7. Keep optional process evidence in at most one
   `<personal-root>/project/features/{slug}.md` record. A one-turn change
   defaults to no record.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Missing scope evidence | `docs/context/` or the one directly related owner doc is missing and scope cannot be confirmed | Ask before implementing anything. |
| Fast-path gate failure | A fast-path gate fails, including mid-change | Stop and route to `rs-feat-design` instead of widening the diff to make it fit. |
| Check failure | The smallest useful check fails or cannot run | Fix the root cause or revert; do not report a partially working slice as done. |
| Boundary crossed | The change turns out to touch a cross-module contract, permission, or architecture boundary | Stop and report exactly what was already changed. |
| Broken behavior instead | The request is actually broken existing behavior rather than a small addition | Stop and route to `rs-issue`; the fast path is not a fix path. |
| Record write failure | `<personal-root>/project/features/{slug}.md` cannot be written, or `/project/` is not ignored by Git | Report the result in the response and skip the optional record rather than writing a partial one. |

## Rules

- No formal design phase on the fast path.
- No checklist or permanent process archive.
- Do not update team docs from this skill.
- Do not create more than one personal feature record, and do not create one
  merely because this skill ran.
- Do not use this for multi-step or ambiguous work.
- Keep the change traceable: when the optional feature record is written, it is
  the process trail and must name the request it came from and the check that was
  run; when no record is written, the Git diff and that check output are the only
  trail.

Communicate the result in the form that best fits the small change. Include
verification or documentation impact when relevant, without a fixed response
template.
