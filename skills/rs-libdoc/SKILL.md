---
name: rs-libdoc
description: Write source-of-truth reference documentation for public APIs, commands, or reusable components. Use when a reader needs to know what a public surface exposes, including signatures, options, defaults, and limits.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Libdoc

Use this skill for reference docs: "what does this public surface expose?"

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Public API surface | A caller needs the exact contract of a public API or module | Document signatures, options, defaults, and limits read from source. |
| Command surface | A script or CLI is used by others and its flags are not written down | Document each flag, its default, and its validation rules from source. |
| Reusable component | A component is consumed outside its own module | Document its public props, states, and limits without internal details. |
| Drifted entry | An existing reference entry no longer matches current source | Re-read the source, report the conflict, and correct the one owning entry. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The reader wants step-by-step task guidance | `rs-guide` |
| The surface is private or unstable | `rs-explore` first |
| The content is a project convention rather than a public surface | `rs-decide` |

## Workflow（工作流程）

```text
┌──────────────────────┐  private / unstable
│ 1. Identify surface  ├──────────────────► rs-explore
│    and granularity   │
└──────────┬───────────┘
           ▼
┌──────────────────────┐  source unreadable
│ 2. Read source per   ├──────────────────► report the gap, stop
│    entry             │
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│ 3. Extract signature │  options / defaults /
│    from source       │  examples / limits
└──────────┬───────────┘
           ▼
┌──────────────────────┐  contradicts source
│ 4. Write one entry   ├──────────────────► report the conflict, stop
│    at a time         │
└──────────┬───────────┘
           ▼
┌──────────────────────┐   fits?    ┌──────────────────────┐
│ 5. Link guides, pick ├───yes────► │ docs/ owner dir      │
│    one owner         │            └──────────────────────┘
└──────────┬───────────┘
           │ no
           ▼
┌──────────────────────┐
│ ask before adding a  │
│ separate docs tree   │
└──────────────────────┘
```

1. Identify the public surface and entry granularity.
2. Read source code for each entry.
3. Extract signatures, options, defaults, examples, and limitations from source.
4. Write one reference entry at a time, stating at least the source path it
   documents and the signature or invocation form, plus options, defaults,
   examples, and limits where they exist.
5. Link guide docs when they explain task workflows.
6. Link to other owner docs rather than copying their facts.

## Destination（落点）

Fit each reference entry into one canonical owner:

- public contracts and APIs -> `docs/architecture/`
- public command behavior -> `docs/context/`
- user-visible options or states -> `docs/design/`

Only create a separate API docs tree if the repository already uses one or the
user explicitly asks for it.

## Usage Example（使用示例）

Input:

> Document where `skills/rs-handoff/scripts/generate_snapshot.py` writes its
> snapshot, so an integrator knows which flags control the output path.

Output:

> Wrote one reference entry for the command's output surface:
>
> - Source: `skills/rs-handoff/scripts/generate_snapshot.py`
> - Invocation: `--personal-root <dir>` and `--output-dir <dir>` are mutually
>   exclusive; `--timestamp <fragment>` is optional.
> - Defaults: with no flags the snapshot lands at
>   `<git-root>/project/handoffs/snapshot-<timestamp>.md`, where `<timestamp>`
>   defaults to `%Y%m%d-%H%M%S`.
> - Limits: `--timestamp` must match `[A-Za-z0-9][A-Za-z0-9._-]*` and cannot be
>   `.` or `..`; the repo-local default is rejected unless Git ignores
>   `/project/`; any other in-repository output directory is rejected.
> - Evidence: `resolve_output_dir`, `ensure_output_location`, and
>   `validate_timestamp` in that file.
>
> Linked the `rs-handoff` guide for the task flow instead of restating it.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Source unreadable | The source for an entry cannot be read | Stop and report which surface stays undocumented; never reconstruct a signature or default from memory. |
| Private surface | The surface is private or unstable | Route to `rs-explore` instead of publishing it as a public contract. |
| Ambiguous owner | No canonical owner fits an entry | Ask before creating a separate reference tree the repository does not already use. |
| Contradicting entry | An existing entry contradicts current source | Report the conflict and stop rather than silently rewriting either side. |
| Entry write failure | The chosen owner path cannot be written | Return the entry in the response and report the exact path that failed. |
| Wrong skill | The request is task guidance or a project convention | Stop and route to `rs-guide` or `rs-decide`. |

## Rules

- Source code is the authority.
- Do not copy an old entry and rename it.
- Do not document private internals as public API.

Communicate the reference path, source evidence, and relevant limitations in
the form most useful for the reader. Do not use a fixed response template.
