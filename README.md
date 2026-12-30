# Claim-to-Evidence Ledger

[![CI](https://github.com/arghhub666/claim-to-evidence-ledger/actions/workflows/ci.yml/badge.svg)](https://github.com/arghhub666/claim-to-evidence-ledger/actions/workflows/ci.yml)
![License: MIT](https://img.shields.io/badge/license-MIT-blue)
![Python 3 stdlib only](https://img.shields.io/badge/python-3%20stdlib%20only-teal)
![Price: Free](https://img.shields.io/badge/price-free-green)
![Tests: 37 passing](https://img.shields.io/badge/tests-37%20passing-brightgreen)

**No "done" without proof.** Every completion claim is recorded
in a ledger with a type and a status, must point to checkable
evidence, and is rejected when the evidence is missing,
insufficient, or failing.

Statuses: `claimed` → `in-progress` → `evidence-attached` →
`verified`, or `rejected` with the reason recorded. Only
`verified` may be reported as done, and it is earned through
evidence, never declared.

## What it does

- **Minimum evidence per claim type** — `file`/`document` need a
  file that exists and meets a size floor; `test` needs output
  that parses to passed > 0 and failed = 0; `url` needs a
  well-shaped http/https URL; `status` needs a named subject
  holding a recognized status; `deployment` needs a URL **and**
  a status; `generic` needs any one checkable kind. A note is
  context, never evidence.
- **The `done` gate** — run `done` and the claim is accepted as
  verified with its evidence listed, or rejected with the
  problems named. Unsupported "done" does not pass.
- **Local verification** — file existence and size, test
  pass/fail count parsing (common pytest and unittest shapes),
  URL shape, named-status words. Fully offline, no network.
- **Report** — ledger table with totals and an explicit
  not-verified list, so handovers repeat only verified claims
  as done. `--json` on every command; exit codes 0 ok/verified,
  1 verification failed or claim rejected, 2 bad input.

## Quick start

```bash
python3 scripts/claim_ledger.py add --id C1 --type file \
  --claim "Release notes written to notes.txt"
python3 scripts/claim_ledger.py done --id C1        # rejected: no evidence, exit 1
python3 scripts/claim_ledger.py attach --id C1 --kind file --value notes.txt
python3 scripts/claim_ledger.py done --id C1        # accepted: verified, exit 0
python3 scripts/claim_ledger.py report
python3 tests/run_tests.py                          # 37 checks
```

Python 3.8+, standard library only, no network. Permissions:
reads and writes only the ledger JSON file you name, and reads
files you attach as evidence. No subprocesses, no telemetry.

## Honest limits

Verification is offline and checks existence and shape, not
meaning. URL evidence is shape only; the truth of external links
cannot be verified offline, and a well-shaped URL to a dead page
still passes. A non-empty file proves existence, not
correctness. Pasted test output can be fabricated. Status
evidence is a named assertion checked for form, not against the
real system. The ledger is one plain JSON file with no locking.

The script was tested locally with Python 3 (37 tests passing).
The SKILL.md instructions are adaptable to Claude, ChatGPT,
Cursor, Codex, Gemini, Copilot, Windsurf, and other
SKILL.md-based agents that can run a local script; it has not
been run inside each of those products.

## License

MIT. Free to use.

## Agensi

Listed on Agensi: https://agensi.io/skills/claim-to-evidence-ledger (pending review at the time of publishing; the page goes live once approved).
