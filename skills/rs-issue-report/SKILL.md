---
name: rs-issue-report
description: Optionally structure reproduction evidence for a RelayStack issue without forcing a multi-stage record. Use when the user explicitly asks for an issue report or reproduction evidence must be structured for handoff.
metadata:
  version: "0.2.0"
  updated: 2026-08-28
---

# RS Issue Report

## Personal Root Default

If `<personal-root>` is not provided, use the current project root: the Git
repository top-level when available, otherwise the current working directory.
Do not ask the user for a personal path. Keep personal records under the ignored
`/project/` tree.

Use this optional helper when reproduction evidence needs a structured record or
the user explicitly asks for an issue report. It is not a required step before
diagnosis or a fix.

If persistence is useful, the report is a section of the single personal issue
record `<personal-root>/project/issues/{slug}.md`. It is not a team-maintained
project directory and must remain ignored by Git. Otherwise return the evidence
without creating a file.

## When to Use（触发条件 / 适用场景）

| Scenario | Trigger | Behavior |
|---|---|---|
| Explicit report request | The user asks for an issue report | Structure the reproduction evidence from the six questions and return it. |
| Handoff evidence | Another owner or skill needs reproduction evidence that survives the turn | Append a `Report` section to the single record `<personal-root>/project/issues/{slug}.md`. |
| Fuzzy symptom | The problem statement lacks reproduction, expected, or actual behavior | Ask one question at a time until the failure is reproducible. |
| Undecided follow-up | Evidence is collected but the next step is unclear | Recommend `rs-issue-fix` when the cause is obvious and low risk, otherwise `rs-issue-analyze`. |

### Do Not Use When（不适用场景）

| Scenario | Route |
|---|---|
| The request is a new capability, not a defect | `rs-feat` |
| The root cause needs tracing before anything is written | `rs-issue-analyze` |
| Root cause and fix direction are already confirmed | `rs-issue-fix` |
| A record must persist but `project/` is not ignored by Git | `rs-onboard` |

## Workflow（工作流程）

```text
┌───────────────────────────┐
│ Ask the six questions     │  one at a time
│ observed / reproduction / │
│ expected / actual /       │
│ where / severity          │
└─────────────┬─────────────┘
              ▼
┌───────────────────────────┐  no reproduction path
│ Structure the evidence    ├────────────────────────► rs-issue-analyze
└─────────────┬─────────────┘
              ▼
┌───────────────────────────┐   not useful
│ Is persistence useful?    ├──────────────► evidence stays in the response
└─────────────┬─────────────┘
              │ requested or needed for handoff
              ▼
┌───────────────────────────┐
│ Append Report section to  │
│ project/issues/{slug}.md  │
└─────────────┬─────────────┘
              ▼
       ┌──────┴───────┐
       ▼              ▼
  rs-issue-fix   rs-issue-analyze
  obvious, low   unclear, risky,
  risk cause     multi-candidate
```

Ask one question at a time:

1. What did you observe?
2. How can it be reproduced?
3. What was expected?
4. What actually happened?
5. Where did it happen?
6. How severe is it?

Then recommend one next step when needed:

- simple, root cause obvious, low risk -> `rs-issue-fix`
- unclear, risky, or multi-candidate -> `rs-issue-analyze`

Communicate the reproduction evidence in the form most useful for the issue.
If a personal record is requested or genuinely useful, preserve the relevant
facts in the existing issue record, but do not require a fixed frontmatter or
response template.

## Usage Example（使用示例）

An illustrative exchange.

Input:

> Clicking Save on the settings page does nothing. Write it up so someone else
> can pick it up.

Output, after the six questions are answered:

> Reproduction evidence for `settings-save-noop`:
> observed — Save leaves the form unchanged; reproduction — open Settings,
> change the display name, click Save; expected — the new name survives a
> reload; actual — the old value returns and no request leaves the page;
> environment — local dev build; severity — the settings flow is blocked.
> Appended as the `Report` section of `project/issues/settings-save-noop.md`
> because another owner continues the work. No cause claimed. Recommended next
> step: `rs-issue-analyze`, since the failure is not visibly narrowed down yet.

## Error Handling（错误处理）

| Error class | Trigger | Handling |
|---|---|---|
| Record write failure | `<personal-root>/project/issues/{slug}.md` cannot be created or updated | Return the reproduction evidence in the response and report that nothing was persisted. |
| Path not writable | The personal root or `project/issues/` cannot be created | Report the exact path, keep the evidence in the response, and never write into team docs. |
| Path not ignored | `project/` exists but Git does not ignore it | Stop before writing and route to `rs-onboard` to fix the ignore rule. |
| Record already exists | An issue record for this slug is present | Append the report section to it; never create a separate report file. |
| Not reproducible | The user cannot state a reproduction path | Record the observation and environment only, mark reproduction unknown, and route to `rs-issue-analyze`. |
| Wrong skill | The request is a new capability, not a defect | Stop and route to `rs-feat`. |

## Rules

- Report symptoms, not guessed causes.
- Do not fix from this skill.
- Do not create a separate report file when the issue record already exists.
- Do not create a personal record merely because this helper ran.
- If it is a new capability request, route to `rs-feat`.
