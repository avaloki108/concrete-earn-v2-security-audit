# Top-10 Financial-Flow-Critical Contracts (Concrete Earn V2)

_Primed using prior automated analyses (Medusa, ItyFuzz, Slither, Echidna) and Serena context; focused on contracts that directly move user funds, mint/burn shares, or route fees._

1) ConcreteFactory (`src/factory/ConcreteFactory.sol`)
   - Role: Permissionless deployment/upgrade of vaults; sets implementations and config for new proxies.
   - Financial touchpoints: Chooses vault implementation (async/standard/predeposit/bridged), seeds roles, and wiring for fee + allocation modules; misconfig can brick or misroute funds.
   - Hotspots: init/upgrade paths, implementation versioning, role gating, parameter bounds.

2) VaultProxy (`src/factory/VaultProxy.sol`)
   - Role: ERC1967 proxy fronting all vault implementations.
   - Financial touchpoints: Delegates every deposit/withdraw/fee action to impl; upgrade path is single choke-point.
   - Hotspots: upgrade authorization, rollback protection, storage layout consistency.

3) UpgradeableVault (`src/common/UpgradeableVault.sol`)
   - Role: Base upgrade logic shared by vaults.
   - Financial touchpoints: Controls implementation switching for live assets.
   - Hotspots: access control for upgrades, UUPS compliance, proxiable UUID, initializer replay.

4) ConcreteStandardVaultImpl (`src/implementation/ConcreteStandardVaultImpl.sol`)
   - Role: Core ERC4626 multi-strategy vault (synchronous withdrawals).
   - Financial touchpoints: share mint/burn, deposit/withdraw, fee accrual, strategy allocation hooks.
   - Hotspots: share math (rounding), fee skims, reentrancy around hooks/strategies, limits.

5) ConcreteAsyncVaultImpl (`src/implementation/ConcreteAsyncVaultImpl.sol`)
   - Role: Async withdrawal queue with state machine.
   - Financial touchpoints: pending withdrawal accounting, claim/settle flows, liquidity management.
   - Hotspots: queue state transitions, share-to-asset conversions, partial fills, griefing on batch windows.

6) ConcretePredepositVaultImpl (`src/implementation/ConcretePredepositVaultImpl.sol`)
   - Role: Handles predeposit phase before strategy activation.
   - Financial touchpoints: asset intake pre-activation, share issuance timing.
   - Hotspots: transition to active phase, refund/activation math, access to activate, double-activation guards.

7) ConcreteBridgedVaultImpl (`src/implementation/ConcreteBridgedVaultImpl.sol`)
   - Role: Bridged/remote-aware vault flavor.
   - Financial touchpoints: cross-domain deposits/withdrawals routing and accounting.
   - Hotspots: bridge message validation, replay/ordering, remote accounting drift, fee-on-bridge.

8) AllocateModule (`src/module/AllocateModule.sol`)
   - Role: Strategy allocation and rebalancing.
   - Financial touchpoints: moves vault assets among strategies, sets targets.
   - Hotspots: slippage/preview correctness, access control on allocate/deallocate, strategy health checks.

9) BaseStrategy + implementations (`src/periphery/strategies/BaseStrategy.sol`, `MultisigStrategy.sol`, etc.)
   - Role: Strategy-side custody and reporting.
   - Financial touchpoints: pull/push funds, harvest, report assets.
   - Hotspots: trusted roles on `withdrawToVault`/`deposit`, paused/guardian flows, accounting of unrealized PnL.

10) TwoWayFeeSplitter (`src/periphery/auxiliary/TwoWayFeeSplitter.sol`)
    - Role: Splits vault fees to recipients.
    - Financial touchpoints: receives fee stream from vaults; forwards to payees.
    - Hotspots: recipient updates, percentage math (rounding/skims), reentrancy on token callbacks.

Notes:
- Interfaces (`IConcrete*`, `IVaultProxy`, `IAllocateModule`) mirror the above; primary financial risk sits in implementations and upgrade surfaces.
- Hook system (`src/lib/Hooks.sol`, `UserDepositCapHook`) can gate flows but is secondary; include during per-contract audits when used.
- Prior tool runs (Medusa/ItyFuzz/Slither/Echidna) should be cross-referenced for any flagged paths in these components during deep dives.