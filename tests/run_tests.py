#!/usr/bin/env python3
"""Tests for scripts/claim_ledger.py. Run: python3 tests/run_tests.py"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "claim_ledger.py"

passed = 0
failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"ok   {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


def run(cwd, *args):
    proc = subprocess.run([sys.executable, str(SCRIPT), *args],
                          cwd=cwd, capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def main():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        ledger = str(work / "ledger.json")
        artifact = work / "report.txt"
        artifact.write_text("quarterly numbers\n", encoding="utf-8")
        empty = work / "empty.txt"
        empty.write_text("", encoding="utf-8")
        test_out = work / "test-output.txt"
        test_out.write_text("18 passed, 0 failed\n", encoding="utf-8")

        # add + status rules
        code, out, _ = run(work, "add", "--ledger", ledger, "--id", "C1",
                           "--type", "file", "--claim", "Report file written")
        check("add claim", code == 0 and "status=claimed" in out, out)
        code, out, err = run(work, "add", "--ledger", ledger, "--id", "C1",
                             "--claim", "duplicate")
        check("duplicate id is bad input", code == 2 and "duplicate" in err, err)
        code, out, err = run(work, "add", "--ledger", ledger, "--id", "C2",
                             "--claim", "already done", "--status", "verified")
        check("cannot declare verified at add time", code == 2 and "earned" in err, err)
        code, out, err = run(work, "add", "--ledger", ledger, "--claim", "  ")
        check("empty claim is bad input", code == 2, err)
        code, out, err = run(work, "add", "--ledger", ledger, "--claim", "x",
                             "--type", "magic")
        check("unknown claim type is bad input", code == 2, err)

        # the ban: done without evidence is rejected
        code, out, _ = run(work, "done", "--ledger", ledger, "--id", "C1")
        check("done without evidence rejected, exit 1",
              code == 1 and "DONE REJECTED" in out and "status=rejected" in out, out)
        data = json.loads(Path(ledger).read_text(encoding="utf-8"))
        check("rejected status persisted",
              data["claims"][0]["status"] == "rejected", str(data))

        # note-only evidence cannot verify
        code, out, _ = run(work, "attach", "--ledger", ledger, "--id", "C1",
                           "--kind", "note", "--value", "trust me, it works")
        check("attach note warns it is not evidence",
              code == 0 and "not checkable evidence" in out, out)
        code, out, _ = run(work, "done", "--ledger", ledger, "--id", "C1")
        check("done with note only still rejected", code == 1, out)

        # real file evidence verifies, and a rejected claim recovers
        code, out, _ = run(work, "attach", "--ledger", ledger, "--id", "C1",
                           "--kind", "file", "--value", str(artifact))
        check("attach file evidence", code == 0 and "evidence-attached" in out, out)
        code, out, _ = run(work, "done", "--ledger", ledger, "--id", "C1")
        check("done with existing file accepted",
              code == 0 and "DONE accepted" in out and "bytes" in out, out)

        # missing and empty files fail verification
        run(work, "add", "--ledger", ledger, "--id", "C3", "--type", "file",
            "--claim", "Missing file claim")
        run(work, "attach", "--ledger", ledger, "--id", "C3", "--kind", "file",
            "--value", str(work / "nope.txt"))
        code, out, _ = run(work, "verify", "--ledger", ledger, "--id", "C3")
        check("missing file fails verify", code == 1 and "file not found" in out, out)
        run(work, "add", "--ledger", ledger, "--id", "C4", "--type", "document",
            "--claim", "Empty document claim")
        run(work, "attach", "--ledger", ledger, "--id", "C4", "--kind", "file",
            "--value", str(empty))
        code, out, _ = run(work, "verify", "--ledger", ledger, "--id", "C4")
        check("empty file fails verify", code == 1 and "too small" in out, out)

        # min-bytes floor
        run(work, "add", "--ledger", ledger, "--id", "C5", "--type", "file",
            "--claim", "Big enough file claim")
        run(work, "attach", "--ledger", ledger, "--id", "C5", "--kind", "file",
            "--value", str(artifact), "--min-bytes", "100000")
        code, out, _ = run(work, "verify", "--ledger", ledger, "--id", "C5")
        check("min-bytes floor enforced", code == 1 and "too small" in out, out)

        # test evidence: counts parsed, failures reject
        run(work, "add", "--ledger", ledger, "--id", "T1", "--type", "test",
            "--claim", "Test suite passes")
        run(work, "attach", "--ledger", ledger, "--id", "T1", "--kind", "test",
            "--value", str(test_out))
        code, out, _ = run(work, "done", "--ledger", ledger, "--id", "T1")
        check("test output file with 18 passed verifies",
              code == 0 and "18 passed" in out, out)
        run(work, "add", "--ledger", ledger, "--id", "T2", "--type", "test",
            "--claim", "Failing suite claim")
        run(work, "attach", "--ledger", ledger, "--id", "T2", "--kind", "test",
            "--value", "17 passed, 1 failed")
        code, out, _ = run(work, "done", "--ledger", ledger, "--id", "T2")
        check("pasted output with a failure rejected",
              code == 1 and "1 failing" in out, out)
        run(work, "add", "--ledger", ledger, "--id", "T3", "--type", "test",
            "--claim", "Unittest style claim")
        run(work, "attach", "--ledger", ledger, "--id", "T3", "--kind", "test",
            "--value", "Ran 9 tests in 0.1s\n\nOK")
        code, out, _ = run(work, "verify", "--ledger", ledger, "--id", "T3")
        check("unittest Ran/OK output parsed", code == 0 and "9 passed" in out, out)
        run(work, "add", "--ledger", ledger, "--id", "T4", "--type", "test",
            "--claim", "Vague test claim")
        run(work, "attach", "--ledger", ledger, "--id", "T4", "--kind", "test",
            "--value", "looks fine to me")
        code, out, _ = run(work, "verify", "--ledger", ledger, "--id", "T4")
        check("test evidence without pass marker fails", code == 1, out)

        # wrong evidence kind for the claim type does not count
        run(work, "add", "--ledger", ledger, "--id", "W1", "--type", "test",
            "--claim", "File is not test evidence")
        run(work, "attach", "--ledger", ledger, "--id", "W1", "--kind", "file",
            "--value", str(artifact))
        code, out, _ = run(work, "done", "--ledger", ledger, "--id", "W1")
        check("minimum evidence per claim type enforced",
              code == 1 and "needs passing evidence of kind: test" in out, out)

        # URL shape checks (offline: shape only)
        run(work, "add", "--ledger", ledger, "--id", "U1", "--type", "url",
            "--claim", "Page published")
        run(work, "attach", "--ledger", ledger, "--id", "U1", "--kind", "url",
            "--value", "https://example.com/page")
        code, out, _ = run(work, "verify", "--ledger", ledger, "--id", "U1")
        check("well-shaped URL verifies with offline caveat",
              code == 0 and "shape only" in out, out)
        run(work, "add", "--ledger", ledger, "--id", "U2", "--type", "url",
            "--claim", "Bad URL claim")
        run(work, "attach", "--ledger", ledger, "--id", "U2", "--kind", "url",
            "--value", "not a url")
        code, out, _ = run(work, "verify", "--ledger", ledger, "--id", "U2")
        check("malformed URL fails", code == 1 and "whitespace" in out, out)
        run(work, "add", "--ledger", ledger, "--id", "U3", "--type", "url",
            "--claim", "FTP URL claim")
        run(work, "attach", "--ledger", ledger, "--id", "U3", "--kind", "url",
            "--value", "ftp://example.com/file")
        code, out, _ = run(work, "verify", "--ledger", ledger, "--id", "U3")
        check("non-http URL fails", code == 1 and "scheme" in out, out)

        # deployment needs URL and status together
        run(work, "add", "--ledger", ledger, "--id", "D1", "--type", "deployment",
            "--claim", "Site deployed")
        run(work, "attach", "--ledger", ledger, "--id", "D1", "--kind", "url",
            "--value", "https://example.com")
        code, out, _ = run(work, "done", "--ledger", ledger, "--id", "D1")
        check("deployment with URL only rejected", code == 1 and "status" in out, out)
        run(work, "attach", "--ledger", ledger, "--id", "D1", "--kind", "status",
            "--value", "deploy pipeline: successful")
        code, out, _ = run(work, "done", "--ledger", ledger, "--id", "D1")
        check("deployment with URL plus status accepted", code == 0, out)

        # status evidence must name what holds the status
        run(work, "add", "--ledger", ledger, "--id", "S1", "--type", "status",
            "--claim", "CI green claim")
        run(work, "attach", "--ledger", ledger, "--id", "S1", "--kind", "status",
            "--value", "passing")
        code, out, _ = run(work, "verify", "--ledger", ledger, "--id", "S1")
        check("bare status word fails", code == 1 and "only the word" in out, out)
        run(work, "attach", "--ledger", ledger, "--id", "S1", "--kind", "status",
            "--value", "CI checks: passing")
        code, out, _ = run(work, "verify", "--ledger", ledger, "--id", "S1")
        check("named status verifies", code == 0, out)

        # lifecycle: start, reject with reason, report, json
        run(work, "add", "--ledger", ledger, "--id", "L1", "--claim", "Lifecycle claim")
        code, out, _ = run(work, "start", "--ledger", ledger, "--id", "L1")
        check("start marks in-progress", code == 0 and "in-progress" in out, out)
        code, out, _ = run(work, "reject", "--ledger", ledger, "--id", "L1",
                           "--reason", "superseded by a newer claim")
        check("reject with reason", code == 0 and "rejected" in out, out)
        code, out, err = run(work, "reject", "--ledger", ledger, "--id", "L1",
                             "--reason", " ")
        check("reject without reason is bad input", code == 2, err)
        code, out, _ = run(work, "report", "--ledger", ledger)
        check("report table with totals and unverified list",
              code == 0 and "STATUS" in out and "totals:" in out
              and "not verified" in out, out)
        code, out, _ = run(work, "report", "--ledger", ledger, "--json")
        payload = json.loads(out)
        check("report --json parses with counts",
              code == 0 and payload["counts"]["verified"] >= 4, out)
        code, out, _ = run(work, "verify", "--ledger", ledger, "--json")
        payload = json.loads(out)
        check("verify all --json reports per-claim results",
              code == 1 and payload["ok"] is False and len(payload["results"]) >= 10, out)

        # bad input paths
        code, out, err = run(work, "done", "--ledger", ledger, "--id", "NOPE")
        check("unknown claim id is bad input", code == 2 and "unknown claim" in err, err)
        code, out, err = run(work, "attach", "--ledger", ledger, "--id", "C1",
                             "--kind", "vibes", "--value", "good")
        check("unknown evidence kind is bad input", code == 2, err)
        code, out, err = run(work, "report", "--ledger", str(work / "missing.json"))
        check("missing ledger is bad input", code == 2 and "not found" in err, err)
        broken = work / "broken.json"
        broken.write_text("{not json", encoding="utf-8")
        code, out, err = run(work, "report", "--ledger", str(broken))
        check("malformed ledger is bad input", code == 2 and "malformed" in err
              or "cannot read" in err, err)
        code, out, _ = run(work, "add", "--ledger", str(work / "auto.json"),
                           "--claim", "Auto id claim", "--json")
        payload = json.loads(out)
        check("auto id and --json on add",
              code == 0 and payload["claim"]["id"] == "C1", out)

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
