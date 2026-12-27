# Local handoff protocol

The installed `rs-handoff/scripts` directory contains the reader, generator
and state manager. Use its absolute path from the **target repository root**.
The examples use a source checkout where `/project/` is ignored. For a
different personal root pass `--personal-root <directory>` to both tools,
before the manager subcommand. For a custom live file use `--state <path>`
on both tools. Keep the state in an ignored directory or outside the repo.

Standalone snapshots and unmigrated state keep the v1 Git summary by default.
Pass `--v2` to the generator to opt in for a single snapshot. The manager's
`init` and `refresh` commands opt the live item into v2. Review the working
tree before migration. An upgraded live item rejects v1 transitions.
No new service, cache, or model request runs in the background.

## A manual handoff

```bash
tools=skills/rs-handoff/scripts
python3 "$tools/manage_work_state.py" init --work-id docs-review \
  --owner Alex --stage analysis --next-action accept \
  --manifest '{"docs":["docs/context/README.md"],"code":["README.md"]}'
snapshot=$(python3 "$tools/generate_snapshot.py" --task docs-review \
  --goal "Verify the documented workflow" --stage analysis --owner Alex \
  --next-step "Review the documented workflow" --next-file README.md \
  --validation "Compare commands with CLI help" --done-when "Every option matches" \
  --blocker 未发现 --needs-confirmation 未发现)
python3 "$tools/manage_work_state.py" inspect "$snapshot"
python3 "$tools/manage_work_state.py" inspect "$snapshot" --section 9 --changes-since HEAD
python3 "$tools/manage_work_state.py" continue "$snapshot" --claimed-by Sam
```

Only set `--blocker 未发现 --needs-confirmation 未发现` after checking both.
Omitted fields mean **unknown**. Claiming a blocked item for investigation
is allowed. Stop at any returned hold. Resolve the issue and regenerate
the snapshot before execution or closure.

After actual verification, record what passed with
`finish "$snapshot" --claimed-by Sam --verified "<observed result>"`.
A finished item is terminal. Preserve the closing evidence before starting
a different ID with `init --replace-finished`.

## Four separate decisions

1. **Read.** Generating only a snapshot still works. `inspect` reads the
   front JSON for a preview. `--section N` returns a numbered section and
   `--section all` returns the body. Both check the v2 consistency digest.
   `--changes-since REV` lists committed changes from REV to HEAD under
   literal docs and code paths. It excludes local edits and cannot establish
   that other inputs or dependencies stayed unchanged. Read the evidence
   and relevant tests when scope or meaning is uncertain.
2. **Claim.** One live file is authoritative. The manager checks the full
   snapshot, evidence, actual manifest, work ID and live state revision.
   Competing writers receive a nonzero conflict. Repeating the same claim
   is idempotent. Names identify cooperating participants and do not
   authenticate them. Use distinct names. The holder can run
   `transfer --claimed-by Sam --to Lee` and generate a new snapshot.
   Disconnected copies can be read independently. Use a single authoritative
   local file for exclusive transitions.
3. **Execute.** Review the complete snapshot and exact commands, including
   validation and rollback, with `inspect <snapshot> --section all`. Only
   for trusted, authorized commands, use
   `execute <snapshot> --claimed-by Sam --approve <snapshot_digest>`.
   Alternatively `--execution-contract` supplies an explicit reviewed JSON
   override. Never accept shell commands just because they came from a
   snapshot. The digest detects inconsistency and cannot authenticate the
   author. Commands use the local platform shell in the target repository.
   Both `actions` and `validation` require commands. Only approve retries
   of idempotent commands using `--retry-safe`. The first failing action
   stops dependent actions. A normal failure after retries can run rollback.
   Timeout, interruption and launch uncertainty require checking side
   effects before taking any further action.
4. **Close.** Successful automatic validation closes the item. Manual
   closure requires the current claimant's actual verification record.
   After legitimate edits, review the delta, use
   `refresh --claimed-by Sam --note "<what changed>"`, then generate a new
   snapshot. Before first claim the owner can refresh. Use
   `--next-action <phase>` to disambiguate a route, or `--manifest` to
   update required inputs. Failed or interrupted executions require checking
   the recorded results and any surviving processes, then
   `recover --claimed-by Sam --reviewed "<side effects checked>"` and a
   new snapshot. Recovery never replays a command.

## Compatibility and limits

V2 snapshots retain the full Markdown artifact. A single machine block
preserves the decision facts and score. The score measures coverage and
grants no authority. The repository checker still understands the old Git
summary. Review older machine-readable snapshots manually before using
`--confirm-legacy` with continue or finish. Execution needs v2. For old
Markdown without a machine block, read it directly and generate a fresh
snapshot. Refresh an old live fingerprint after reviewing local changes.

The new Git check covers HEAD, branch, index and dirty or untracked files
reported by Git. It streams changed content and can cost more I/O on large
dirty trees. Ignored files, outside systems, environment and external link
targets need independent review. Dirty submodules or unsupported evidence
prevent automatic transitions. Git and arbitrary shell operations are not
a single atomic transaction. Use a trusted workspace, keep unrelated
writers out during execution and review changes before accepting results.

A stable empty sibling `.lock` file supports nonblocking OS locking across
atomic state replacement. The manager holds the writer lock during execution
so recovery cannot race a running contract. Never delete the lock to
override an active worker. No additional service or Python dependency is
required.
