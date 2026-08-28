---
name: rs-onboard
description: Onboard a repository into RelayStack by establishing project context and auditing optional owner docs. Use when docs/context/ or its adoption contract is missing, or when the existing owner-doc layout needs auditing.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Onboard

Use this skill to connect a repository to RelayStack.

The goal is not to install a platform. The goal is to establish one mandatory
project context entry point and let the other owner docs appear only when
durable facts need them.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Fresh repository | `docs/context/` or its adoption contract is missing | Create `docs/context/relaystack-adoption.md` and add `/project/` to the project-root `.gitignore`. |
| Audit only | The user wants to know what already exists before anything is created | Stop at a migration map and create nothing. |
| Legacy process docs | Older process files already occupy the target paths | Propose a migration map and wait for confirmation before moving anything. |
| Unignored `project/` | `project` exists but Git tracks it | Treat it as legacy or misconfigured personal memory and never copy it into team docs. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The repository is already adopted and the user wants the work done, not audited | `rs` to route the actual work |
| A reusable user-observable capability must be written | `rs-req` |
| An implemented boundary must be documented | `rs-arch` |
| A settled project-wide rule or convention must be recorded | `rs-decide` |

## Target Shape

```text
docs/context/
docs/backlog/       # on demand
docs/requirements/  # on demand
docs/design/        # on demand
docs/architecture/  # on demand
```

These are the only team-maintained project doc categories RelayStack creates
or recommends committing. `docs/context/` is the mandatory adoption marker;
the other categories are lazy. The personal root is the current project root: use
the Git repository top-level when available, otherwise use the current working
directory. Do not ask the user to choose it. Personal records belong under:

```text
<personal-root>/project/
├── roadmaps/
├── features/
├── issues/
├── knowledge/
└── handoffs/
```

Keep these directories under the ignored `/project/` tree and never commit
them. Do not move or delete pre-existing legacy process files during onboarding
without an explicit migration request.

## Workflow（工作流程）

```text
┌──────────────────────────┐
│ 1. Scan existing docs    │  skip .git/, node_modules/, build output
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐  tracked or unignored
│ 2. Check project/ and    ├─────────────────► legacy memory, do not copy
│    its ignore state      │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐  audit only
│ 3. Decide the scope      ├─────────────────► migration map, create nothing
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ 4. Ensure docs/context/  │  relaystack-adoption.md owner contract
│    adoption doc          │
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐  .gitignore missing or unwritable
│ 5. Ignore /project/      ├─────────────────► stop, report the exact path
└────────────┬─────────────┘
             ▼
┌──────────────────────────┐
│ 6. Report and route next │
└────────────┬─────────────┘
             ├── durable capability ───► rs-req
             ├── implemented boundary ─► rs-arch
             └── project-wide rule ────► rs-decide
```

1. Scan existing repository docs, excluding `.git/`, `node_modules/`, and build
   output.
2. Check whether `project` exists, including symlinks, and whether Git ignores
   it. Treat an ignored `project/` as configured personal memory. Treat a
   tracked or unignored `project/` as legacy or misconfigured process memory;
   do not copy it into team docs.
3. If the user asks for audit only, stop at a migration map and create nothing.
4. Ensure `docs/context/relaystack-adoption.md` exists and records the owner
   contract. Do not create empty optional owner directories or README skeletons.
5. Use the current project root as the personal root. Add `/project/` to the
   project-root `.gitignore`; create personal subdirectories only when a later
   workflow needs them. Do not ask the user to choose a personal root.
6. If older docs already exist, propose a migration map before moving anything.
7. Keep heavy process records in the user's personal project directory, not the
   team documentation:
   - feature records in `project/features/`
   - issue records in `project/issues/`
   - sub-agent records
   - validation scratch notes
8. Record only the stable `/project/` storage contract in `docs/context/` so
   later skills do not have to infer it. Do not add a `RelayStack 个人存储根目录`
   field or a `待确认` placeholder to a context `README.md`.
9. Report what was created, what was left in place, and which `rs-*` skill to
   use next.

Leave the onboarding change traceable in the repository, not only in the reply:
`docs/context/relaystack-adoption.md` records which paths were created, which
pre-existing docs were left untouched, and the `/project/` storage contract,
while the `.gitignore` change carries the ignore rule. Name the scanned paths
the decisions were based on in that doc so a later reader can retrace them.

## Usage Example（使用示例）

An illustrative exchange.

Input:

> This repo has a `docs/` tree but no RelayStack setup. Onboard it.

Output:

> Scanned `docs/` and found existing decision notes under `docs/adr/`.
> Created `docs/context/relaystack-adoption.md` with the owner contract:
> `docs/context/` is mandatory, the other owner categories stay lazy, and
> personal process records live under the ignored `/project/` tree. Added
> `/project/` to the project-root `.gitignore`; no personal subdirectory was
> created yet. `docs/adr/` was left in place — here is the proposed migration map
> to `docs/architecture/`, pending your confirmation. Next skill: `rs-decide`
> for the conventions those notes already settle.

Typical misuse to avoid:

> ✗ Moving `docs/adr/` into `docs/architecture/` and committing `project/issues/`
> as team documentation. Legacy docs must not move without confirmation, and
> personal records must stay ignored and uncommitted.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Empty scan | The repository has no existing docs to audit | Report the empty result and create only the mandatory `docs/context/` marker; do not invent owner docs. |
| Adoption doc exists | `docs/context/relaystack-adoption.md` is already present | Report it and update only the owner contract section; never overwrite the file wholesale. |
| Ignore rule not writable | The project-root `.gitignore` is missing or cannot be written | Stop before creating any personal directory and report the exact path; never leave `project/` tracked. |
| `project/` tracked | `project` exists but Git does not ignore it | Treat it as legacy process memory, report the migration map, and do not copy it into team docs. |
| Legacy docs found | Older process docs already occupy the target paths | Propose a migration map and wait for confirmation; move or delete nothing. |
| Permission denied | A target path cannot be created | Report the path and the failing step; leave the repository in its pre-onboarding state. |

## Rules

- Do not move or delete existing docs without user confirmation.
- Never commit `project/` as team documentation.
- Do not fill project facts with guesses. Use `待确认` when needed, except
  for the personal root, which always defaults to the current project root.
- Keep the adoption skeleton limited to context and the ignore rule; create
  optional owner docs only for an actual durable fact.

Communicate what was created, what was preserved, and the useful next step in
the form that best fits the onboarding result. Mention documentation impact
only when relevant, without a fixed response template.
