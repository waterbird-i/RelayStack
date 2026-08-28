---
name: rs-trick
description: Capture a reusable programming pattern, library usage, or technical recipe for RelayStack work. Use when a technique verified against real code should be recorded as prescriptive guidance for later work.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Trick

## Personal Root Default

If `<personal-root>` is not provided, use the current project root: the Git
repository top-level when available, otherwise the current working directory.
Do not ask the user for a personal path. Keep personal records under the ignored
`/project/` tree.

Use this skill for prescriptive knowledge: "when doing X, use Y".

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Verified technique | A pattern, library usage, or command recipe was just proven against real code | Record it with its applicability boundary and a real example. |
| Repeated workaround | The same non-obvious step keeps being rediscovered | Capture it once as a recipe and link the owner fact it depends on. |
| Library idiom | An SDK or framework has a correct usage that is easy to get wrong | Record the correct form and the failure it prevents. |
| Command recipe | A multi-step local command sequence is worth reusing | Record it under `docs/context/` when the whole team should follow it. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The technique is not yet verified against real code | `rs-explore` first |
| It is a settled rule or convention, not a recipe | `rs-decide` |
| It is a task-oriented walkthrough for a reader | `rs-guide` |
| It is exhaustive API or command reference | `rs-libdoc` |

## HARD-GATE（硬约束）

These constraints are mandatory; the recipe must not be written when any fails.

- MUST verify the trick against real code or a real command before recording it.
- MUST state both when to use it and when not to use it.
- MUST NOT record an example that was not actually run or read.
- MUST NOT copy facts owned by another doc; link to the owner instead.
- MUST NOT promote a recipe into a permanent rule from this skill.

## Workflow（工作流程）

```text
┌──────────────────────┐
│ 1. Classify trick    │  pattern / library usage / technique
└──────────┬───────────┘
           ▼
┌──────────────────────┐      not verified
│ 2. Verify vs. code   ├──────────────────────► rs-explore
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│ 3. Bound use / non-  │
│    use conditions    │
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│ 4. Add real example  │  omit if none is real
└──────────┬───────────┘
           ▼
┌──────────────────────┐   stable?  ┌──────────────────────┐
│ 5. Pick destination  ├───yes────► │ one canonical owner  │
└──────────┬───────────┘            │ doc under docs/      │
           │ no                     └──────────────────────┘
           ▼
┌──────────────────────┐
│ project/knowledge/   │  personal, ignored
└──────────────────────┘
```

1. Classify the trick: pattern, library usage, or technique.
2. Verify it against real code or a real command.
3. Record when to use it and when not to use it.
4. Add a small example only if it is real.
5. Link to existing owner facts instead of copying them, and communicate any
   documentation impact in the form most useful for the recipe.

## Destination（落点）

- `<personal-root>/project/knowledge/` for raw investigation and examples.
- Team docs only when the trick is stable enough that future contributors should
  follow it.

Map a stable trick into one canonical owner:

| Trick kind | Owner |
|---|---|
| workflow or command recipe | `docs/context/` |
| implementation pattern | `docs/architecture/` |
| interaction or behavior pattern | `docs/design/` |

## Usage Example（使用示例）

Input:

> Every time we call the OneTool detect API we forget `spaceType`, and the call
> 400s. I just confirmed the working form against the CLI.

Output:

> Recorded as a library-usage recipe in `project/knowledge/onetool-detect.md`:
> `POST /rest/v1/skills/scanner/detect` requires both `skillId` and `spaceType`;
> omitting `spaceType` returns 400. Verified against `oneskill frontend-api-call`
> output. Not stable enough for `docs/context/` yet — no team doc updated.

Typical misuse to avoid:

> ✗ "Use `--force` to make the publish work." — no verification, no boundary, and
> it hides the real failure. Verify the actual cause with `rs-explore` first;
> an unverified workaround must not be recorded as a trick.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Unverified technique | The trick cannot be reproduced against code or a command | Stop and route to `rs-explore`; do not record it. |
| Record write failure | `<personal-root>/project/knowledge/` cannot be written | Return the recipe in the response and report that nothing was persisted. |
| Path not ignored | `project/` exists but Git does not ignore it | Stop before writing and route to `rs-onboard` to fix the ignore rule. |
| Duplicate recipe | An owner doc already states the same guidance | Link the existing fact and report the duplicate instead of writing a second copy. |
| Ambiguous owner | No single owner category clearly fits | Keep it personal in `project/knowledge/` and ask which owner to use. |
| Wrong skill | The request is a rule, a guide, or reference material | Stop and route to `rs-decide`, `rs-guide`, or `rs-libdoc`. |

## Rules

- Do not write unverified tricks.
- Do not duplicate existing docs.
- Do not turn a trick into a permanent rule; use `rs-decide` for that.

Communicate the recipe, evidence, applicability, and documentation impact in
the form most useful for reuse. Do not use a fixed response template.
