# postfiatd ledger entry / SLE types and directory nodes

Technical analysis of `LedgerEntryType` / SLE formats, keylets, owner
directories, and book directories at pinned upstream commit
`0085a1ff885d6a446369cf73a4430f75af22be55`, with a synthetic standard-library harness (it does not execute
postfiatd).

Run:

```bash
python3 evidence/2026-12-27-accountstate/harness/model.py
bash evidence/2026-12-27-accountstate/scripts/verify-upstream-pin.sh /path/to/upstream
cd evidence/2026-12-27-accountstate && sha256sum -c MANIFEST.sha256
```

See `evidence/2026-12-27-accountstate/REPORT.md` and `ci-evidence.md`.
