# Ledger entry / SLE types and directory nodes

Pinned upstream commit: `0085a1ff885d6a446369cf73a4430f75af22be55`. Source citations are `path:line` in that
checkout, verified with `grep -n`. The harness in `harness/model.py` is a
synthetic standard-library model: it does not execute postfiatd, and its
locators are synthetic hashes, not `sha512Half` outputs. Type codes, field
requirements, capacities, and directory link rules are transcribed from the
cited sources.

Harness result: passed=56 total=56, TIP_SHA256=0c1b14b2fdb30c8cdd9d146d9260c7829683b74f5128eddc1979e8aafd2032c0
(full 64-hex digest; per-check full digests are in `logs/harness.log`).

## Ledger entry types

- `LedgerEntryType` is a `std::uint16_t` enum generated from
  `detail/ledger_entries.macro` (`include/xrpl/protocol/LedgerFormats.h:53`,
  macro inclusion at `:58`-`:64`). The header warns the values are stored
  inside on-ledger objects, are part of the protocol, and changing them
  risks a hard fork; retired values must stay marked deprecated rather than
  be reused (`LedgerFormats.h:28`-`:51`).
- The macro defines 31 concrete rows (30 `LEDGER_ENTRY` plus one
  `LEDGER_ENTRY_DUPLICATE` for `ltDEPOSIT_PREAUTH`, needed to avoid a JSS
  name conflict, `ledger_entries.macro:29`-`:31`, row at `:264`). Examples:
  `ltACCOUNT_ROOT=0x0061` (`:148`), `ltDIR_NODE=0x0064` (`:180`),
  `ltOFFER=0x006f` (`:245`), `ltRIPPLE_STATE=0x0072` (`:295`),
  `ltESCROW=0x0075` (`:347`), `ltAMM=0x0079` (`:391`),
  `ltVAULT=0x0084` (`:494`), `ltLOAN=0x0089` (`:559`). All values are
  unique in the model table, as are the names.
- Two sentinels are not concrete types: `ltANY=0` (any type,
  `LedgerFormats.h:78`) and `ltCHILD=0x1CD2` (any type except directory
  nodes, `:91`), each documented as uncreatable on-ledger. Deprecated
  `ltNICKNAME=0x006e`, `ltCONTRACT=0x0063`, `ltGENERATOR_MAP=0x0067`
  (`:100`, `:108`, `:116`) keep their codes reserved; none collides with a
  concrete row.
- `LedgerFormats` registers every macro row with common fields
  `sfLedgerIndex` OPTIONAL, `sfLedgerEntryType` REQUIRED, `sfFlags`
  REQUIRED (`src/libxrpl/protocol/LedgerFormats.cpp:29`-`:49`). So the type
  is carried inside each object, matching the header rationale.
- `STLedgerEntry` (alias `SLE`) holds `key_` and `type_`
  (`include/xrpl/protocol/STLedgerEntry.h:33`-`:37`, alias `:102`);
  `key()` is its SHAMap position and `getType()` its entry type
  (`:119`-`:128`). A `Keylet` pairs a 256-bit key with a `LedgerEntryType`
  and `check()` tests an SLE against it
  (`include/xrpl/protocol/Keylet.h:30`-`:50`).
- Field templates: `AccountRoot` requires account, sequence, balance,
  owner count, previous-txn fields (`ledger_entries.macro:148`-`:178`);
  `DirectoryNode` requires only `sfIndexes` and `sfRootIndex`, with owner
  and book fields optional (`:180`-`:195`); `Offer` requires
  `sfBookDirectory`, `sfBookNode`, and `sfOwnerNode` (`:245`-`:258`);
  `RippleState` requires balance and both limits, with `sfLowNode` /
  `sfHighNode` optional (`:295`-`:308`).

## Keylets: account, owner directory, book directory

- Locators are 256-bit, type-tagged keylets (`include/xrpl/protocol/Indexes.h:42`-`:56`).
  `keylet::account` is `ltACCOUNT_ROOT` over the ACCOUNT namespace and
  `keylet::ownerDir` is `ltDIR_NODE` over OWNER_DIR, so an account root and
  its owner directory are different objects at different locators
  (`src/libxrpl/protocol/Indexes.cpp:181`-`:185`, `:376`-`:379`).
  `keylet::child` tags a key `ltCHILD` (`:192`-`:195`) and
  `keylet::unchecked` tags it `ltANY` (`:370`-`:373`).
- `keylet::page(root, 0)` is the root itself; a nonzero page hashes
  DIR_NODE namespace, root key, and index (`Indexes.cpp:388`-`:395`); the
  header overload asserts the root type is `ltDIR_NODE`
  (`Indexes.h:226`-`:231`).
- Book directories: `getBookBase` hashes BOOK_DIR with in/out currency and
  accounts (plus domain when present) and returns quality 0
  (`Indexes.cpp:117`-`:140`); `keylet::book` tags it `ltDIR_NODE`
  (`:240`-`:243`). `keylet::quality` writes the quality big-endian into the
  last 8 bytes of the key (`:282`-`:298`), and `getQualityNext` adds
  `1 << 64`, stepping above every quality of the current book base
  (`:143`-`:149`). `BookDirs` iterates from the quality-0 root toward that
  next-quality bound (`src/libxrpl/ledger/BookDirs.cpp:27`-`:45`).
- A trust line locator canonicalises account order (min, max) before
  hashing, so both sides compute the same `ltRIPPLE_STATE` key
  (`Indexes.cpp:246`-`:271`); an offer locator hashes OFFER namespace,
  account, and sequence (`:274`-`:278`).

## Directory node mechanics

- Capacity: `dirNodeMaxEntries = 32` per page and the pre-amendment
  `dirNodeMaxPages = 262144`, noted obsolete under `fixDirectoryLimit`
  (`include/xrpl/protocol/Protocol.h:57`-`:63`); the old page limit is
  enforced only when that amendment is disabled
  (`src/libxrpl/ledger/ApplyView.cpp:131`-`:134`).
- Creation: `dirAdd` with no root creates page 0 via `createRoot`, setting
  `sfRootIndex` to the directory key, applying the describe callback, and
  storing the first key in `sfIndexes` (`ApplyView.cpp:31`-`:50`,
  `:172`-`:185`). Later inserts go to the last page, found through the
  root's `sfIndexPrevious` (`:53`-`:69`, `:187`-`:195`).
- Insert order differs by directory kind. `dirInsert` (owner directories)
  keeps each page sorted and rejects a duplicate key; `dirAppend` preserves
  insertion order and is restricted to offers in book directories
  (`include/xrpl/ledger/ApplyView.h:271`-`:335`;
  `ApplyView.cpp:72`-`:105`). Both return the page number, which callers
  store back on the object (e.g. `sfOwnerNode`, `sfBookNode`).
- Spill: when the last page is full, `insertPage` links a new page at the
  end: previous page `sfIndexNext` and root `sfIndexPrevious` point to it,
  the new page gets `sfRootIndex`, its key, and `sfIndexPrevious = page-1`
  (omitted for page 1, where 0 is the default), then the describe callback
  runs (`ApplyView.cpp:108`-`:169`).
- Describe callbacks stamp identity on every new page: owner directories
  set `sfOwner` (`src/libxrpl/ledger/View.cpp:1129`-`:1135`, used by
  `dirLink` at `:1137`-`:1149`, which also records the returned page in the
  object's node field); book pages instead carry the optional taker
  currency/issuer, exchange-rate, and domain fields of the
  `DirectoryNode` template (`ledger_entries.macro:181`-`:195`).
- Removal: `dirRemove` returns false for a missing page or key, preserves
  relative order, and returns true while entries remain
  (`ApplyView.cpp:268`-`:300`). An emptied root is kept when `keepRoot` is
  set or other pages exist, otherwise erased (`:307`-`:354`); an emptied
  non-root page is unlinked from both neighbours and erased, with the
  empty-root cleanup repeated (`:356`-`:425`). `emptyDirDelete` refuses a
  non-empty root and erases a lone empty root (`:199`-`:265`);
  `dirDelete` callbacks every index across pages while erasing them
  (`:428`-`:443`).
- Traversal: `forEachItem` asserts an `ltDIR_NODE` root, reads each page's
  `sfIndexes` as `keylet::child` entries, and follows `sfIndexNext` until
  0 (`View.cpp:735`-`:760`); the account overload roots it at
  `keylet::ownerDir(id)` (`include/xrpl/ledger/View.h:432`-`:437`).

## Dual membership

- An offer lives in two directories at once: the owner's directory
  (`sfOwnerNode`) and the book directory (`sfBookDirectory` +
  `sfBookNode`), plus `sfAdditionalBooks` for hybrid domain offers.
  `offerDelete` removes it from the owner directory, then the book page,
  then each additional book, before decrementing owner count and erasing
  the SLE (`View.cpp:1926`-`:1980`).
- A trust line is inserted into both accounts' owner directories, low and
  high, recording each page (`View.cpp:1695`-`:1710` in the credit path),
  and removed from both on deletion (`View.cpp:1899`-`:1920`).

## Model coverage and limits

The 56 checks cover the type table (count, uniqueness, sentinel and
deprecated separation), common and per-type field requirements, keylet
type checking, locator separation, page-0 identity, quality encoding and
next-quality step, sorted owner insert vs order-preserving book append,
duplicate rejection, non-offer append rejection, 32-entry spill with link
invariants, middle-page unlink, keep-root semantics, empty-directory
deletion, whole-directory deletion, and offer/trust-line dual membership.
Limits: synthetic locators replace `sha512Half`; serialization, SHAMap
storage, reserve/owner-count accounting, NFT page directories, and the
legacy empty-last-page cleanup branches are described from source but not
modelled. Nothing here executes postfiatd.
