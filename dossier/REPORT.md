# IBS — full resolution graph

**Chain:** BNB Smart Chain (56) · **Target:** `0x255e746aBb8D9Acac00d6d023e5E63E3b8DFA7cd` · **Pair:** `0x2a4B99A9c4544D35e8D266111c50B67fEA01d53d` · **Snapshot:** block `116,120,885`, 2026‑08‑15

Styled version with the full diagram: [`ibs-contract-dossier.html`](./ibs-contract-dossier.html) (open locally or via the published artifact linked in the PR). This file is the same content in plain Markdown for in-repo reading.

This is a **mapping deliverable, not an exploitability verdict**. It does not judge whether anything found here is dangerous — it exists so that judgment, made separately, has nothing left to discover on its own.

## At a glance

| | |
|---|---|
| Ownership | **Renounced** — `owner() = 0x000…000` |
| Mint authority | 2 upgradeable proxies (`minter`, `rbs`), each EOA‑controlled, logic **unverified** |
| Tax (buy / sell) | 0.00% / 2.50% — both **frozen**, can never change again |
| LP tokens | **100% burned** — no address holds redeemable liquidity |
| Pair | **Genuine** — factory‑registered PancakeSwap V2, reserves match real balances exactly |
| Supply traced | 46.79% of supply attributed to a known address; **53.21% unattributed** |
| New in this pass | `rbs`'s deploy-time initializer wired in a **25-of-50 Safe multisig** — identity confirmed, function inside `rbs` not confirmed |

## 0 · How to read this

Every address below was reached by walking real references out from the target — constructor arguments, storage‑resolved proxy slots, role grants, deployment calldata, and factory registrations — not by assumption. Source marked **verified** came from BscScan/Etherscan's own compiler-matched source (full trees under [`../sources`](../sources)); source marked **UNVERIFIED** means only compiled bytecode was reachable ([`../unverified`](../unverified)) — treat those as opaque until real source surfaces. Every value marked live was read directly from chain state this session over JSON‑RPC, not assumed from source. Raw values are in [`../onchain-data`](../onchain-data).

## 1 · The graph

![IBS token authority graph](./authority-graph.svg)

Solid arrows are live, exercised paths. Dashed lines are either dead (the owner path — permanently inert now that ownership is renounced) or unconfirmed (`rbs`'s wiring to a Safe multisig — present and deliberate, but its exact function inside `rbs`'s closed-source logic isn't visible from outside). `minter` and `rbs` are the only two addresses that can ever mint IBS — closed by construction (§2) — and each is one wallet's worth of authority away from changing what the code that mints actually does.

## 2 · The target — IBS token

Standalone contract, **not a proxy**. Verified source, standard OpenZeppelin 5.6.1 base (`ERC20`, `ERC20Burnable`, `ERC20Permit`, `AccessControl`, `Ownable2Step`), solc `v0.8.28`, license `UNLICENSED`.

**Constructor (decoded on-chain):**

| Parameter | Value |
|---|---|
| totalSupply (initial) | 500,000.00 IBS |
| `minter_` | `0xe72a413864b8f795f2a1c2de4176e4be9bf56f34` |
| `rbs_` | `0xcba922f6aff0ec8cb0703d44249456ef779a394c` |
| `treasury_` | `0xac739056e611d639abeb0b9a87da38bd297ba00e` |
| `taxTreasury_` | `0xd9f49fa9d8376041093dda76baaf02c3221f8702` |
| `mintTo` | `0x5e1913f150ac343a6fe04aa87c1e487a29a91e94` |

`mintTo` is the same wallet that independently owns `minter`'s ProxyAdmin and holds `DEFAULT_ADMIN_ROLE` on it (§4A) — the entire genesis supply went to the same key that still controls one of the two minting engines.

**The mint path is a closed set of exactly two addresses.** `DEFAULT_ADMIN_ROLE` was never granted to anyone — no `_grantRole(DEFAULT_ADMIN_ROLE, …)` call exists in the source, and live `getRoleAdmin(MINTER_ROLE)` / `getRoleAdmin(TAXER_ROLE)` both return `0x00`, which nobody holds. Standard `grantRole()` is permanently closed:

```solidity
// Token.sol — only two grants of MINTER_ROLE exist, both in the constructor
_grantRole(MINTER_ROLE, rbs);
_grantRole(MINTER_ROLE, minter);

// mint() itself has no cap, no cooldown, no per-call limit
function mint(address to, uint256 amount) external onlyRole(MINTER_ROLE) {
    _mint(to, amount);
}
```

Confirmed live: `hasRole(MINTER_ROLE, minter) = true`, `hasRole(MINTER_ROLE, rbs) = true`, no other tested address holds it.

**The tax hook.** Both `transfer()` and `transferFrom()` route through `_collectGovernance()`:

```solidity
function _collectGovernance(address from, address to, uint256 value) internal returns (uint256) {
    uint256 tax = 0;
    if (treasury == address(0)) return tax; // kill switch — not engaged, treasury is set

    if (longGovernanceList[from] && !whitelist[from] && !whitelist[to]) {
        tax = (value * longGovernanceRatio) / BPS_100;   // buy tax — charged when `from` (e.g. the pair) sends
        _transfer(from, treasury, tax);
    } else if (shortGovernanceList[to] && !whitelist[from] && !whitelist[to]) {
        tax = (value * shortGovernanceRatio) / BPS_100;  // sell tax — charged when `to` (e.g. the pair) receives
        _transfer(from, treasury, tax);
    }
    return tax;
}
```

Both rates are owner-settable 0–100% (`BPS_100` = 10000), unbounded below by anything in code. Live right now: the pair sits in **both** lists; buy tax is 0%, sell tax is 2.5%; and because ownership is renounced, both rates, both list memberships, and the treasury address are **frozen** at today's values — permanently.

| Parameter | Live value | Settable by |
|---|---|---|
| `longGovernanceRatio` (buy tax) | 0 / 10000 = 0.00% | owner — renounced, frozen |
| `shortGovernanceRatio` (sell tax) | 250 / 10000 = 2.50% | owner — renounced, frozen |
| `longGovernanceList[pair]` | `true` | owner — renounced, frozen |
| `shortGovernanceList[pair]` | `true` | owner — renounced, frozen |
| `whitelist[pair]` | `false` | owner — renounced, frozen |
| `treasury` | `0xac73…a00e` | owner — renounced, frozen |

**`transferTax()` — the TAXER_ROLE side door.** Anyone holding `TAXER_ROLE` can call `transferTax(amount)`, pulling `shortGovernanceRatio` of *their own balance* into `taxTreasury`. It can't touch anyone else's funds. Granting/revoking was owner-gated and is now frozen too. None of seven tested candidates (treasury, taxTreasury, minter, rbs, both admin EOAs, the pair) currently hold it — full enumeration blocked, see §8.7.

**Ownership — renounced.** `owner()` = `pendingOwner()` = `0x0000000000000000000000000000000000000000`. Every `onlyOwner` function is now permanently uncallable by anyone: `setBuyRates`, `setSellRates`, `setTreasuryAddress`, `setTaxTreasuryAddress`, `addWhitelist`, `removeWhitelist`, `setLongGovernanceList`, `setShortGovernanceList`, `grantTaxer`, `revokeTaxer`, and `transferOwnership`/`renounceOwnership` themselves. Who held it before renouncing, and exactly when, is unresolved (§8.5/§8.6).

## 3 · Downstream — what the token leans on

The short section. Token.sol's dependency surface is almost entirely OpenZeppelin Contracts 5.6.1 (`ERC20`, `ERC20Burnable`, `ERC20Permit`/EIP‑712/EIP‑2612, `AccessControl`, `Ownable2Step`, plus shared internals). Source matches the declared npm remapping; nothing altered from stock. No router, no oracle, no vault, and no external call in Token.sol beyond the four addresses it stores as state — `minter`, `rbs`, `treasury`, `taxTreasury` — each mapped below because each is a source of power *over* the token, not merely a dependency.

## 4 · Upstream — what holds power over the token

### A · minter — `0xe72a413864b8f795f2a1c2de4176e4be9bf56f34`

```
minter (proxy) → impl 0x58fb…5f40 (UNVERIFIED)
minter (proxy) → ProxyAdmin 0xc375…29c4 (UNVERIFIED) → owner: EOA 0x5e19…a91e94
```

| Layer | Address | What it is |
|---|---|---|
| Proxy | `0xe72a41…bf56f34` | OZ `TransparentUpgradeableProxy`, immutable-admin variant, solc 0.8.28 — verified as this shell only |
| Implementation (ERC‑1967 slot, live) | `0x58fbfda8…521375f40` | **UNVERIFIED** — 3,423 bytes runtime. Not verified on BSC, Ethereum, Base, Arbitrum, or Polygon. |
| ProxyAdmin (embedded immutable) | `0xc3755826…3ac29f42f29c4` | **UNVERIFIED** — 1,018 bytes. Extracted from the proxy's own bytecode (PUSH32 operand), not a storage slot. |
| ProxyAdmin.owner() | `0x5e1913f1…c1e487a29a91e94` | Plain EOA — can `upgradeAndCall` at will; no timelock/multisig observed |

**Confirmed live:** this EOA doesn't just own the upgrade path — it independently holds `DEFAULT_ADMIN_ROLE` directly on minter's own AccessControl (implementation confirmed to support ERC‑165 + AccessControl live). It can re-role the running logic *and* replace the logic entirely, from the same key. The same address received IBS's entire 500,000‑token genesis mint (§2) and now holds zero IBS. Only other footprint: ~0.0092 BNB.

### B · rbs — `0xcba922f6aff0ec8cb0703d44249456ef779a394c`

```
rbs (proxy) → impl 0x4ead…8239 (UNVERIFIED)
rbs (proxy) → ProxyAdmin 0x115f…c275 (UNVERIFIED) → owner: EOA 0x48cf…6f264
```

| Layer | Address | What it is |
|---|---|---|
| Proxy | `0xcba922f6…703d44249456ef779a394c` | Identical `TransparentUpgradeableProxy` pattern, solc 0.8.28 |
| Implementation (ERC‑1967 slot, live) | `0x4ead3166…f2769e8a9baf68239` | **UNVERIFIED** — 5,461 bytes, 60% larger than minter's. Not verified on any chain checked. |
| ProxyAdmin (embedded immutable) | `0x115f350b…7d7f83ad7c275` | **UNVERIFIED** — 1,018 bytes, same size/template as minter's |
| ProxyAdmin.owner() | `0x48cfc6aa…f861325beb6f264` | Plain EOA, **distinct key from minter's admin** |

Same shape as minter: this EOA holds `DEFAULT_ADMIN_ROLE` on rbs's own AccessControl on top of ProxyAdmin ownership. Only other footprint: ~0.0499 BNB.

**A second authority, found in the deployment calldata.** rbs's constructor arguments were recoverable from Etherscan (minter's were not — §8.5). Decoded exactly:

```
_logic        = 0x4ead3166417a599d38b4416f2769e8a9baf68239   (rbs implementation)
initialOwner  = 0x48cfc6aa1cae1101d32eb2fe1f861325beb6f264   (the EOA above)
_data         = initialize(address) → 0x5bb0d5cb2276a054d933b14d023a2063cf8f28ce
```

That third argument is not a wallet — it resolves to a fully verified, live **Safe (Gnosis Safe) multisig**:

| Field | Live value |
|---|---|
| Safe proxy | `0x5bb0d5cb2276a054d933b14d023a2063cf8f28ce` — verified `SafeProxy` |
| Singleton (masterCopy) | `0x29fcb43b46531bca003ddc8fcb67ffe91900c762` — verified `SafeL2`, the genuine official Safe implementation |
| Version | 1.4.1 |
| Threshold / owners | **25-of-50** — 50 distinct signers, no duplicates (full list: [`../onchain-data/rbs-safe-signer-owners.json`](../onchain-data/rbs-safe-signer-owners.json)) |
| Nonce | 6 — an active Safe, not dormant |
| Balances | 0 IBS / 0.005 BNB |
| Roles on Token or rbs | **None detected** — not DEFAULT_ADMIN_ROLE, MINTER_ROLE, or TAXER_ROLE on either |
| Overlap with rest of graph | **None** — all 50 owners cross-checked against every other address found here |

**Honest gap:** what this Safe actually *does* inside rbs is not visible from here. It holds no role in rbs's AccessControl, so it isn't acting through the same permission system as the DEFAULT_ADMIN_ROLE EOA — whatever it gates is a custom check inside 5,461 bytes of unverified implementation. Passing a 25-of-50 multisig as the *only* constructor argument is a deliberate design choice, not incidental — but without source this graph can name the multisig precisely and still not say what calling it, or being it, actually lets you do to rbs, or transitively to Token. See §8.3.

### C · treasury (EOA) — `0xac739056e611d639abeb0b9a87da38bd297ba00e`

Plain wallet, no code. Fixed sell-tax destination — owner-settable pre-renunciation, now permanently locked. Holds **27,924.13 IBS** and 0.00197 BNB. No multisig/timelock in front of this key.

### D · taxTreasury (EOA) — `0xd9f49fa9d8376041093dda76baaf02c3221f8702`

Plain wallet, no code. Destination for `transferTax()` (self-pull only). Holds **5,538.27 IBS** and 0.002 BNB. Balance origin untraced (§8.8).

### E · owner — renounced

Covered in §2. No power as of this snapshot. Pre-renunciation history is a gap, not a finding (§8.5/§8.6).

## 5 · The pair — verified genuine

| Check | Result |
|---|---|
| Pair source | **Verified** — `PancakePair`, solc v0.5.16, not a proxy |
| token0 / token1 | IBS (`0x255e…fa7cd`) / USDT (`0x55d3…97955`) |
| USDT identity | **Verified** — `BEP20USDT`, the standard Binance‑Peg USDT |
| `factory()` | `0xcA143Ce32Fe78f1f7019d7d551a6402fC5350c73` |
| Factory identity | **Verified** — `PancakeFactory`, solc v0.5.16, canonical BSC PancakeSwap V2 factory (2,680,297 pairs registered) |
| `factory.getPair(IBS, USDT)` | **Matches this exact pair address**, both argument orders — confirms genuine, factory-registered pool |
| Other PancakeV2 venues (WBNB, BUSD) | None found — USDT is the only PancakeSwap V2 pool for IBS |

**Reserves vs. real balances**, checked independently:

| | Reserve (pair's record) | Actual `balanceOf(pair)` | Match? |
|---|---:|---:|---|
| IBS (reserve0) | 536,030.916412 | 536,030.916412 | Exact |
| USDT (reserve1) | 8,673,747.862922 | 8,673,747.862922 | Exact |

No desync — nothing donated-without-sync, nothing missing. `blockTimestampLast` decodes to `2026‑08‑15T17:25:44Z`, essentially the moment of this snapshot. Implied price ≈ 16.18 USDT/IBS.

**LP tokens — fully burned:**

| Holder | LP balance | % of supply |
|---|---:|---:|
| `0x000…dEaD` (burn) | 911,789.449380 | 42.90% |
| `0x000…000` (zero) | 1,213,796.095575 | 57.10% |
| treasury / taxTreasury / both admin EOAs | 0 | 0.00% |
| **LP totalSupply** | **2,125,585.544955** | **100.00%** |

Dead + zero accounts for the entire LP supply to the wei. No address currently holds redeemable LP for this pool.

Peripheral, not IBS-specific: `factory.feeTo` = `0x0ed943ce24baebf257488771759f9bf482c39706` and `feeToSetter` = `0xceba60280fb0ecd9a5a26a1552b90944770a4a0e` are PancakeSwap's own platform-level controls, shared by every pair on the DEX.

## 6 · Live-state ledger

Every mutable value this graph depends on, read directly from chain state this session (not inferred from source) via `eth_call`/`eth_getCode` against public BSC RPC endpoints around chain head `116,120,885` (2026‑08‑15), cross-checked across two independent nodes for high-stakes reads. Full machine-readable dump: [`../onchain-data/live-state.json`](../onchain-data/live-state.json).

## 7 · Where the supply actually sits

1,223,768.50 IBS exist today against a 500,000 genesis mint — **2.448× growth**, meaning the uncapped mint in §2 has already been exercised for 723,768.50 IBS since deployment, not merely a theoretical power.

| Holder | IBS | % of supply |
|---|---:|---:|
| Pair | 536,030.92 | 43.80% |
| treasury | 27,924.13 | 2.28% |
| taxTreasury | 5,538.27 | 0.45% |
| dead | 3,141.16 | 0.26% |
| **Unattributed** | **651,132.03** | **53.21%** |

Checked and ruled out as holders of the unattributed balance: both proxies, both implementations, both ProxyAdmins, both admin EOAs, the Token contract itself, the PancakeSwap factory, PancakeSwap's feeTo, and the genesis-mint wallet — all read zero. Where the remaining 53.21% sits is unresolved — §8.1, the largest gap in this graph.

## 8 · Unresolved — what this graph could not see

Named explicitly so the next step knows exactly where its own blind spots are.

1. **651,132.03 IBS (53.21% of supply) has no identified holder.** Every address this graph reached sums to only 46.79% of current supply. *Could be hiding:* ordinary distribution across many retail holders (most likely, given 8.67M USDT of pool depth), or concentration in one or a handful of wallets — a second team wallet, a CEX deposit address, or an address `minter`/`rbs` minted directly to — with no lead without a holder list. Needs a paid Etherscan/BscScan plan, an indexer, or an archive node.
2. **minter and rbs implementation logic is closed-source.** Unverified on BSC, Ethereum, Base, Arbitrum, Polygon. Live probing confirmed ERC‑165 + AccessControl support and `paused() == false`, but the actual mint-triggering function(s), parameters, caps/cooldowns, and any roles beyond DEFAULT_ADMIN_ROLE are invisible. *Could be hiding:* anything from a scheduled-emission module to an unrestricted mint-on-demand function gated only by the DEFAULT_ADMIN_ROLE EOA.
3. **The Safe multisig wired into rbs's initializer — function unknown.** Identity confirmed (§4B); purpose not. It holds no role in rbs's or Token's AccessControl, so whatever it gates is a custom check inside the unverified implementation. *Could be hiding:* anything from "must co-sign before rbs can mint/operate" to "stored but never actually checked."
4. **Both ProxyAdmin contracts are unverified at their own addresses**, though the proxies' own verified source shows they deploy stock OpenZeppelin `ProxyAdmin` (§ unverified/README.md). *Could be hiding:* a customized admin with different upgrade conditions than assumed.
5. **No transaction or event history was reachable.** The supplied Etherscan V2 key returns "Free API access is not supported for this chain" for every module except `contract` on BSC; the legacy v1 endpoint is deprecated; public BSC RPC nodes here are not archive nodes and reject `eth_getLogs` outright. *Could be hiding:* creation transactions/deployer identity for every contract here, full RoleGranted/RoleRevoked history, upgrade history for minter/rbs, and the original owner's identity and renunciation event.
6. **Pre-deployment wallet identity is inferred, not confirmed.** `0x5e1913f1…a91e94` is treated as the likely team/deployer wallet by strong correlation (genesis mint recipient + minter's ProxyAdmin owner + DEFAULT_ADMIN_ROLE), not a creation-transaction record. *Could be hiding:* a different actual deployer (e.g. a deploy-bot or factory).
7. **TAXER_ROLE holder set is not fully enumerable.** False for seven tested candidates; can't positively enumerate the full set without logs, though it's frozen now. *Could be hiding:* an unidentified wallet quietly holding this role.
8. **taxTreasury's 5,538.27 IBS balance is untraced** — genuine `transferTax()` proceeds vs. an ordinary transfer, indistinguishable from state alone.
9. **Only PancakeSwap V2 was checked against WBNB/BUSD/USDT.** No V3 check, no other BSC DEX, no CEX-listing check. *Could be hiding:* a second liquidity venue this graph has no visibility into.

---

Data sources and full methodology: see the footer of [`ibs-contract-dossier.html`](./ibs-contract-dossier.html). This document maps reachability and current authority. It does not assess exploitability, likelihood, or intent.
