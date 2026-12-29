#!/usr/bin/env bash
# Verify pinned upstream file hashes. Usage: bash verify-upstream-pin.sh [UPSTREAM_DIR]
# Pinned commit: 0085a1ff885d6a446369cf73a4430f75af22be55
set -u
UP="${1:-${UPSTREAM_DIR:-}}"
if [ -z "$UP" ] || [ ! -d "$UP" ]; then
  echo "SKIP upstream directory not provided; pinned commit 0085a1ff885d6a446369cf73a4430f75af22be55"
  exit 0
fi
fail=0
check() {
  exp="$1"; rel="$2"
  if [ ! -f "$UP/$rel" ]; then echo "MISSING $rel"; fail=1; return; fi
  got="$(sha256sum "$UP/$rel" | awk '{print $1}')"
  if [ "$got" = "$exp" ]; then echo "OK $rel $got"; else echo "MISMATCH $rel expected=$exp got=$got"; fail=1; fi
}
check 8124fc5c5c6bb22971e401c401cfaa88b7e59254e9636449ffc2d926b1d394df include/xrpl/protocol/LedgerFormats.h
check 26fd13beaaed3b071671dd21c5350fdc8655c18282c4e1cb8ba2daf210fcc53b include/xrpl/protocol/detail/ledger_entries.macro
check 0f181bf602eab64ec2884b63dfda60e5a6a8c939ebe9bdf61a02fac4a5f85708 src/libxrpl/protocol/LedgerFormats.cpp
check 9d0114aee97ed9ec124562f2856346af5590c5e1131c60cc98546dcd2a374a07 include/xrpl/protocol/Indexes.h
check d47d6908a488111b3fc0009ebfa5d11cec958526b76141b2866b9c35f3b4f8cf src/libxrpl/protocol/Indexes.cpp
check ee4cb3c739f7f676d1bb1cad619bab7d5cb157728d4a503d1b46188cb78a3a4b include/xrpl/protocol/Keylet.h
check d97580c64db684cf9e10f6050f1c33770c888b6b646fcadb05693442f41d67bd include/xrpl/protocol/STLedgerEntry.h
check b0210140d820ed3308160979ba2f4be290bc034a186bb39ff3b638bb65a3b2c8 include/xrpl/protocol/Protocol.h
check d00ceec4a0c9b8b9f481344427710bc09c3454925ae9e902a405f4f11b9da3c8 include/xrpl/ledger/ApplyView.h
check 7d546e98fad5af5d529e1e468f7ac14a483810b4a8f13e146f284c24f3164545 src/libxrpl/ledger/ApplyView.cpp
check 30f4a21e22e99d8e068f7a66052ba36dfe229c1522501c9adf85ebc77c34ca83 include/xrpl/ledger/View.h
check a2457d6e70129bf87e9b4fc27b96ba121302d3954609a9de7c496b22fe415b70 src/libxrpl/ledger/View.cpp
check db949c1d5418f495854be27ae3885b4291b786b23fd8d7330481dfb0eca58a7e src/libxrpl/ledger/BookDirs.cpp
echo "PIN_COMMIT 0085a1ff885d6a446369cf73a4430f75af22be55"
if [ "$fail" -ne 0 ]; then echo "PIN FAIL"; exit 1; fi
echo "PIN PASS"
