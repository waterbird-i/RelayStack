---
name: rs-explore
description: Explore code or docs to answer a focused question and preserve reusable evidence. Use when the user asks how something works, needs verified evidence before designing or fixing, or wants a real code path traced without changing anything.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Explore

## Personal Root Default

If `<personal-root>` is not provided, use the current project root: the Git
repository top-level when available, otherwise the current working directory.
Do not ask the user for a personal path. Keep personal records under the ignored
`/project/` tree.

Use this skill when the user asks how something works or wants evidence before
designing or fixing.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| How does it work | The user asks how a module, flow, or command behaves | Trace the real code path and answer with the minimum supporting evidence. |
| Evidence before design | A design or fix needs verified facts first | Collect the facts, then route the confirmed ones to their owner skill. |
| Unverified claim | A doc, comment, or assumption needs checking against source | Compare the claim with real code and report the difference. |
| Trace without changing | The user wants a path understood, not modified | Read only; write nothing outside the personal evidence note. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The finding is a settled rule, constraint, or convention | `rs-decide` |
| Broken behavior must actually be fixed | `rs-issue` |
| A team doc must be updated with the confirmed fact | the owner skill |

## HARD-GATE（硬约束）

These constraints are mandatory; the answer must not be delivered when any fails.

- MUST read real code or files before answering; never answer from assumption.
- MUST lead with the conclusion and cite only evidence that supports it.
- MUST keep raw evidence notes under the ignored
  `<personal-root>/project/knowledge/` path.
- MUST NOT update team docs from this skill; route a confirmed fact to its owner skill.
- MUST NOT turn exploration into a decision or a fix.
- MUST NOT dump long evidence into team docs unless it is stable owner context.

## Workflow（工作流程）

```text
┌──────────────────────┐  decision / fix / doc
│ 1. State the focused ├──────────────────► rs-decide, rs-issue,
│    question          │                    or the owner skill
└──────────┬───────────┘
           ▼
┌──────────────────────┐  context missing
│ 2. Read context +    ├──────────────────► report the gap, use
│    related owner doc │                    code evidence only
└──────────┬───────────┘
           ▼
┌──────────────────────┐  path unreadable
│ 3. Read real code    ├──────────────────► report the exact path
└──────────┬───────────┘
           ▼
┌──────────────────────┐  nothing found
│ 4. Answer first,     ├──────────────────► say so, list where you
│    then evidence     │                    looked, stop
└──────────┬───────────┘
           ▼
┌──────────────────────┐  durable?  ┌──────────────────────┐
│ 5. Route candidate   ├───yes────► │ owner skill, never   │
│    facts             │            │ team docs from here  │
└──────────┬───────────┘            └──────────────────────┘
           ▼
┌──────────────────────┐
│ 6. Keep raw evidence │  project/knowledge/, ignored
└──────────────────────┘
```

1. State the focused question.
2. Read `docs/context/` and only directly related owner docs.
3. Read real code or files.
4. Put the short answer first.
5. List only evidence that supports the answer.
6. Identify candidate durable facts, but do not update team docs from this
   exploration skill. Route a confirmed fact to its explicit owner skill.
7. Put raw evidence notes in `<personal-root>/project/knowledge/`; use
   `rs-handoff` only for a personal continuation snapshot.

This skill is read-only for team docs and source code. Its only write from this
skill is the evidence note under `<personal-root>/project/knowledge/`; name that
note's path and the files it cites so the exploration can be re-traced later. A
continuation snapshot is written by `rs-handoff`, not here.

Present the answer in the form that best fits the question. Lead with the
conclusion and support it with the minimum useful evidence; add confidence,
gaps, notes, or follow-up only when they help. Do not use a fixed response
template.

## Usage Example（使用示例）

Input:

> Why does the handoff snapshot script refuse to write inside the repository?

Output:

> Answer: `ensure_output_location` in
> `skills/rs-handoff/scripts/generate_snapshot.py` rejects any output directory
> that is the Git root or nested under it. The single exception is
> `<git-root>/project/handoffs`, and only when `git check-ignore` confirms
> `/project/` is ignored; otherwise it raises
> `repo-local personal archive must be ignored by Git at /project/`.
>
> Evidence: `ensure_output_location` and `resolve_output_dir` in that file.
> No team doc touched; the candidate durable fact belongs to `rs-arch` if it
> should become an architecture constraint.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Missing context | `docs/context/` is absent or unreadable | Report the gap and answer only from code evidence; do not infer team conventions. |
| Path not found | A referenced file or directory does not exist | Report the exact path and stop; never answer from an assumed file. |
| Read failure | The file exists but cannot be read (permission, binary, size) | Report the reason and name the smaller evidence used instead. |
| No evidence found | The question cannot be answered from this repository | Say so explicitly, list where you looked, and stop; do not fill the gap with a guess. |
| Out of scope | The request is really a decision, fix, or doc update | Stop and route to `rs-decide`, `rs-issue`, or the owner skill. |
| Evidence write failure | `<personal-root>/project/knowledge/` cannot be written | Return the evidence in the response and report that nothing was persisted. |

## Rules

- Do not guess without reading.
- Do not turn exploration into a decision; use `rs-decide`.
- Do not update team docs from this skill.
- Do not dump long evidence into team docs unless it is stable owner context.
