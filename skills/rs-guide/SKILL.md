---
name: rs-guide
description: Write external-facing how-to documentation from RelayStack attractor docs and real code. Use when a reader needs task-oriented steps for doing X rather than exhaustive reference material.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Guide

Use this skill for task-oriented docs: "how do I use this to do X?"

For team-maintained project documentation, choose the one owner whose primary
question the guide answers. Fit guides into one of the five owner categories
without copying facts from other owners.
Do not create another RelayStack project-doc directory. A repository's separate
public product-documentation convention is outside this skill's project-memory
contract.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Developer setup | A contributor needs the steps to get the project running or to contribute | Write followable steps into `docs/context/` from real code and docs. |
| Integration walkthrough | An integrator needs to know how to use a system end to end | Write the task path into `docs/architecture/` and link the reference docs. |
| Feature usage | A user needs the steps for a user-facing flow | Write the flow into `docs/design/` without implementation rationale. |
| Existing guide drift | A guide's steps no longer match current source | Re-verify each step against source and update the one owning guide. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The doc is exhaustive API, command, or component reference | `rs-libdoc` |
| The content is a settled convention or constraint | `rs-decide` |
| The behavior is not verified from source or docs | `rs-explore` first |

## Inputs（参数说明）

| Input | Required | Notes |
|---|---|---|
| Guide topic | required | The "how do I do X" request in natural language; there are no structured parameters. |
| Reader type | optional | developer, integrator, or user; inferred from the request when not stated. |
| Owner category | optional | Defaults to the owner whose primary question the guide answers; ask when ambiguous. |
| Source paths | optional | Files the guide must cover; otherwise located from `docs/context/` and real code. |

## Workflow（工作流程）

```text
┌──────────────────────┐  reference material
│ 1. Identify reader   ├──────────────────► rs-libdoc
└──────────┬───────────┘
           ▼
┌──────────────────────┐  source missing
│ 2. Read context +    ├──────────────────► report the gap, stop
│    source files      │
└──────────┬───────────┘
           ▼
┌──────────────────────┐  flow unverified
│ 3. Check existing    ├──────────────────► rs-explore
│    guide content     │
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│ 4. Write followable  │  cite the source each step relies on
│    steps             │
└──────────┬───────────┘
           ▼
┌──────────────────────┐   fits?    ┌──────────────────────┐
│ 5. Pick one owner    ├───yes────► │ docs/ owner dir      │
└──────────┬───────────┘            └──────────────────────┘
           │ no
           ▼
┌──────────────────────┐
│ ask which owner      │  never add a new doc tree
└──────────────────────┘
```

1. Identify the reader: developer, integrator, or user.
2. Read `docs/context/`, only directly related owner docs, and source files.
3. Check for existing guide content.
4. Write steps the reader can actually follow.
5. Keep implementation rationale out unless the reader needs it.
6. Name the source path or owner doc each step was verified against, so the
   guide change stays traceable to the evidence it came from.
7. Communicate the guide path and documentation impact when they are useful;
   do not require a fixed response shape.

## Destination（落点）

- developer setup or contribution guides -> `docs/context/`
- team coordination, priority, or next-action guides -> `docs/backlog/`
- capability and acceptance-constraint guides -> `docs/requirements/`
- integration and system usage guides -> `docs/architecture/`
- user-facing flows and feature guides -> `docs/design/`

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Missing upstream doc | `docs/context/` or a source file a step depends on is missing or unreadable | Stop and report the gap instead of inventing the step. |
| Unverifiable flow | A command or flow cannot be verified from source | Route to `rs-explore` first rather than publishing an unverified guide. |
| Ambiguous owner | No owner category clearly fits the guide | Ask which owner to use; do not create another RelayStack project-doc directory to resolve the ambiguity. |
| Wrong skill | The request is actually reference material | Stop and route to `rs-libdoc` rather than half-writing a guide. |
| Guide write failure | The chosen owner path cannot be written | Return the guide in the response and report the exact path that failed. |
| Stale guide conflict | An existing guide contradicts current source | Report the conflict and stop rather than silently rewriting either side. |

## Rules

- Do not copy internal design notes into guides.
- Do not invent API behavior.
- If the doc is reference-oriented, use `rs-libdoc`.
