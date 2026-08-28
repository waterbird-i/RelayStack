---
name: rs-learn
description: Capture a pitfall or good practice discovered during RelayStack work. Use when finished feature, issue, or exploration work produced a verified lesson that future work should reuse.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Learn

## Personal Root Default

If `<personal-root>` is not provided, use the current project root: the Git
repository top-level when available, otherwise the current working directory.
Do not ask the user for a personal path. Keep personal records under the ignored
`/project/` tree.

Use this skill when a feature, issue, or exploration produced reusable learning.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Feature retro | A shipped feature exposed a pitfall future work will hit again | Record the shortest reusable lesson and link the feature it came from. |
| Issue postmortem | An issue fix revealed a non-obvious cause | Capture the pitfall with its verified cause and keep the incident story personal. |
| Exploration finding | `rs-explore` verified a practice worth reusing | Record it as a good practice with the evidence path it was verified against. |
| Repeated mistake | The same mistake was made in more than one task | Promote the stable lesson to its one canonical owner doc. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The learning is now a settled rule, constraint, or decision | `rs-decide` |
| The detail is only useful for one incident | keep it in `<personal-root>/project/knowledge/` |
| The lesson has not been verified | `rs-explore` first |

## HARD-GATE（硬约束）

These constraints are mandatory; the lesson must not be recorded when any fails.

- MUST verify the lesson against real feature, issue, or exploration output.
- MUST keep incident context personal and promote only the shortest reusable fact.
- MUST name where a promoted lesson came from, so the doc change stays traceable.
- MUST NOT invent a lesson to make a task look complete.
- MUST NOT archive one-off noise in team docs.
- MUST NOT write outside `<personal-root>/project/knowledge/` and the single
  owner doc the lesson belongs to.

## Workflow（工作流程）

```text
┌──────────────────────┐  settled rule
│ 1. Pitfall or good   ├──────────────────► rs-decide
│    practice?         │
└──────────┬───────────┘
           ▼
┌──────────────────────┐  already captured
│ 2. Check existing    ├──────────────────► link the owner fact, stop
│    lesson            │
└──────────┬───────────┘
           ▼
┌──────────────────────┐  not verified
│ 3. Write shortest    ├──────────────────► rs-explore
│    reusable lesson   │
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│ 4. Link feature /    │  keeps the record traceable
│    issue / snapshot  │
└──────────┬───────────┘
           ▼
┌──────────────────────┐  stable?  ┌──────────────────────┐
│ 5. Pick destination  ├───yes───► │ one owner doc under  │
└──────────┬───────────┘           │ docs/                │
           │ no                    └──────────────────────┘
           ▼
┌──────────────────────┐
│ project/knowledge/   │  incident context, ignored
└──────────────────────┘
```

1. Decide whether this is a pitfall or good practice.
2. Check whether the lesson is already captured.
3. Write the shortest reusable lesson.
4. Link to the feature, issue, or handoff snapshot when useful, and name the
   evidence path the lesson was verified against so the record stays traceable.
5. Keep incident context personal; promote only the shortest reusable fact to
   its one owner and explain that impact when useful.

## Destination（落点）

- `<personal-root>/project/knowledge/`: raw story, failed attempts, and incident context.
- Team docs: only the stable lesson future work should reuse.

Stable lessons should update one canonical owner:

- `docs/context/` for project-wide gotchas or workflow facts
- `docs/architecture/` for module-boundary lessons
- `docs/design/` for behavior or UX lessons

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Unverified lesson | The lesson cannot be traced to feature, issue, or exploration evidence | Stop and route to `rs-explore`; do not record it. |
| Record write failure | `<personal-root>/project/knowledge/` cannot be written | Return the lesson in the response and report that nothing was persisted. |
| Path not ignored | `project/` exists but Git does not ignore it | Stop before writing and route to `rs-onboard` to fix the ignore rule. |
| Missing owner doc | The chosen `docs/` owner file does not exist or cannot be written | Report the exact path and keep the lesson personal until the owner is confirmed. |
| Duplicate lesson | An owner doc already states the same lesson | Link the existing fact and report the duplicate instead of writing a second copy. |
| Wrong skill | The request is a settled rule, or detail useful only once | Stop and route to `rs-decide`, or keep it in `project/knowledge/`. |

## Rules

- Do not archive one-off noise in team docs.
- Do not invent lessons to make a task look complete.
- If the lesson is actually a rule, use `rs-decide`.
- Write only inside `<personal-root>/project/knowledge/` and the single owner doc
  the lesson belongs to; ask before touching any other path.
- Do not carry credentials, tokens, or customer data out of incident context into
  team docs; keep the lesson and leave the sensitive detail behind.

Communicate the reusable lesson, evidence, and any documentation impact in the
form most useful for reuse. Do not use a fixed response template.
