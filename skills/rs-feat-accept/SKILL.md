---
name: rs-feat-accept
description: Validate feature implementation against the approved team design and update applicable team owner docs when durable facts changed.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Feat Accept

## Personal Root Default

If `<personal-root>` is not provided, use the current project root: the Git
repository top-level when available, otherwise the current working directory.
Do not ask the user for a personal path. Keep personal records under the ignored
`/project/` tree.

Use this skill after feature implementation.

The acceptance baseline is the approved team-owned design under `docs/design/`
when the feature required design. For `rs-feat-ff`, use the explicit user
request, stated success condition, implementation diff, and verification
evidence. Acceptance must always be reported. This is the single point at which
feature work decides whether durable team documentation changes are required.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Implementation finished | A feature slice is implemented and verification evidence exists | Verify behavior against the baseline and always report the acceptance result. |
| Design-backed feature | The feature required an approved `docs/design/{slug}.md` | Use that design's acceptance criteria and non-goals as the baseline. |
| Fast-path change | The change came from `rs-feat-ff` | Use the explicit request plus its stated success condition as the baseline. |
| Durable fact discovered | Implementation changed a rule, capability, approved behavior, or structure | Give the fact one canonical owner and update only that owner doc. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| Implementation has not happened yet | `rs-feat-impl` |
| No approved baseline or stated success condition exists | `rs-feat-design` |
| Behavior fails the acceptance criteria | `rs-issue` |
| The remaining work is a new capability rather than acceptance | `rs-feat` |

## Inputs（参数说明）

| Input | Required | Notes |
|---|---|---|
| acceptance baseline | required | The approved `docs/design/{slug}.md`, or for `rs-feat-ff` the explicit request plus its stated success condition. |
| current implementation diff | required | Acceptance cannot be granted without it; report it as blocked instead. |
| verification evidence | required | Work is never marked accepted without it. |
| current-work-state backlinks and `context_manifest` | optional | Used to select the related docs when a live state exists. |
| related owner-doc sections | optional | Read only what is needed to assess durable facts. |
| personal feature record `<personal-root>/project/features/{slug}.md` | optional | Non-authoritative process notes; a one-turn feature normally has none. |

## Workflow（工作流程）

```text
┌────────────────────────┐   missing   ┌────────────────┐
│ 1. Read baseline +     ├────────────►│ ask for it;    │
│    current diff        │             │ do not accept  │
└───────────┬────────────┘             └────────────────┘
            ▼
┌────────────────────────┐  fails  ┌──────────┐
│ 2. Verify vs. criteria ├────────►│ rs-issue │
└───────────┬────────────┘         └──────────┘
            ▼
┌────────────────────────┐  leaked in
│ 3. Check non-goals     ├───────────► report the scope violation
└───────────┬────────────┘
            ▼
┌────────────────────────┐
│ 4. Classify every      │  task-local ─► no team doc
│    discovered change   │
└───────────┬────────────┘
            ▼
┌────────────────────────┐
│ 5. Update the minimal  │  one canonical owner per fact
│    owner docs          │
└───────────┬────────────┘
            ▼
┌────────────────────────┐
│ 6. Report acceptance   │  always, even with no doc change
└────────────────────────┘
```

1. Read the acceptance baseline and current diff.
2. Verify behavior against the design acceptance criteria or fast-path success
   condition.
3. Check that non-goals stayed out.
4. Classify every discovered change:
   - task-local or contained change -> no team doc;
   - project-wide rule or mandatory verification contract -> `docs/context/`;
   - team-visible priority, owner, or next action -> `docs/backlog/`;
   - durable capability or user-visible acceptance constraint ->
     `docs/requirements/`;
   - approved feature behavior or user flow -> `docs/design/`;
   - implemented structure, data flow, or integration boundary ->
     `docs/architecture/`.
5. Assess documentation impact. Give each durable fact one canonical owner and
   update only the minimal owner doc paths. Link across owners instead of
   duplicating facts.
6. Report remaining gaps and route unresolved defects to `rs-issue`.
7. Append acceptance evidence, if useful, to the existing or explicitly needed
   single personal feature record instead of creating a separate acceptance
   record. A one-turn feature normally has no process record.
8. Keep every documentation change traceable: state in each updated owner doc
   which feature slice and which verification evidence the change came from, and
   leave the implementation diff plus the owner doc's Git history as the
   acceptance trail.

## Communication

Report the acceptance result and the evidence that supports it in the form that
best fits the feature. Mention verification, remaining gaps, and documentation
impact when relevant; do not use a fixed heading, field list, or order.

## Usage Example（使用示例）

Input:

> The slice from `docs/design/{slug}.md` is implemented. Here is the diff and the
> check I ran to prove the new behavior. Accept it.

Output:

> Accepted against the design's acceptance criteria: the behavior in the diff
> matches them, and the check you ran is the evidence. The stated non-goals
> stayed out of the diff. One durable fact was found — the implemented
> integration boundary — so it goes to `docs/architecture/` as its single owner;
> requirements, backlog, and context need no change. No personal record was
> written for this one-turn feature.

Typical misuse to avoid:

> ✗ "The personal record in `project/features/{slug}.md` says the feature works,
> so mark it accepted." — a personal process note is neither the acceptance
> result nor verification evidence. Acceptance needs the diff plus real evidence
> checked against the baseline; without them, report acceptance as blocked.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Missing baseline | Neither an approved `docs/design/{slug}.md` nor a stated fast-path success condition exists | Stop and ask for the baseline; do not accept against inferred intent. |
| Missing evidence | No verification evidence accompanies the diff | Report acceptance as blocked and name the verification still required. |
| Owner doc write failure | A target owner doc under `docs/` cannot be updated | Report the exact path and the pending durable fact; never park team truth in `project/features/`. |
| Record write failure | `<personal-root>/project/features/{slug}.md` cannot be updated | Report the acceptance result in the response and note that nothing was persisted. |
| Unresolved defect | Behavior fails the acceptance criteria | Report the failure and route to `rs-issue`; do not mark the feature accepted. |
| Non-goal leaked in | The diff implements work the design excluded | Report it as a scope violation and route the extra work to its own feature path. |

## Guardrails

- Do not treat a personal feature record as the official acceptance result.
- Do not mark work accepted without verification evidence.
- Assign each durable fact to one canonical owner when documentation changes.
- Do not update docs with intended behavior that the code does not implement.
- Always report the acceptance result to the user, even when no owner doc needs
  to change.
- Never create a separate design, checklist, or acceptance archive for the same
  feature under `project/features/`.
