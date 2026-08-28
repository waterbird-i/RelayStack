# Issue Record Template

Full layout of the single personal issue process record. Read this only when a
record is actually being created or extended:

```text
<personal-root>/project/issues/{slug}.md
```

Append only the sections that are useful, in this order. Omit any section that
has no real content.

```markdown
---
id: {slug}
backlinks:
  - <related reports, analyses, fix notes, handoff snapshots, or owner docs>
---

# {slug}

## Report
### Observed
### Reproduction
### Expected
### Actual
### Environment
### Severity

## Analysis
### Key Locations
### Failure Path
### Root Cause
### Impact
### Fix Options
### Recommended Fix

## Fix
### Changed Files
### Implementation
### Docs Updated
### Skipped
### Next Skill

## Verification
### Reproduction Check
### Regression Checks
### Result
### Remaining Risks
```

Constraints that come with this template:

- The record is personal, ignored by Git, and non-authoritative.
- One issue gets one file; never split report, analysis, or fix into separate
  files.
- `rs-issue-report` owns `Report`, `rs-issue-analyze` owns `Analysis`, and
  `rs-issue-fix` owns `Fix` and `Verification`.
- Do not mass-migrate old records into this shape.
