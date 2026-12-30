#!/usr/bin/env python3
"""Claim-to-Evidence Ledger.

Every "done" claim must point to checkable evidence (a file, test
output, a URL, or a named status) or it is rejected. A claim can only
reach the `verified` status when attached evidence passes the checks
for its claim type. There is no way to mark a claim done on words
alone: the `done` command runs verification and rejects the claim
when the evidence is missing, insufficient, or failing.

Statuses: claimed -> in-progress -> evidence-attached -> verified,
or rejected at any verification step. A rejected claim can recover:
attach better evidence and verify again.

Python 3.8+, standard library only, no network. URL evidence is
checked for shape only (scheme and host); this tool works offline
and cannot confirm that an external link is live or truthful.

Exit codes: 0 ok / verified, 1 verification failed or claim
rejected, 2 bad input.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

STATUSES = ("claimed", "in-progress", "evidence-attached", "verified", "rejected")
CLAIM_TYPES = ("file", "test", "url", "status", "document", "deployment", "generic")
EVIDENCE_KINDS = ("file", "test", "url", "status", "note")

# Minimum verified evidence per claim type. Each entry lists groups;
# every group needs at least one passing evidence item of a listed
# kind. A "note" is context, never checkable evidence, so it appears
# in no group.
MINIMUM_EVIDENCE = {
    "file": [("file",)],
    "document": [("file",)],
    "test": [("test",)],
    "url": [("url",)],
    "status": [("status",)],
    "deployment": [("url",), ("status",)],
    "generic": [("file", "test", "url", "status")],
}

RECOGNIZED_STATUS_WORDS = (
    "passing", "passed", "green", "live", "merged", "published",
    "deployed", "approved", "completed", "complete", "success",
    "successful", "ok", "verified", "released", "accepted",
)


class BadInput(Exception):
    pass


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_ledger(path, create=False):
    p = Path(path)
    if not p.exists():
        if create:
            return {"version": 1, "claims": []}
        raise BadInput(f"ledger not found: {path} (add a claim first to create it)")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BadInput(f"cannot read ledger {path}: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("claims"), list):
        raise BadInput(f"ledger {path} is malformed: expected an object with a 'claims' list")
    for claim in data["claims"]:
        if not isinstance(claim, dict) or "id" not in claim or "claim" not in claim:
            raise BadInput(f"ledger {path} is malformed: every claim needs 'id' and 'claim'")
        claim.setdefault("type", "generic")
        claim.setdefault("status", "claimed")
        claim.setdefault("evidence", [])
        claim.setdefault("history", [])
    return data


def save_ledger(path, data):
    p = Path(path)
    try:
        if p.parent and str(p.parent) not in ("", "."):
            p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        raise BadInput(f"cannot write ledger {path}: {exc}")


def find_claim(data, claim_id):
    for claim in data["claims"]:
        if claim["id"] == claim_id:
            return claim
    raise BadInput(f"unknown claim id: {claim_id}")


def record(claim, event, detail=""):
    claim.setdefault("history", []).append(
        {"at": now_iso(), "event": event, "detail": detail})


# --- evidence checks -------------------------------------------------

def check_file_evidence(item, base_dir):
    value = item["value"]
    path = Path(value)
    candidates = [path] if path.is_absolute() else [Path.cwd() / path, base_dir / path]
    found = next((c for c in candidates if c.exists()), None)
    if found is None:
        return False, f"file not found: {value}"
    if not found.is_file():
        return False, f"not a regular file: {value}"
    size = found.stat().st_size
    minimum = item.get("min_bytes", 1)
    if size < minimum:
        return False, f"file too small: {value} is {size} bytes, need at least {minimum}"
    return True, f"file exists: {value} ({size} bytes)"


def parse_test_counts(text):
    """Return (passed, failed) counts parsed from test output, or (None, None)."""
    passed = failed = None
    m = re.search(r"(\d+)\s+passed", text, re.I)
    if m:
        passed = int(m.group(1))
    m = re.search(r"(\d+)\s+(?:failed|failures?|errors?)", text, re.I)
    if m:
        failed = int(m.group(1))
    if passed is None:
        m = re.search(r"\bOK\s*\((\d+)\s+tests?\)", text, re.I)
        if m:
            passed, failed = int(m.group(1)), 0
    if passed is None:
        m = re.search(r"Ran\s+(\d+)\s+tests?", text, re.I)
        if m and re.search(r"^\s*OK\b", text, re.I | re.M):
            passed, failed = int(m.group(1)), 0
    if passed is None:
        m = re.search(r"(\d+)\s*/\s*(\d+)\s+(?:checks?|tests?)\s+pass", text, re.I)
        if m:
            passed = int(m.group(1))
            failed = int(m.group(2)) - int(m.group(1))
    return passed, failed


def check_test_evidence(item, base_dir):
    value = item["value"]
    path = Path(value)
    candidates = [path] if path.is_absolute() else [Path.cwd() / path, base_dir / path]
    found = next((c for c in candidates if c.is_file()), None)
    # A value that names an existing file is read; anything else is
    # treated as pasted test output text.
    text = found.read_text(encoding="utf-8", errors="replace") if found else value
    source = f"file {value}" if found else "pasted text"
    passed, failed = parse_test_counts(text)
    if failed:
        return False, f"test output ({source}) reports {failed} failing"
    if passed is not None:
        if passed > 0:
            return True, f"test output ({source}): {passed} passed, 0 failed"
        return False, f"test output ({source}) reports 0 passed"
    if re.search(r"\b(fail|failed|failure|error)\b", text, re.I):
        return False, f"test output ({source}) mentions failure and no pass count"
    if re.search(r"\b(pass|passed|passing|ok)\b", text, re.I):
        return True, f"test output ({source}) contains a pass marker, no failure marker"
    return False, f"test output ({source}) contains no pass marker or pass count"


def check_url_evidence(item, base_dir):
    value = item["value"].strip()
    if any(ch.isspace() for ch in value):
        return False, f"URL contains whitespace: {value!r}"
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https"):
        return False, f"URL scheme must be http or https: {value!r}"
    host = parsed.hostname or ""
    if not host or ("." not in host and host != "localhost"):
        return False, f"URL has no plausible host: {value!r}"
    return True, (f"URL shape ok: {value} "
                  "(shape only; offline check cannot confirm the link is live)")


def check_status_evidence(item, base_dir):
    value = item["value"].strip()
    lowered = value.lower()
    hit = next((w for w in RECOGNIZED_STATUS_WORDS
                if re.search(r"\b" + re.escape(w) + r"\b", lowered)), None)
    if hit is None:
        return False, (f"status evidence names no recognized status word "
                       f"({', '.join(RECOGNIZED_STATUS_WORDS)}): {value!r}")
    if len(value) < len(hit) + 3:
        return False, (f"status evidence is only the word {hit!r}; "
                       "name what holds that status, e.g. 'CI: passing'")
    return True, f"status evidence names a recognized status: {value!r}"


def check_note_evidence(item, base_dir):
    return False, "a note is context, not checkable evidence"


CHECKERS = {
    "file": check_file_evidence,
    "test": check_test_evidence,
    "url": check_url_evidence,
    "status": check_status_evidence,
    "note": check_note_evidence,
}


def verify_claim(claim, base_dir):
    """Check every evidence item and the minimum for the claim type.

    Returns (ok, checks, problems). Pure: does not mutate the claim.
    """
    checks = []
    for item in claim.get("evidence", []):
        kind = item.get("kind", "")
        checker = CHECKERS.get(kind)
        if checker is None:
            checks.append({"kind": kind, "value": item.get("value", ""),
                           "ok": False, "detail": f"unknown evidence kind: {kind!r}"})
            continue
        ok, detail = checker(item, base_dir)
        checks.append({"kind": kind, "value": item.get("value", ""),
                       "ok": ok, "detail": detail})
    problems = []
    claim_type = claim.get("type", "generic")
    groups = MINIMUM_EVIDENCE.get(claim_type)
    if groups is None:
        problems.append(f"unknown claim type: {claim_type!r}")
        groups = []
    passing_kinds = {c["kind"] for c in checks if c["ok"]}
    for group in groups:
        if not passing_kinds.intersection(group):
            problems.append(
                f"claim type '{claim_type}' needs passing evidence of kind: "
                + " or ".join(group))
    if not claim.get("evidence"):
        problems.append("no evidence attached at all")
    return (not problems), checks, problems


def apply_verification(claim, base_dir, done_attempt=False):
    ok, checks, problems = verify_claim(claim, base_dir)
    if ok:
        claim["status"] = "verified"
        record(claim, "verified", "; ".join(c["detail"] for c in checks if c["ok"]))
    else:
        claim["status"] = "rejected"
        verb = "done claim rejected" if done_attempt else "verification failed"
        record(claim, "rejected", verb + ": " + "; ".join(problems))
    return ok, checks, problems


# --- output ----------------------------------------------------------

def emit(args, payload, human_lines):
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2))
    else:
        for line in human_lines:
            print(line)


def claim_payload(claim):
    return {
        "id": claim["id"],
        "claim": claim["claim"],
        "type": claim.get("type", "generic"),
        "status": claim.get("status", "claimed"),
        "evidence": claim.get("evidence", []),
    }


# --- commands --------------------------------------------------------

def cmd_add(args):
    text = (args.claim or "").strip()
    if not text:
        raise BadInput("claim text must not be empty")
    if args.type not in CLAIM_TYPES:
        raise BadInput(f"unknown claim type: {args.type} (choose from {', '.join(CLAIM_TYPES)})")
    if args.status not in ("claimed", "in-progress"):
        raise BadInput(
            f"a new claim starts as 'claimed' or 'in-progress', not {args.status!r}: "
            "'verified' is earned through evidence, never declared")
    data = load_ledger(args.ledger, create=True)
    claim_id = args.id or f"C{len(data['claims']) + 1}"
    if any(c["id"] == claim_id for c in data["claims"]):
        raise BadInput(f"duplicate claim id: {claim_id}")
    claim = {"id": claim_id, "claim": text, "type": args.type,
             "status": args.status, "evidence": [], "history": []}
    record(claim, "added", f"type={args.type}")
    data["claims"].append(claim)
    save_ledger(args.ledger, data)
    emit(args, {"ok": True, "claim": claim_payload(claim)},
         [f"added {claim_id} [{args.type}] status={args.status}: {text}",
          "next: attach checkable evidence, then verify. 'done' without "
          "evidence will be rejected."])
    return 0


def cmd_start(args):
    data = load_ledger(args.ledger)
    claim = find_claim(data, args.id)
    if claim["status"] == "verified":
        raise BadInput(f"claim {args.id} is already verified; add a new claim instead")
    claim["status"] = "in-progress"
    record(claim, "in-progress")
    save_ledger(args.ledger, data)
    emit(args, {"ok": True, "claim": claim_payload(claim)},
         [f"{args.id} status=in-progress: {claim['claim']}"])
    return 0


def cmd_attach(args):
    if args.kind not in EVIDENCE_KINDS:
        raise BadInput(f"unknown evidence kind: {args.kind} "
                       f"(choose from {', '.join(EVIDENCE_KINDS)})")
    value = (args.value or "").strip()
    if not value:
        raise BadInput("evidence value must not be empty")
    if args.min_bytes is not None and args.min_bytes < 0:
        raise BadInput("--min-bytes must be zero or more")
    data = load_ledger(args.ledger)
    claim = find_claim(data, args.id)
    item = {"kind": args.kind, "value": value}
    if args.kind == "file" and args.min_bytes is not None:
        item["min_bytes"] = args.min_bytes
    if args.note:
        item["note"] = args.note
    claim.setdefault("evidence", []).append(item)
    if claim["status"] in ("claimed", "in-progress", "rejected"):
        claim["status"] = "evidence-attached"
    record(claim, "evidence-attached", f"{args.kind}: {value}")
    save_ledger(args.ledger, data)
    lines = [f"attached {args.kind} evidence to {args.id}: {value}",
             f"{args.id} status={claim['status']} (not verified yet; run verify)"]
    if args.kind == "note":
        lines.append("warning: a note is context, not checkable evidence; "
                     "it cannot verify a claim on its own")
    emit(args, {"ok": True, "claim": claim_payload(claim)}, lines)
    return 0


def cmd_verify(args):
    data = load_ledger(args.ledger)
    base_dir = Path(args.ledger).resolve().parent
    if args.id:
        targets = [find_claim(data, args.id)]
    else:
        targets = data["claims"]
        if not targets:
            raise BadInput("ledger has no claims to verify")
    results = []
    all_ok = True
    lines = []
    for claim in targets:
        ok, checks, problems = apply_verification(claim, base_dir)
        all_ok = all_ok and ok
        results.append({"id": claim["id"], "status": claim["status"],
                        "ok": ok, "checks": checks, "problems": problems})
        lines.append(f"{claim['id']} [{claim.get('type', 'generic')}] "
                     f"status={claim['status']}: {claim['claim']}")
        for check in checks:
            mark = "ok " if check["ok"] else "BAD"
            lines.append(f"  [{mark}] {check['kind']}: {check['detail']}")
        for problem in problems:
            lines.append(f"  problem: {problem}")
    save_ledger(args.ledger, data)
    emit(args, {"ok": all_ok, "results": results}, lines)
    return 0 if all_ok else 1


def cmd_done(args):
    """The ban: 'done' is verified evidence or it is rejected."""
    data = load_ledger(args.ledger)
    claim = find_claim(data, args.id)
    base_dir = Path(args.ledger).resolve().parent
    ok, checks, problems = apply_verification(claim, base_dir, done_attempt=True)
    save_ledger(args.ledger, data)
    if ok:
        lines = [f"DONE accepted: {args.id} status=verified: {claim['claim']}"]
        lines += [f"  evidence: {c['detail']}" for c in checks if c["ok"]]
    else:
        lines = [f"DONE REJECTED: {args.id} status=rejected: {claim['claim']}",
                 "a 'done' claim without passing checkable evidence is not accepted:"]
        lines += [f"  problem: {p}" for p in problems]
        lines += [f"  [{ 'ok ' if c['ok'] else 'BAD'}] {c['kind']}: {c['detail']}"
                  for c in checks]
        lines.append("attach evidence that meets the minimum for this claim "
                     "type, then run done again")
    emit(args, {"ok": ok, "id": args.id, "status": claim["status"],
                "checks": checks, "problems": problems}, lines)
    return 0 if ok else 1


def cmd_reject(args):
    reason = (args.reason or "").strip()
    if not reason:
        raise BadInput("reject needs a --reason")
    data = load_ledger(args.ledger)
    claim = find_claim(data, args.id)
    claim["status"] = "rejected"
    record(claim, "rejected", reason)
    save_ledger(args.ledger, data)
    emit(args, {"ok": True, "claim": claim_payload(claim)},
         [f"{args.id} status=rejected: {reason}"])
    return 0


def cmd_report(args):
    data = load_ledger(args.ledger)
    claims = data["claims"]
    counts = {status: 0 for status in STATUSES}
    for claim in claims:
        counts[claim.get("status", "claimed")] = \
            counts.get(claim.get("status", "claimed"), 0) + 1
    if args.json:
        print(json.dumps({"ok": True, "counts": counts,
                          "claims": [claim_payload(c) for c in claims]}, indent=2))
        return 0
    if not claims:
        print("ledger is empty: no claims recorded")
        return 0
    rows = []
    for claim in claims:
        evidence = claim.get("evidence", [])
        kinds = ",".join(sorted({e.get("kind", "?") for e in evidence})) or "-"
        rows.append((claim["id"], claim.get("type", "generic"),
                     claim.get("status", "claimed"),
                     f"{len(evidence)} ({kinds})", claim["claim"]))
    widths = [max(len(str(r[i])) for r in rows + [("ID", "TYPE", "STATUS", "EVIDENCE", "CLAIM")])
              for i in range(4)]
    header = ("ID", "TYPE", "STATUS", "EVIDENCE", "CLAIM")
    print(" | ".join(header[i].ljust(widths[i]) for i in range(4)) + " | CLAIM")
    print("-+-".join("-" * widths[i] for i in range(4)) + "-+------")
    for row in rows:
        print(" | ".join(str(row[i]).ljust(widths[i]) for i in range(4))
              + " | " + row[4])
    print()
    print("totals: " + ", ".join(f"{s}={counts[s]}" for s in STATUSES))
    unverified = [c["id"] for c in claims if c.get("status") != "verified"]
    if unverified:
        print("not verified (do not report as done): " + ", ".join(unverified))
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="claim_ledger.py",
        description="Claim-to-Evidence Ledger: no 'done' without checkable evidence.")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p):
        p.add_argument("--ledger", default="ledger.json",
                       help="ledger JSON file (default: ledger.json)")
        p.add_argument("--json", action="store_true", help="machine-readable output")

    p = sub.add_parser("add", help="add a claim (starts claimed or in-progress)")
    common(p)
    p.add_argument("--id", help="claim id (default: C1, C2, ...)")
    p.add_argument("--claim", required=True, help="the claim text")
    p.add_argument("--type", default="generic",
                   help="claim type: " + ", ".join(CLAIM_TYPES))
    p.add_argument("--status", default="claimed",
                   help="claimed or in-progress only; verified is earned")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("start", help="mark a claim in-progress")
    common(p)
    p.add_argument("--id", required=True)
    p.set_defaults(func=cmd_start)

    p = sub.add_parser("attach", help="attach evidence to a claim")
    common(p)
    p.add_argument("--id", required=True)
    p.add_argument("--kind", required=True,
                   help="evidence kind: " + ", ".join(EVIDENCE_KINDS))
    p.add_argument("--value", required=True,
                   help="file path, test output file or pasted text, URL, "
                        "status text, or note text")
    p.add_argument("--min-bytes", type=int, default=None,
                   help="for file evidence: minimum size in bytes (default 1)")
    p.add_argument("--note", default=None, help="optional context for this evidence")
    p.set_defaults(func=cmd_attach)

    p = sub.add_parser("verify", help="verify one claim, or all with no --id")
    common(p)
    p.add_argument("--id", default=None)
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("done", help="claim done: verified by evidence or rejected")
    common(p)
    p.add_argument("--id", required=True)
    p.set_defaults(func=cmd_done)

    p = sub.add_parser("reject", help="reject a claim with a reason")
    common(p)
    p.add_argument("--id", required=True)
    p.add_argument("--reason", required=True)
    p.set_defaults(func=cmd_reject)

    p = sub.add_parser("report", help="print the ledger table")
    common(p)
    p.set_defaults(func=cmd_report)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except BadInput as exc:
        if getattr(args, "json", False):
            print(json.dumps({"ok": False, "error": str(exc)}))
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
