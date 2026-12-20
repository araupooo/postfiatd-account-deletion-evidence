# Index — 2026-12-21 account-deletion

Pinned postfiatd `0085a1ff885d6a446369cf73a4430f75af22be55`.
Every claim in REPORT.md maps to a pinned citation or a harness case
(`harness/model.py`, output in `logs/harness.json` / `logs/harness.log`).
DeleteAccount.cpp = `src/xrpld/app/tx/detail/DeleteAccount.cpp`.

| Claim | Source / case | Label |
|---|---|---|
| amendment gates | DeleteAccount.cpp:42-53; amendment_blocked_deletable_accounts, amendment_blocked_credentials | verified |
| destination is source | DeleteAccount.cpp:55-66; destination_is_source, preflight_ok | verified |
| fee = one reserve increment (F2) | DeleteAccount.cpp:69-73; Transactor.cpp:350-370; base_fee_is_one_owner_reserve_increment | verified (amount modelled) |
| missing destination (F5) | DeleteAccount.cpp:238-239; preclaim_missing_destination | verified |
| destination tag | DeleteAccount.cpp:241-242; preclaim_dest_tag_needed | verified |
| deposit-auth + credential postponement | DeleteAccount.cpp:249-261; preclaim_deposit_auth_blocked, preclaim_deposit_auth_preauthorized, preclaim_deposit_auth_postponed_with_credentials | verified |
| NFT obligations (F4) | DeleteAccount.cpp:268-284; issued_nfts_outstanding_block, owned_nft_page_blocks | verified |
| sequence age (F3) | DeleteAccount.cpp:286-295; account_too_young_sequence, sequence_age_boundary_ok | verified |
| remint guard | DeleteAccount.cpp:297-312; nft_remint_guard_too_soon | verified |
| deletable object types (F1) | DeleteAccount.cpp:201-228; deletable_owned_ltOFFER, deletable_owned_ltSIGNER_LIST, deletable_owned_ltTICKET, deletable_owned_ltDEPOSIT_PREAUTH, deletable_owned_ltNFTOKEN_OFFER, deletable_owned_ltDID, deletable_owned_ltORACLE, deletable_owned_ltCREDENTIAL, deletable_owned_ltDELEGATE | verified |
| obligation object types | DeleteAccount.cpp:351-352; obligation_owned_ltRIPPLE_STATE, obligation_owned_ltESCROW, obligation_owned_ltPAYCHAN, obligation_owned_ltCHECK, obligation_owned_ltAMM | verified |
| cleanup cap 1000 | DeleteAccount.cpp:356-357; Protocol.h:69; too_many_deletable_entries, deletable_entries_at_cap_ok | verified |
| cleanup + transfer + erasure | DeleteAccount.cpp:388-445; delete_valid_with_cleanup, delete_destination_credited, delete_source_erased | verified |
| re-creation restarts young | DeleteAccount.cpp:286-295; recreate_after_delete_sequence_restarts | verified (modelled) |
| per-type deleter internals | DeleteAccount.cpp:85-199 | documented-only |
| canonical digest | deletion_rules_canonical_sha256_full (full SHA-256 in logs/harness.json) | verified |
| upstream pin fetch + rev-parse | scripts/verify-upstream-pin.sh; CI step 'Verify upstream postfiatd pin (fetch + rev-parse HEAD)'; clean-clone-transcript.txt | verified |
| live execution, amendment state | — | unproven |

Files: REPORT.md, INDEX.md, harness/model.py,
scripts/verify-upstream-pin.sh, logs/harness.json, logs/harness.log,
clean-clone-transcript.txt, MANIFEST.sha256.
CI: ../../.github/workflows/ci.yml and tamper-abort.yml.
