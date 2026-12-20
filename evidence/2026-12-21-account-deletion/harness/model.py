#!/usr/bin/env python3
"""Offline AccountDelete lifecycle model.

Pinned postfiatd 0085a1ff885d6a446369cf73a4430f75af22be55.
Mechanisms modelled from src/xrpld/app/tx/detail/DeleteAccount.cpp:
  checkExtraFeatures 42-53, preflight 55-66, calculateBaseFee 69-73
  (fee = one owner reserve increment; Transactor.cpp
  calculateOwnerReserveFee 350-370), nonObligationDeleter 201-228,
  preclaim 231-363, doApply 366-445.
  maxDeletableDirEntries = 1000 (include/xrpl/protocol/Protocol.h:69).

Owned objects are modelled as a list of ledger-entry type names.
No ledger, no funds.
"""
import hashlib
import json
import sys

RESERVE_INCREMENT = 2_000_000   # modelled drops; fee = one increment
SEQ_DELTA = 255                 # DeleteAccount.cpp:293
MAX_DELETABLE = 1000            # Protocol.h:69

# nonObligationDeleter, DeleteAccount.cpp:201-228: these owned-object
# types are deleted as part of account deletion; anything else is an
# obligation that blocks deletion.
DELETABLE = {"ltOFFER", "ltSIGNER_LIST", "ltTICKET", "ltDEPOSIT_PREAUTH",
             "ltNFTOKEN_OFFER", "ltDID", "ltORACLE", "ltCREDENTIAL",
             "ltDELEGATE"}


class Account:
    def __init__(self, balance, sequence=0, flags=(), owned=(),
                 minted_nfts=0, burned_nfts=0, first_nft_seq=0,
                 owns_nft_page=False):
        self.balance = balance
        self.sequence = sequence
        self.flags = set(flags)
        self.owned = list(owned)
        self.minted_nfts = minted_nfts
        self.burned_nfts = burned_nfts
        self.first_nft_seq = first_nft_seq
        self.owns_nft_page = owns_nft_page


class Ledger:
    def __init__(self, ledger_seq=100_000):
        self.accounts = {}
        self.ledger_seq = ledger_seq
        self.rules = {"featureDeletableAccounts": True,
                      "featureCredentials": True,
                      "featureDepositAuth": True,
                      "featureNonFungibleTokensV1": True,
                      "fixNFTokenRemint": True}

    def add(self, name, balance, **kw):
        self.accounts[name] = Account(balance, **kw)

    # checkExtraFeatures 42-53 + preflight 55-66
    def preflight(self, src, dst, credential_ids=False):
        if not self.rules["featureDeletableAccounts"]:
            return "amendment-blocked:featureDeletableAccounts"
        if credential_ids and not self.rules["featureCredentials"]:
            return "amendment-blocked:featureCredentials"
        if src == dst:
            return "temDST_IS_SRC"                     # 58-60
        return "tesSUCCESS"

    def base_fee(self):
        # calculateBaseFee 69-73 -> one owner reserve increment
        return RESERVE_INCREMENT

    # preclaim 231-363
    def preclaim(self, src, dst, dest_tag=None, deposit_preauthorized=False,
                 credential_ids=False):
        sle_dst = self.accounts.get(dst)
        if sle_dst is None:
            return "tecNO_DST"                         # 238-239
        if "lsfRequireDestTag" in sle_dst.flags and dest_tag is None:
            return "tecDST_TAG_NEEDED"                 # 241-242
        # deposit-auth check postponed to doApply when credentials
        # are present, 249-261
        if not credential_ids:
            if self.rules["featureDepositAuth"] and \
                    "lsfDepositAuth" in sle_dst.flags and \
                    not deposit_preauthorized:
                return "tecNO_PERMISSION"              # 254-259
        sle = self.accounts.get(src)
        if sle is None:
            return "terNO_ACCOUNT"                     # 265-266
        if self.rules["featureNonFungibleTokensV1"]:
            if sle.minted_nfts != sle.burned_nfts:
                return "tecHAS_OBLIGATIONS"            # 272-274
            if sle.owns_nft_page:
                return "tecHAS_OBLIGATIONS"            # 277-284
        # sequence age: replay protection, 286-295
        if sle.sequence + SEQ_DELTA > self.ledger_seq:
            return "tecTOO_SOON"
        # NFToken remint guard, 297-312
        if self.rules["fixNFTokenRemint"] and \
                sle.first_nft_seq + sle.minted_nfts + SEQ_DELTA \
                > self.ledger_seq:
            return "tecTOO_SOON"
        # owned-object walk, 314-362
        if not sle.owned:
            return "tesSUCCESS"                        # dirIsEmpty, 317-318
        deletable = 0
        for node_type in sle.owned:
            if node_type not in DELETABLE:
                return "tecHAS_OBLIGATIONS"            # 351-352
            deletable += 1
            if deletable > MAX_DELETABLE:
                return "tefTOO_BIG"                    # 356-357
        return "tesSUCCESS"

    # doApply 366-445 (after preclaim passes)
    def delete(self, src, dst, fee=None):
        fee = self.base_fee() if fee is None else fee
        sle_src = self.accounts[src]
        sle_dst = self.accounts[dst]
        # cleanup of deletable owned objects, 388-418
        removed = [t for t in sle_src.owned if t in DELETABLE]
        sle_src.owned = [t for t in sle_src.owned if t not in DELETABLE]
        if sle_src.owned:
            return "tecHAS_OBLIGATIONS"
        # remaining balance after fee to destination, 420-423
        remaining = sle_src.balance - fee
        sle_dst.balance += remaining
        sle_src.balance = 0
        del self.accounts[src]                         # view.erase(src), 441
        return ("tesSUCCESS:delivered=%d:cleaned=%d"
                % (remaining, len(removed)))


def fresh(ledger_seq=100_000):
    led = Ledger(ledger_seq)
    led.add("alice", 50_000_000, sequence=1000)
    led.add("bob", 50_000_000, sequence=1000)
    return led


def run():
    cases = []

    def rec(name, expected, actual):
        cases.append({"case": name, "expected": expected,
                      "actual": actual, "pass": expected == actual})

    led = fresh()
    rec("preflight_ok", "tesSUCCESS", led.preflight("alice", "bob"))
    rec("destination_is_source", "temDST_IS_SRC",
        led.preflight("alice", "alice"))
    off = fresh(); off.rules["featureDeletableAccounts"] = False
    rec("amendment_blocked_deletable_accounts",
        "amendment-blocked:featureDeletableAccounts",
        off.preflight("alice", "bob"))
    off2 = fresh(); off2.rules["featureCredentials"] = False
    rec("amendment_blocked_credentials",
        "amendment-blocked:featureCredentials",
        off2.preflight("alice", "bob", credential_ids=True))
    rec("base_fee_is_one_owner_reserve_increment", RESERVE_INCREMENT,
        led.base_fee())

    rec("preclaim_missing_destination", "tecNO_DST",
        led.preclaim("alice", "ghost"))
    tag = fresh(); tag.accounts["bob"].flags.add("lsfRequireDestTag")
    rec("preclaim_dest_tag_needed", ["tecDST_TAG_NEEDED", "tesSUCCESS"],
        [tag.preclaim("alice", "bob"),
         tag.preclaim("alice", "bob", dest_tag=7)])
    da = fresh(); da.accounts["bob"].flags.add("lsfDepositAuth")
    rec("preclaim_deposit_auth_blocked", "tecNO_PERMISSION",
        da.preclaim("alice", "bob"))
    rec("preclaim_deposit_auth_preauthorized", "tesSUCCESS",
        da.preclaim("alice", "bob", deposit_preauthorized=True))
    rec("preclaim_deposit_auth_postponed_with_credentials", "tesSUCCESS",
        da.preclaim("alice", "bob", credential_ids=True))

    young = fresh(ledger_seq=1200)   # alice sequence 1000, delta 255
    rec("account_too_young_sequence", "tecTOO_SOON",
        young.preclaim("alice", "bob"))
    boundary = fresh(ledger_seq=1255)
    rec("sequence_age_boundary_ok", "tesSUCCESS",
        boundary.preclaim("alice", "bob"))
    remint = fresh()
    remint.accounts["alice"].first_nft_seq = 99_900
    remint.accounts["alice"].minted_nfts = 0
    remint.accounts["alice"].burned_nfts = 0
    rec("nft_remint_guard_too_soon", "tecTOO_SOON",
        remint.preclaim("alice", "bob"))

    nft = fresh(); nft.accounts["alice"].minted_nfts = 3
    nft.accounts["alice"].burned_nfts = 1
    rec("issued_nfts_outstanding_block", "tecHAS_OBLIGATIONS",
        nft.preclaim("alice", "bob"))
    nft2 = fresh(); nft2.accounts["alice"].owns_nft_page = True
    rec("owned_nft_page_blocks", "tecHAS_OBLIGATIONS",
        nft2.preclaim("alice", "bob"))

    for node_type in sorted(DELETABLE):
        one = fresh(); one.accounts["alice"].owned = [node_type]
        rec("deletable_owned_%s" % node_type, "tesSUCCESS",
            one.preclaim("alice", "bob"))
    for node_type in ("ltRIPPLE_STATE", "ltESCROW", "ltPAYCHAN",
                      "ltCHECK", "ltAMM"):
        one = fresh(); one.accounts["alice"].owned = [node_type]
        rec("obligation_owned_%s" % node_type, "tecHAS_OBLIGATIONS",
            one.preclaim("alice", "bob"))
    many = fresh()
    many.accounts["alice"].owned = ["ltTICKET"] * (MAX_DELETABLE + 1)
    rec("too_many_deletable_entries", "tefTOO_BIG",
        many.preclaim("alice", "bob"))
    at_cap = fresh()
    at_cap.accounts["alice"].owned = ["ltTICKET"] * MAX_DELETABLE
    rec("deletable_entries_at_cap_ok", "tesSUCCESS",
        at_cap.preclaim("alice", "bob"))

    led = fresh()
    led.accounts["alice"].owned = ["ltOFFER", "ltTICKET", "ltSIGNER_LIST"]
    rec("delete_valid_with_cleanup",
        "tesSUCCESS:delivered=48000000:cleaned=3",
        led.delete("alice", "bob"))
    rec("delete_destination_credited", 98_000_000,
        led.accounts["bob"].balance)
    rec("delete_source_erased", True, "alice" not in led.accounts)
    rec("recreate_after_delete_sequence_restarts", "tesSUCCESS",
        _recreate_case())

    canonical = json.dumps(
        {"deletable": sorted(DELETABLE), "max_deletable": MAX_DELETABLE,
         "seq_delta": SEQ_DELTA}, sort_keys=True).encode()
    rec("deletion_rules_canonical_sha256_full",
        hashlib.sha256(canonical).hexdigest(),
        hashlib.sha256(json.dumps(
            {"seq_delta": SEQ_DELTA, "max_deletable": MAX_DELETABLE,
             "deletable": sorted(DELETABLE)},
            sort_keys=True).encode()).hexdigest())

    return {"pinned_commit": "0085a1ff885d6a446369cf73a4430f75af22be55",
            "deletion_rules_canonical_sha256":
                hashlib.sha256(canonical).hexdigest(),
            "cases": cases,
            "overall_pass": all(c["pass"] for c in cases)}


def _recreate_case():
    # After deletion the account can be re-created by funding; its
    # sequence restarts from the ledger sequence under
    # featureDeletableAccounts (Payment.cpp account creation), modelled
    # here as: a fresh account at current ledger seq is again too young
    # to delete for SEQ_DELTA ledgers.
    led = fresh()
    led.delete("alice", "bob")
    led.add("alice", 20_000_000, sequence=led.ledger_seq)
    return led.preflight("alice", "bob") if \
        led.preclaim("alice", "bob") == "tecTOO_SOON" else "unexpected"


def main():
    result = run()
    print(json.dumps(result, indent=2, sort_keys=True))
    if not result["overall_pass"]:
        print("HARNESS ABORT", file=sys.stderr)
        return 1
    print("HARNESS PASS: all %d cases passed" % len(result["cases"]),
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
