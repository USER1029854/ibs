# IBS token — contract security mapping

Full upstream/downstream contract graph for the **IBS** token on BNB Smart
Chain, produced as the discovery step ahead of an exploitability audit. This
maps every contract the target leans on, and — more importantly — every
contract that holds standing power over it, resolved to real source (or
honestly flagged as bytecode-only) and live on-chain state.

**This repo does not assess exploitability.** It exists so that judgment,
made separately, has nothing left to discover on its own.

- **Target:** `0x255e746aBb8D9Acac00d6d023e5E63E3b8DFA7cd` (IBS, BSC)
- **Pair:** `0x2a4B99A9c4544D35e8D266111c50B67fEA01d53d` (IBS/USDT, PancakeSwap V2)
- **Snapshot:** block `116,120,885` · 2026-08-15

## Start here

- **[`dossier/REPORT.md`](dossier/REPORT.md)** — the full report, readable directly on GitHub.
- **[`dossier/ibs-contract-dossier.html`](dossier/ibs-contract-dossier.html)** — the same report, self-contained and styled (open in a browser).
- **[`dossier/authority-graph.svg`](dossier/authority-graph.svg)** — the graph diagram on its own.

## Headline findings

- **Ownership is renounced** (`owner() = 0x0`) — the tax config (0% buy / 2.5%
  sell) is frozen forever, in either direction.
- **Exactly two addresses can mint IBS, with no cap**: `minter` and `rbs`,
  both OpenZeppelin upgradeable proxies whose **implementations are
  unverified** (bytecode only). Each proxy's upgrade authority is a plain
  EOA that also independently holds `DEFAULT_ADMIN_ROLE` on the running
  logic. The mint power isn't theoretical — supply has already grown
  500,000 → 1,223,768 IBS (2.448×) since deployment.
- **`rbs`'s deployment calldata wires in a 25-of-50 Safe multisig** as its
  sole `initialize(address)` argument — identity fully confirmed (genuine
  `SafeL2` v1.4.1, active, 50 distinct signers), but its exact function
  inside `rbs`'s closed-source logic is not confirmed.
- **The pair is genuine**: registered with the canonical PancakeSwap V2
  factory, live reserves match actual balances exactly, and **100% of LP
  tokens are burned** — nobody holds redeemable liquidity for this pool.
- **53.21% of total supply (651,132 IBS) has no identified holder** — the
  largest open gap. Every address this graph reached (pair, treasury,
  taxTreasury, both minting stacks, both admin EOAs, dead address) sums to
  only 46.79% of current supply.

Full detail, live-state tables, and a numbered list of every unresolved gap
(with what each might be hiding) are in
[`dossier/REPORT.md`](dossier/REPORT.md) §§1-8.

## Repository layout

```
dossier/            The report itself — Markdown, styled HTML, and the graph SVG.
sources/             Real, verified Solidity source for every verified contract in
                       the graph (token, pair, factory, USDT, both proxy shells, and
                       the Safe multisig + its singleton), pulled from BscScan/Etherscan
                       and extracted file-by-file with original import paths preserved.
                       Each subdirectory has an _metadata.json (compiler, constructor
                       args, proxy info) and _abi.json.
unverified/          Raw runtime bytecode (.hex) for the four addresses that have
                       no verified source anywhere this graph checked: minter's and
                       rbs's implementations, and both ProxyAdmins. See its README
                       for what's known despite the missing source.
onchain-data/        Consolidated live chain reads: live-state.json (every value in
                       the ledger table) and rbs-safe-signer-owners.json (all 50 Safe
                       signer addresses, decoded from the live getOwners() call).
scripts/             rpc.py — the dependency-free JSON-RPC helper used for every
                       eth_call/eth_getCode read. extract_sources.py — turns a raw
                       Etherscan getsourcecode response into a real file tree; re-run
                       it against a fresh API response to refresh any part of sources/.
```

## Methodology & limits

Verified source came from the Etherscan V2 unified API (`module=contract`,
`chainid=56`) — the only module the supplied API key had free-tier access to
on this chain; `account`, `logs`, `token`, and `proxy` all returned "Free API
access is not supported for this chain," and the legacy `api.bscscan.com` v1
endpoint is fully deprecated. Live state came from direct JSON-RPC
(`eth_call`, `eth_getCode`, `eth_blockNumber`) against public BSC full nodes,
cross-checked across independent endpoints for the highest-stakes reads
(roles, ownership, balances). Those public nodes are not archive nodes and
reject `eth_getLogs` outright, which is why transaction/event history is a
named gap rather than a data source here — see `dossier/REPORT.md` §8 for
exactly what that blocks and what it might be hiding.
