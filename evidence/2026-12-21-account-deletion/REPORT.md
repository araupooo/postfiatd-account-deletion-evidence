# Postfiatd account-deletion lifecycle evidence pack

Date: 2026-12-21. Pinned postfiatd commit
`0085a1ff885d6a446369cf73a4430f75af22be55`.
Labels: **verified** (pinned source text + runnable model case),
**documented-only** (pinned text read, no model case),
**modelled** (stand-in mechanism, not the wire/ledger implementation),
**unproven** (not established by this pack).

Citations are `src/xrpld/app/tx/detail/DeleteAccount.cpp` at the pinned
commit unless another path is given. `scripts/verify-upstream-pin.sh`
re-fetches that commit and greps cited lines.

## Protocol map

| Area | Source | Rule | Label |
|---|---|---|---|
| amendment gate | DeleteAccount.cpp:42-53 | without `featureDeletableAccounts` the transaction type is disabled; CredentialIDs additionally need `featureCredentials` | verified |
| destination is source | DeleteAccount.cpp:55-66 | account == destination -> `temDST_IS_SRC` | verified |
| fee | DeleteAccount.cpp:69-73; Transactor.cpp:350-370 | base fee is exactly one owner reserve increment, not the ordinary base fee | verified (amount modelled) |
| missing destination | DeleteAccount.cpp:238-239 | destination must already exist -> `tecNO_DST` (deletion cannot create the destination) | verified |
| destination tag | DeleteAccount.cpp:241-242 | `lsfRequireDestTag` without tag -> `tecDST_TAG_NEEDED` | verified |
| deposit authorization | DeleteAccount.cpp:249-261 | deposit-auth destination needs preauthorization -> `tecNO_PERMISSION`; with CredentialIDs the check is postponed to doApply (expired-credential handling) | verified |
| issued NFTs outstanding | DeleteAccount.cpp:268-274 | minted != burned NFToken count -> `tecHAS_OBLIGATIONS` | verified |
| owned NFTs | DeleteAccount.cpp:277-284 | any NFToken page owned -> `tecHAS_OBLIGATIONS` | verified |
| sequence age | DeleteAccount.cpp:286-295 | account Sequence + 255 > ledger seq -> `tecTOO_SOON` (replay protection after resurrection) | verified |
| NFToken remint guard | DeleteAccount.cpp:297-312 | under `fixNFTokenRemint`, FirstNFTokenSequence + MintedNFTokens + 255 > ledger seq -> `tecTOO_SOON` | verified |
| deletable owned objects | DeleteAccount.cpp:201-228 | offer, signer list, ticket, deposit preauth, NFToken offer, DID, oracle, credential, delegate are deleted with the account | verified (one case per type) |
| obligation owned objects | DeleteAccount.cpp:351-352 | any other owned-object type (e.g. trustline/ripple state, escrow, payment channel, check, AMM) -> `tecHAS_OBLIGATIONS` | verified |
| cleanup cap | DeleteAccount.cpp:356-357; Protocol.h:69 | more than 1000 deletable directory entries -> `tefTOO_BIG` | verified |
| cleanup + transfer | DeleteAccount.cpp:388-423 | deletable objects removed, remaining balance after fee delivered to destination, source zeroed | verified |
| erasure | DeleteAccount.cpp:425-445 | owner directory removed, source account erased from ledger | verified |

## Findings

- **F1 (verified): deletion is blocked by object *type*, not by
  owner count.** There is no owner-count threshold in preclaim; the
  owner directory is walked and each entry is classified deletable vs
  obligation (201-228, 351-352). An account with 1000 tickets can
  delete; an account with one trustline cannot. Cases:
  `deletable_entries_at_cap_ok`, `obligation_owned_ltRIPPLE_STATE`,
  `too_many_deletable_entries`.
- **F2 (verified): the fee is a reserve increment, so deletion is
  never free and the destination receives balance-minus-increment.**
  `calculateBaseFee` returns one owner reserve increment
  (69-73; Transactor.cpp:350-370), orders of magnitude above the
  ordinary base fee. Case: `base_fee_is_one_owner_reserve_increment`,
  `delete_valid_with_cleanup` (delivered = balance - increment).
- **F3 (verified): resurrection replay protection is sequence-age
  based.** An account whose Sequence is within 255 of the current
  ledger cannot delete (`tecTOO_SOON`, 286-295), and a re-created
  account restarts young, so it cannot immediately delete again.
  Cases: `account_too_young_sequence`, `sequence_age_boundary_ok`,
  `recreate_after_delete_sequence_restarts`.
- **F4 (verified): NFT issuer state blocks deletion even with an
  empty owner directory.** Minted != burned, or owning any NFToken
  page, returns `tecHAS_OBLIGATIONS` before the directory walk
  (268-284), and the remint guard adds a second age check on
  FirstNFTokenSequence + MintedNFTokens (297-312). Cases:
  `issued_nfts_outstanding_block`, `owned_nft_page_blocks`,
  `nft_remint_guard_too_soon`.
- **F5 (verified): destination must pre-exist and pass the same
  tag/deposit-auth gates as a payment.** Unlike a native payment,
  AccountDelete cannot create its destination (`tecNO_DST`,
  238-239), and credential-bearing deletions defer the deposit-auth
  check to doApply (249-261). Cases: `preclaim_missing_destination`,
  `preclaim_deposit_auth_blocked`,
  `preclaim_deposit_auth_postponed_with_credentials`.

## Negative cases covered by the harness

Destination-is-source, amendment-blocked (deletable accounts and
credentials), missing destination, destination tag needed,
deposit-auth blocked, account too young (sequence and remint guard),
issued/owned NFT obligations, five obligation object types, too many
deletable entries. Full expected/actual list in `logs/harness.json`.

## What this does not prove

- Live ledger execution: no node was run, no transaction submitted, no
  funds moved. **Unproven.**
- Exact reserve-increment amount and fee scaling under load: modelled
  drops; only "one increment" is pinned. **Modelled.**
- Per-type deleter internals (offer/signer-list/ticket/etc. removal
  functions, DeleteAccount.cpp:85-199) and credential validity:
  read, modelled as type classification only. **Documented-only.**
- Issued-currency balance handling beyond the trustline obligation
  classification. **Documented-only.**
- Amendment activation state on any live network. **Unproven.**

## Reproduction

```sh
python3 harness/model.py            # JSON on stdout, PASS line on stderr
bash scripts/verify-upstream-pin.sh # fetch postfiatd at the pinned commit,
                                    # print git rev-parse HEAD, grep cited lines
sha256sum -c MANIFEST.sha256        # from this evidence directory
```

The upstream pin check fetches
`https://github.com/postfiatorg/postfiatd.git` at depth 1 for commit
`0085a1ff885d6a446369cf73a4430f75af22be55`, checks out `FETCH_HEAD`,
prints `git rev-parse HEAD`, asserts it equals the pin, and greps the
cited error-code lines. CI runs it as the step
"Verify upstream postfiatd pin (fetch + rev-parse HEAD)".
CI (`.github/workflows/ci.yml`) also runs the harness, verifies the
manifest, checks one-byte tamper detection, and repeats both from a
clean clone at the exact commit. `.github/workflows/tamper-abort.yml`
is the separate expected-failure run.
