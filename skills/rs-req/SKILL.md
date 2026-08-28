---
name: rs-req
description: Maintain RelayStack requirements attractor docs under docs/requirements/. Use when a reusable user-observable capability contract must be drafted, backfilled, or updated after behavior changed.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Req

Use this skill to maintain `docs/requirements/`.

Requirements explain a reusable, long-lived capability contract: what users
should be able to observe, why it matters, expected behavior, and explicit
non-goals. They do not describe implementation steps and are not required for a
task-local change.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Draft | A capability contract must be captured before implementation | Write the user stories, why it matters, expected behavior, and non-goals. |
| Backfill | An already real capability has no requirement doc | Document the contract that current behavior actually honors. |
| Update | User-observable behavior changed | Refresh the affected requirement and its non-goals. |
| Too large | The capability needs several independently deliverable slices | Stop and route to `rs-roadmap`. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The change is task-local, not a reusable contract | `rs-feat` |
| The fact is technical structure or data flow | `rs-arch` |
| The fact is approval-worthy behavior detail of one feature | `rs-feat-design` |
| The goal spans multiple deliverable slices | `rs-roadmap` |

## Modes（核心能力）

- `draft`: capture a future capability before implementation.
- `backfill`: document an existing capability that is already real.
- `update`: refresh a requirement after behavior changes.

## Workflow（工作流程）

```text
┌──────────────────────────────┐
│ 1. Read context + related    │
│    requirement / design      │
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐  needs many slices
│ 2. Lock one capability+mode  ├───────────────────────► rs-roadmap
└──────────────┬───────────────┘
               ▼
        ┌──────┴───────┐
        │  which mode? │
        └──┬────────┬──┘
     draft │        │ backfill / update
           ▼        ▼
┌──────────────────────────────┐
│ 3. Write one requirement doc │  docs/requirements/
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐  technical structure
│ 4. Keep implementation out   ├───────────────────────► rs-arch
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐
│ 5. Record change trail:      │
│    date + evidence + links   │
└──────────────────────────────┘
```

1. Read `docs/context/`, the directly related requirement when it exists, and
   only linked design or backlog entries needed to resolve the capability
   contract.
2. Lock one capability and one mode.
3. Draft or update one requirement document.
4. Keep implementation details out. Move technical structure to `rs-arch`.
5. Leave a change trail in the doc itself: the update date, the evidence behind
   changed behavior, and links to the design or architecture owners it depends
   on, so a later reader can audit what changed and why.
6. If the work is too large to implement directly, route to `rs-roadmap`.

## Suggested Shape

```markdown
# Capability Name

## User Stories

## Why It Matters

## Expected Behavior

## Non-Goals

## Verification
```

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Missing adoption contract | `docs/context/` or its adoption contract is missing | Stop and route to `rs-onboard` before writing any requirement doc. |
| Doc write failure | `docs/requirements/` cannot be created or written | Return the drafted contract in the response and report that nothing was persisted. |
| Unsupported story | The stories or expected behavior cannot be traced to the user or to real behavior | Name the missing fact and ask; do not invent user stories. |
| Implementation leak | The request supplies technical structure instead of observable behavior | Keep it out of the requirement and route the structure to `rs-arch`. |
| Wrong scope | The change is task-local, or the goal spans several deliverable slices | Route to `rs-feat` or `rs-roadmap` instead of writing a requirement. |
| Duplicate owner | An existing requirement already owns the capability | Update that one file and link it; do not create a second owner. |

## Rules

- One capability per file.
- Do not invent user stories.
- Do not write implementation details.
- Do not update code from this skill.
- Do not create design or architecture docs from this skill; link to their
  canonical owners when the requirement depends on them.
- A design may link this requirement's goals and acceptance criteria; do not
  duplicate them in `docs/design/`.
- One requirement is complete when User Stories, Why It Matters, Expected
  Behavior, Non-Goals, and Verification are all covered, no implementation
  detail remains, and every dependency links to its canonical owner.

Communicate the requirement path, capability contract, and relevant evidence in
the form most useful for the request. Do not use a fixed response template.
