# Claim cheat sheet

Copy-ready claim shapes. Replace the values, keep the types
honest: the type is the proof you are promising.

```bash
# A produced artifact
python3 scripts/claim_ledger.py add --id C1 --type file \
  --claim "Export written to out/report.csv"
python3 scripts/claim_ledger.py attach --id C1 --kind file \
  --value out/report.csv --min-bytes 200
python3 scripts/claim_ledger.py done --id C1

# A behavior claim, proven by the test run's own output file
python3 scripts/claim_ledger.py add --id T1 --type test \
  --claim "Parser test suite passes"
python3 scripts/claim_ledger.py attach --id T1 --kind test \
  --value test-output.txt
python3 scripts/claim_ledger.py done --id T1

# A published page (URL shape checked offline; open it yourself)
python3 scripts/claim_ledger.py add --id U1 --type url \
  --claim "Announcement page published"
python3 scripts/claim_ledger.py attach --id U1 --kind url \
  --value https://example.com/announcement
python3 scripts/claim_ledger.py done --id U1

# A deployment needs the address and the shipping status
python3 scripts/claim_ledger.py add --id D1 --type deployment \
  --claim "Site deployed to production"
python3 scripts/claim_ledger.py attach --id D1 --kind url \
  --value https://example.com
python3 scripts/claim_ledger.py attach --id D1 --kind status \
  --value "deploy pipeline: successful"
python3 scripts/claim_ledger.py done --id D1

# Before any handover report: re-check everything, then report
python3 scripts/claim_ledger.py verify
python3 scripts/claim_ledger.py report
```

Only rows with status `verified` may be reported as done. Every
other row is reported by its real status, with the reason.
