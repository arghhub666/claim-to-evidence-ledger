---
name: claim-to-evidence-ledger
description: Claim-to-Evidence Ledger for agents and teams whose "done" claims need proof. Records each claim in a ledger with a status (claimed, in-progress, evidence-attached, verified, rejected), requires checkable evidence per claim type (file, test output, URL, named status), verifies evidence locally (file exists and size, test pass/fail counts parsed, URL shape), and rejects any "done" claim that lacks passing evidence. Use when reporting work as finished, auditing an agent's completion claims, gating a release checklist, or whenever "done", "shipped", "fixed", or "passing" must point at something a reviewer can check.
---

# Claim-to-Evidence Ledger

The rule this skill enforces: **every "done" claim must point to
checkable evidence, or it is rejected.** Not a summary, not "trust
me", not a note saying it works. A file that exists, test output
with a pass count, a URL, a named status. If the evidence is
missing, insufficient for the claim type, or failing, the claim is
marked `rejected` and must not be reported as done.

## Status levels

| Status | Meaning |
| --- | --- |
| `claimed` | The claim is recorded. Nothing is proven. |
| `in-progress` | Work has started. Nothing is proven. |
| `evidence-attached` | Evidence is attached but not yet verified. |
| `verified` | Evidence passed the checks for the claim type. This is the only status that may be reported as "done". |
| `rejected` | Verification failed, a "done" attempt lacked passing evidence, or a reviewer rejected it with a reason. Recoverable: attach better evidence and verify again. |

There is deliberately no way to declare `verified` directly.
Adding a claim with `--status verified` is bad input; the status
is earned through the `verify` or `done` command.

## Minimum evidence per claim type

| Claim type | Minimum passing evidence |
| --- | --- |
| `file` | 1 file evidence: the file exists and is at least 1 byte (or `--min-bytes`) |
| `document` | 1 file evidence, same checks as `file` |
| `test` | 1 test evidence: output parses to passed > 0 and failed = 0, or contains a pass marker and no failure marker |
| `url` | 1 URL evidence: http/https scheme and a plausible host (shape only, see Limits) |
| `status` | 1 status evidence naming what holds a recognized status, e.g. `CI checks: passing` |
| `deployment` | 1 URL evidence **and** 1 status evidence, both passing |
| `generic` | 1 passing evidence of any checkable kind (file, test, URL, status) |

A `note` evidence item is context for a human reviewer. It is
never checkable evidence and can never verify a claim on its own.
Evidence of the wrong kind does not count toward the minimum: a
file does not prove a test claim, a URL does not prove a
deployment without its status.

## Verification checks

`scripts/claim_ledger.py` (Python 3.8+, standard library only)
checks each attached item:

- **File:** the path exists (relative to the working directory or
  the ledger file), is a regular file, and meets the size floor.
  A missing or empty file fails.
- **Test:** the value is read as a file when it names an existing
  file, otherwise treated as pasted output. Pass/fail counts are
  parsed from common shapes (`24 passed, 0 failed`,
  `Ran 9 tests ... OK`, `OK (9 tests)`, `9/9 tests pass`). Any
  reported failure rejects the evidence. Output with no pass
  marker and no pass count fails.
- **URL:** whitespace, a non-http(s) scheme, or a host without a
  dot (other than `localhost`) fails. Passing means the shape is
  plausible, nothing more.
- **Status:** the text must contain a recognized status word
  (passing, live, merged, published, deployed, approved,
  successful, released, and similar) and name what holds that
  status. A bare `passing` fails.

## When to use it

- An agent or teammate reports work finished and a reviewer wants
  proof before accepting it.
- A release or handover checklist where each item needs evidence,
  not a checkbox ticked from memory.
- Auditing a batch of completion claims: verify all, read the
  report, and only the `verified` rows may be repeated as done.
- Any workflow where "done", "shipped", "fixed", or "passing" has
  been said too easily before.

## Workflow

1. **Record the claim before or as work starts**, with the type
   that matches how it will be proven:

   ```bash
   python3 scripts/claim_ledger.py add --id C1 --type file \
     --claim "Release notes written to notes.txt"
   python3 scripts/claim_ledger.py start --id C1   # optional
   ```

2. **Attach evidence as it is produced.** Attach the artifact,
   the test output file, the URL, the named status:

   ```bash
   python3 scripts/claim_ledger.py attach --id C1 --kind file --value notes.txt
   python3 scripts/claim_ledger.py attach --id T1 --kind test --value test-output.txt
   ```

3. **Claim done through the gate, never around it:**

   ```bash
   python3 scripts/claim_ledger.py done --id C1
   ```

   Exit code 0 and `DONE accepted` means the evidence passed.
   Exit code 1 and `DONE REJECTED` means the claim is now
   `rejected` with the problems listed; fix the evidence, not the
   wording, and run `done` again.

4. **Report from the ledger, not from memory:**

   ```bash
   python3 scripts/claim_ledger.py report
   python3 scripts/claim_ledger.py verify          # re-check every claim
   python3 scripts/claim_ledger.py report --json   # for CI or another tool
   ```

   In your own summary, repeat only `verified` claims as done.
   Name the others by their real status (`in-progress`,
   `rejected`, and why). The report prints the not-verified list
   for exactly this.

5. **Reject explicitly when a reviewer knows better:**
   `reject --id C1 --reason "..."` records the reason in the
   claim history. Every transition is kept in the ledger history.

## Examples

A "done" claim with no evidence is rejected, then accepted once
real evidence is attached (real run, see `demo-run.md`):

```text
$ python3 scripts/claim_ledger.py done --id C1
DONE REJECTED: C1 status=rejected: Release notes written to notes.txt
a 'done' claim without passing checkable evidence is not accepted:
  problem: claim type 'file' needs passing evidence of kind: file
  problem: no evidence attached at all
(exit code 1)

$ python3 scripts/claim_ledger.py attach --id C1 --kind file --value notes.txt
$ python3 scripts/claim_ledger.py done --id C1
DONE accepted: C1 status=verified: Release notes written to notes.txt
  evidence: file exists: notes.txt (20 bytes)
(exit code 0)
```

A deployment claim with only a URL is rejected because the
minimum for `deployment` is a URL plus a named status. Worked
examples ship in `examples/`: a sample session, sample test
output, and a claim-type cheat sheet. Background and stricter
evidence standards are in `references/evidence-standards.md` and
`references/claim-types.md`.

## Limits

- **Offline by design.** The script makes no network requests, so
  it cannot verify the truth of external links: URL evidence is
  checked for shape only. A well-shaped URL to a dead or wrong
  page still passes. Pair URL evidence with a status a human or
  another tool confirmed, or check the link yourself.
- **Evidence is checked for existence and shape, not meaning.**
  A non-empty file proves a file exists, not that its contents
  are correct. Test output proves the output says what it says,
  not that the tests were the right tests. Reviewers still read.
- **Pasted test output can be fabricated.** Prefer attaching the
  output file your test run actually wrote, and re-run tests when
  the stakes justify it.
- **Status evidence is a named assertion**, checked for a
  recognized word and a subject, not against the real system.
  `CI checks: passing` is only as true as whoever recorded it.
- One ledger file, plain JSON, no locking: two writers editing
  the same ledger at once can overwrite each other. Use one
  ledger per task or per reviewer when that matters.

## Troubleshooting

- **`DONE REJECTED ... needs passing evidence of kind: test`** —
  the claim type's minimum is not met. Attach evidence of the
  named kind; evidence of other kinds does not substitute.
- **`file not found`** — paths resolve relative to the working
  directory first, then the ledger file's directory. Attach the
  path as it exists from where you run the command, or use an
  absolute path.
- **`test output ... contains no pass marker`** — attach the real
  output file or paste output that includes a pass count or pass
  marker. "Looks fine" is a note, not evidence.
- **`status evidence is only the word ...`** — name the subject:
  `deploy pipeline: successful`, not just `successful`.
- **Exit code 2** — bad input: unknown claim id, duplicate id,
  unknown type or kind, empty claim, malformed ledger JSON, or
  trying to declare `verified` at add time. The message says
  which.
- **A claim verified yesterday now fails `verify`** — the
  evidence changed or vanished (file deleted, output replaced).
  That is the ledger doing its job; restore the evidence or
  downgrade the claim in your report.

## Permissions

The script reads and writes only the ledger JSON file you name
(`--ledger`, default `ledger.json`), reads files you attach as
evidence to check existence, size, and test-output text, and
writes nothing else. It runs no subprocesses, makes no network
requests, needs no API keys, and collects no telemetry. Exit
codes: 0 ok or verified, 1 verification failed or claim rejected,
2 bad input. `--json` is available on every command.
