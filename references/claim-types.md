# Claim types and their minimum evidence

Choose the claim type by how the claim will be proven, not by
how it sounds. The minimum is enforced by
`scripts/claim_ledger.py`; attaching more evidence than the
minimum is always allowed and often wise.

| Claim type | Use for | Minimum passing evidence | Example claim |
| --- | --- | --- | --- |
| `file` | Artifacts produced: reports, exports, builds, images | 1 file evidence (exists, size floor met) | "Export written to out/report.csv" |
| `document` | Written deliverables: docs, notes, specs | 1 file evidence (exists, size floor met) | "Migration guide drafted" |
| `test` | Behavior claims: passing, fixed, no regressions | 1 test evidence (passed > 0, failed = 0) | "Parser test suite passes" |
| `url` | Published pages, posts, listings, PRs | 1 URL evidence (http/https, plausible host) | "Announcement page published" |
| `status` | States held by another system: CI, review, approval | 1 status evidence naming the subject | "CI checks green on the branch" |
| `deployment` | Anything shipped to a reachable place | 1 URL evidence **and** 1 status evidence | "Site deployed to production" |
| `generic` | Claims that fit none of the above | 1 passing evidence of any checkable kind | "Backup snapshot taken" |

## Choosing well

- A `generic` claim with a note attached still cannot verify;
  generic lowers the kind requirement, not the checkability
  requirement.
- Prefer the specific type over `generic`. A `test` claim
  cannot be satisfied by attaching a file, which is the point:
  the type records what proof was promised.
- `deployment` is deliberately the strictest everyday type. A
  URL alone proves an address exists on paper; the status
  records that something actually shipped there.
- Use `--min-bytes` on file evidence when an empty or stub file
  would be a false proof, for example a report that must contain
  real rows or an export that must not be a header alone.
- When a claim needs two different proofs that are not the
  deployment pair (a file and a test run, say), split it into
  two claims or attach both and let the stricter type govern.
