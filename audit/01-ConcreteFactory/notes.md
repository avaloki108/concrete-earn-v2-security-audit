# ConcreteFactory — Audit Notes (initial)

## Contract context
- Path: `src/factory/ConcreteFactory.sol`
- Purpose: Deploy/upgrade vaults (standard/async/predeposit/bridged), manage implementation versions, wire allocation/fee/hook configs, seed roles, and emit deployments.

## Architecture touchpoints
- Deploy flow: new proxy -> initialize vault impl -> configure roles/params -> register vault.
- Upgrade flow: set impl version, upgrade proxy, propagate params.
- Dependencies: `VaultProxy`, `UpgradeableVault` implementations, allocation modules, role libs, hooks.
- External assumptions: ERC20 underlying asset correctness; governance/curator role integrity.

## Entry points to review
- `deploy...`/`create...` functions for each vault flavor.
- Implementation version setters/getters.
- Upgrade routines (e.g., `upgradeVault`, `setImplementation`, `setDefault...`).
- Role assignment during deployment (curator/governance/guardian/allocator/pauser).
- Parameter bounds: fees, caps, cooldowns, queue params (async), bridge params (bridged), predeposit activation.
- Events: deployment/upgrades for traceability.

## Roles & access control
- Identify role constants and who can:
  - Add/remove implementations.
  - Deploy vaults.
  - Upgrade vaults (proxy + impl).
  - Set allocation module / hooks / fee recipients.
- Ensure separation of duties; no single role should bypass multi-sig expectations for upgrades and critical params.

## Critical invariants / properties (to verify)
- Deployment:
  - Vault initialized exactly once; initializer cannot be reentered.
  - Correct implementation chosen (version mapping non-zero; no zero address).
  - Asset/decimals set consistently; preview math matches ERC4626 expectations.
- Upgrade safety:
  - Authorization enforced; no ability for untrusted caller to change impl/proxy.
  - Storage layout compatibility across versions (proxiable UUID checks in impls).
  - Upgrade emits events and preserves state (no reset of fees/roles/limits).
- Configuration:
  - Fee recipients non-zero; fee rates within bounds.
  - Allocation module address sanity (non-zero unless intentionally disabled).
  - Hooks: optional; if enabled, guarded and cannot brick deposit/withdraw paths.
- Registry/accounting:
  - Vault list/maps updated atomically; no duplicates; no orphaned entries.
  - Version pinning cannot be downgraded to malicious impl without auth.
- Security:
  - Reentrancy guards where external calls happen during deploy/init?
  - No user-controlled delegatecalls.
  - Deterministic salts? If so, ensure no front-run poisoning.

## Known tool signals to reconcile (Medusa/ItyFuzz/Slither/Echidna/Serena)
- Placeholder: review previous findings once available and map to above surfaces.
- Pay attention to: unchecked external call during init; missing auth on setImplementation; rounding/decimals mismatch in init params; event/registry inconsistencies.

## Manual review checklist
- [ ] Map role definitions to functions; verify modifiers.
- [ ] Trace deploy paths for each vault flavor and ensure consistent param validation.
- [ ] Inspect implementation registry (versions, default impls).
- [ ] Confirm upgrade function cannot set impl to EOA/zero; includes rollback test?
- [ ] Check initializer arguments forwarded to vault impls; ensure no uninitialized storage slots remain.
- [ ] Validate fee/limit bounds (percent caps, time units).
- [ ] Ensure hooks/modules cannot block forever or bypass auth.
- [ ] Confirm events emitted for all state changes (deploy/upgrade/config).

## Formal/advanced testing plan linkage
- Certora: specs for auth, version monotonicity (if intended), init-once, registry correctness.
- Mutation: target auth checks on setImplementation/upgrade, bounds on fee params.
- Gambit scenarios: rapid deploy/upgrade churn; misordered upgrades; zero-address impl attempts; hook/module swaps mid-flight.

## Open questions
- Are deployments permissionless? If yes, how are unsafe params bounded?
- Is there a cap on number of strategies/modules during deploy?
- Does factory enforce asset consistency when reusing proxies/impls?

## Next steps
- Pull source and annotate functions.
- Extract roles/constants from libs.
- Draft CVL specs for: (a) only-governance-upgrades, (b) no-zero-impl, (c) registry coherence.
- Design fuzz: deploy multiple vault flavors with adversarial params; attempt unauthorized upgrades.

## Function annotations (ConcreteFactory)
- `initialize(owner_)`: sets factory owner (UUPS/Ownable init). One-time initializer.
- `approveImplementation(implementation)`: onlyOwner; requires impl factory() == this; appends to `implementations` set; emits `ApprovedImplementation`.
- `blockImplementation(version)`: onlyOwner; marks blocked[version]=true; emits `Blocked`.
- `setMigratable(fromVersion,toVersion)`: onlyOwner; requires from<to and valid versions; marks migratable matrix; emits `Migratable`.
- `create(version, owner, data, salt)`: computes predicted address via `_computeBytecode`; pre-marks vaults[predicted]=true; deploys VaultProxy via Create2 with impl+init data; checks predicted==deployed; emits `Deployed`.
- `predictVaultAddress(version, owner, data, salt)`: pure address computation via Create2.
- `upgrade(vault,newVersion,data)` / `batchUpgrade(...)`: external entry -> `_upgrade`.
- `_upgrade(vault,newVersion,data)`: requires vault registered, caller is vault owner, newVersion>current, migratable[current][newVersion]=true, and not blocked; calls `upgradeToAndCall` on proxy with new impl and encoded `upgrade` init; emits `Migrated`.
- `lastVersion()`: returns implementations.length.
- `getImplementationByVersion(version)`: returns implementations.at(version-1); guarded by `checkVersion`.
- `isBlocked`, `isMigratable`, `isRegisteredVault`: view helpers.
- `registerVault(vault)`: onlyOwner; nonzero; not already registered; vault.factory() == this; marks vaults[vault]=true; emits `VaultRegistered`.
- `_authorizeUpgrade(newImplementation)`: UUPS hook; onlyOwner.

## Roles/constants (current contract + libs)
- Access control: only `OwnableUpgradeable` is used here (owner gates approve/block/migrate/register); vault upgrades further require vault’s own owner.
- Versions: `checkVersion` enforces 0 < version <= lastVersion(); `lastVersion` = implementations.length (ordering matters; no removals per storage lib note).
- Storage slot: `ConcreteFactoryBaseStorageLib.CONCRETE_FACTORY_STORAGE_SLOT` fixed; Enumerableset ordering required; removal forbidden to preserve version ordering.
- External role lib (`ConcreteV2RolesLib`) defines VAULT_MANAGER, HOOK_MANAGER, STRATEGY_MANAGER, ALLOCATOR, WITHDRAWAL_MANAGER (+ admins) — used by vault/alloc modules, note for later cross-file checks.

## Draft CVL specs (sketch)
- Only-governance-upgrades: For all `vault`, if `upgrade(vault, v, d)` succeeds then `msg.sender == OwnableUpgradeable(vault).owner()` AND `isRegisteredVault(vault)` AND `isMigratable(version(vault), v)` AND `!isBlocked(v)`. Add safety that factory owner alone can approve/block/migrate/register, enforce via `onlyOwner` on those functions.
- No-zero-impl: For all versions `v` in range, `getImplementationByVersion(v) != 0` AND `approveImplementation(0)` reverts. Also ensure `_computeBytecode` reverts if blocked/missing version (already via `require(!isBlocked)` and `getImplementationByVersion`).
- Registry coherence: If `create` returns `addr`, then `isRegisteredVault(addr)` is true and `addr == predictVaultAddress(...)`. For any `upgrade` call, `isRegisteredVault(vault)` must hold. RegisterVault sets vaults[vault]=true only when vault.factory() == this and not already registered.
- Additional: Migratable matrix symmetry not required, but enforce from<to; blocked versions not deployable/upgradeable.

## Fuzz design (Foundry/Echidna harness outline)
- Deploy flow fuzz:
  - Random sequences of `approveImplementation` (onlyOwner) with nonzero impls that return factory() correctly; assert lastVersion increments and ordering stable.
  - Attempt `create` with blocked versions or zero versions → expect revert; valid versions produce predictable address equal to `predictVaultAddress`.
  - Salt collisions: same params produce same predicted address; ensure pre-marked vaults prevents overwrite? (address collision will revert deploy).
- Upgrade flow fuzz:
  - Register random mock vaults (with factory() == this) then attempt upgrades:
    - Unauthorized caller → revert.
    - Non-registered vault → revert.
    - newVersion <= current → revert.
    - migratable=false or blocked → revert.
    - Successful upgrade triggers `Migrated`.
- Batch upgrade:
  - Mismatched data array length → revert.
  - Mixed cases with some invalid vaults to ensure loop reverts per iteration; consider harness to expect revert on first failing element.
- Property checks:
  - `isRegisteredVault(create(...))` == true post-deploy.
  - `lastVersion` monotonic non-decreasing.
  - Blocked versions cannot be used in `_computeBytecode`/deploy/upgrade.
  - Migratable matrix only true when from<to; blocked newVersion prevents upgrade even if migratable=true.