---
name: rs-decide
description: Record an already-made RelayStack technical decision, constraint, or convention. Use when a decision is settled rather than still debated and future contributors must find it in one owner doc.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Decide

Use this skill when a decision is already made.

Decisions are durable attractor facts. They belong in team docs when they affect
future contributors.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Settled tech choice | A stack, library, or tool choice is made and will not be re-debated | Record the decision, context, alternatives, and consequences in one owner doc. |
| New constraint | Work uncovered a constraint future contributors must respect | Record it under the owner whose primary question the constraint answers. |
| Agreed convention | A naming, layout, or workflow convention was agreed on | Record it once so future work finds it in a single place. |
| Superseded decision | A new decision replaces an already recorded one | Mark the old decision superseded and add the new decision note. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The point is a reusable pitfall or practice, but not a settled decision | `rs-learn` |
| The decision is still being debated | `rs-brainstorm` |
| The evidence is missing | `rs-explore` first |

## Workflow（工作流程）

```text
┌──────────────────────┐  still debated
│ 1. Decision settled? ├──────────────────► rs-brainstorm
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│ 2. Categorize        │  stack / architecture /
│                      │  constraint / convention
└──────────┬───────────┘
           ▼
┌──────────────────────┐  overlaps an old decision
│ 3. Check owner docs  ├──────────────────► mark superseded or
└──────────┬───────────┘                    add a new note
           ▼
┌──────────────────────┐  evidence missing
│ 4. Record decision,  ├──────────────────► rs-explore
│    context, alts,    │
│    consequences      │
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│ 5. Link one owner    │  never copy another owner's facts
└──────────────────────┘
```

1. Confirm the decision is settled, not still being debated.
2. Identify the decision category:
   - tech stack
   - architecture
   - constraint
   - convention
3. Check existing docs for overlap.
4. Record:
   - decision
   - context
   - alternatives considered
   - consequences
   - where future work should look
5. Link to related owner docs instead of repeating their facts.

## Destination（落点）

Choose exactly one canonical owner for each settled fact:

- `docs/context/`: project-wide constraints, conventions, workflow decisions;
- `docs/backlog/`: settled team priority, owner, status, or next-action decisions;
- `docs/architecture/`: current architecture and technical structure decisions;
- `docs/requirements/`: product or capability boundary decisions;
- `docs/design/`: approved user-facing behavior decisions.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Unsettled decision | The choice is still being debated | Stop and route to `rs-brainstorm`; do not record it as a decision. |
| Missing evidence | The decision cannot be traced to code, docs, or an explicit agreement | Route to `rs-explore` first instead of recording an unsupported fact. |
| Unknown rationale | The reason behind the decision cannot be established | Record only what is known and ask for the rationale; never invent one. |
| Owner doc write failure | The chosen `docs/` file is missing or cannot be written | Return the decision note in the response and report the exact path that failed. |
| Ambiguous owner | More than one owner category fits the fact | Ask which owner to use; do not record the same decision in two places. |
| Conflicting decision | An existing doc states the opposite decision | Report the conflict and mark the old decision superseded instead of overwriting it silently. |

## Rules

- Do not record tentative ideas as decisions.
- Do not overwrite an old decision silently; mark it superseded or add a new
  decision note.
- Do not invent rationale when it is unknown.

Communicate the settled decision, owner path, rationale, and consequences in
the form most useful for future contributors. Do not use a fixed response
template.
