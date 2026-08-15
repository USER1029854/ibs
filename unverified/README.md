# Unverified bytecode

These four addresses sit directly behind the `minter` and `rbs` upgradeable proxies
(see `../dossier/REPORT.md` §4) and have **no verified source on BscScan/Etherscan**.
Each `.hex` file here is the exact `eth_getCode` runtime bytecode pulled live from
BSC — nothing decompiled, nothing assumed.

| File | Address | Role |
|---|---|---|
| `minter_implementation_0x58fb...5f40` | `0x58fbfda8434bf5cad1269d243253025521375f40` | Logic `minter` delegates to (ERC-1967 implementation slot) |
| `rbs_implementation_0x4ead...8239` | `0x4ead3166417a599d38b4416f2769e8a9baf68239` | Logic `rbs` delegates to (ERC-1967 implementation slot) |
| `minter_proxyadmin_0xc375...29c4` | `0xc375582690cbbc4e8cabce0fb293ac29f42f29c4` | Upgrade authority for `minter`, embedded as an immutable in the proxy's own bytecode |
| `rbs_proxyadmin_0x115f...c275` | `0x115f350bfe167e165f11dfd25e17d7f83ad7c275` | Upgrade authority for `rbs`, same pattern |

Checked and not found verified under the same address on BSC, Ethereum, Base,
Arbitrum, or Polygon.

**One partial mitigation on the two ProxyAdmin addresses**: `minter` and `rbs`
themselves *are* verified (`../sources/minter-proxy`, `../sources/rbs-proxy`) as
OpenZeppelin's `TransparentUpgradeableProxy`, and that verified source bundle
includes the exact `ProxyAdmin.sol` (`../sources/minter-proxy/openzeppelin-contracts-5.6.1/proxy/transparent/ProxyAdmin.sol`)
that the proxy's own constructor deploys via `new ProxyAdmin(initialOwner)` in
the same compilation. That makes it very likely — though not independently
byte-verified at the ProxyAdmin's own address — that both ProxyAdmin contracts
are stock, unmodified OpenZeppelin 5.6.1 `ProxyAdmin` (just `owner()` +
`upgradeAndCall`), not a customized admin with different upgrade conditions.

The two **implementation** addresses have no such corroboration — they are
opaque, closed-source, upgradeable, and (via `minter`/`rbs`) able to trigger
uncapped `Token.mint()`. Treat anything about their internal behavior beyond
what live probing showed (ERC-165 + AccessControl support, `paused() == false`)
as unconfirmed.
