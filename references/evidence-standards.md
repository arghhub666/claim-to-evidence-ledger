# Evidence standards

What counts as checkable evidence, how strong each kind is, and
how to keep a ledger honest. The script enforces the floor; this
reference is the standard a reviewer should hold above the floor.

## The ladder of evidence strength

From weakest to strongest, for the same claim:

1. **A note** ("I checked it, it works"). Context only. The
   ledger accepts notes as attachments but they never verify a
   claim. If a claim rests on a note, it is not done.
2. **A named status** (`CI checks: passing`). A specific,
   falsifiable assertion with a subject. Stronger than a note
   because a reviewer knows exactly what to re-check, weaker
   than an artifact because nothing is attached.
3. **A URL.** Points at something a reviewer can open. Offline
   verification checks shape only, so a URL's real strength
   depends on the reviewer actually opening it.
4. **A file that exists with plausible size.** The artifact
   itself. Strong for "written/produced" claims; says nothing
   about content quality.
5. **Test output with parsed counts.** `24 passed, 0 failed`
   from an output file the test run wrote. The strongest
   everyday evidence for behavior claims, provided the tests
   cover the behavior claimed.

## Rules that keep the ledger honest

- **Match the evidence to the verb.** "Written" needs the file.
  "Passing" needs test output. "Deployed" needs the URL and the
  deploy status. "Fixed" needs the test that failed before and
  passes now, or a file diff plus a test run.
- **Attach the artifact, not a description of it.** A path beats
  a paragraph about the path.
- **Counts beat adjectives.** `24 passed, 0 failed` can be
  checked; "all tests pass" attached as a note cannot. When
  pasting test output, paste the summary line with numbers.
- **One claim, one proof obligation.** "Site deployed and tests
  pass and notes written" is three claims. Split them so each
  can fail on its own evidence.
- **Rejected is information, not shame.** A rejected claim with
  a recorded reason tells the next person exactly what proof is
  missing. Deleting rejected claims destroys that signal; the
  ledger keeps history for this reason.
- **Re-verify before repeating.** Evidence rots: files move,
  links die, statuses change. Run `verify` on the whole ledger
  before a handover report and downgrade anything that no
  longer passes.
- **Never upgrade wording to dodge the gate.** If `done` rejects
  a claim, the fix is evidence, not rephrasing the claim into a
  weaker type. Changing a `deployment` claim to `generic` to
  pass with a URL alone is exactly the failure this skill
  exists to prevent.

## What verification cannot do

The script checks existence, size, parsed counts, and URL shape
offline. It cannot confirm that an external link is live, that a
file's contents are correct, that pasted test output is genuine,
or that a named status matches the real system. Those remain
reviewer responsibilities. The ledger's job is narrower and
still valuable: no claim is called done without pointing at
something a reviewer can check, and the pointing is recorded.
