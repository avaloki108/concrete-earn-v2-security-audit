# ConcreteFactory — CVL Spec Outline

## Scope
- Contract: `ConcreteFactory` (`src/factory/ConcreteFactory.sol`)
- Properties: upgrade authorization, implementation validity, registry coherence, migratable/blocked constraints, deterministic deployment correctness.
- Assumptions: Valid mocks for `VaultProxy` and `IUpgradeableVault` with functions `factory()`, `version()`, `upgradeToAndCall`, `initialize`, `upgrade`, and `owner()`.

## State/Model Notes
- `implementations` ordering is append-only (no removals).
- `vaults` mapping tracks factory-deployed or factory-registered proxies.
- `blocked` marks versions disallowed for deploy/upgrade.
- `migratable[from][to]` must hold for upgrades; `from < to`.

## Predicates / Helpers
- `isOwnerFactory(caller)` ↦ `caller == factory.owner()`.
- `isVaultOwner(caller, vault)` ↦ `caller == vault.owner()`.
- `validVersion(v)` ↦ `0 < v <= lastVersion()`.
- `impl(v)` ↦ `getImplementationByVersion(v)`.
- `blocked(v)` ↦ `isBlocked(v)`.
- `migratable(f,t)` ↦ `isMigratable(f,t)`.
- `registered(vault)` ↦ `isRegisteredVault(vault)`.

## Invariants

### INV-1: Implementation non-zero and in-range
```
forall v: uint64 ::
    validVersion(v) ==> impl(v) != 0
```

### INV-2: Blocked versions unusable for deploy/upgrade
```
forall v: uint64, owner: address, data: bytes, salt: bytes32 ::
    blocked(v) ==> revert_on(factory.create(v, owner, data, salt))
```
```
forall vault: address, vNew: uint64, data: bytes ::
    blocked(vNew) ==> revert_on(factory.upgrade(vault, vNew, data))
```

### INV-3: Migratable requires monotone version and flag
```
forall vault: address, vNew: uint64, data: bytes ::
    let vCur = vault.version() in
    (vNew <= vCur || !migratable(vCur, vNew)) ==> revert_on(factory.upgrade(vault, vNew, data))
```

### INV-4: Only vault owner can upgrade
```
forall vault: address, vNew: uint64, data: bytes, caller: address ::
    caller != vault.owner() ==> call_as(caller, factory.upgrade(vault, vNew, data)) reverts
```

### INV-5: Only factory owner can approve/block/migrate/register
```
forall impl: address, caller: address ::
    caller != factory.owner() ==> call_as(caller, factory.approveImplementation(impl)) reverts
```
(similar for `blockImplementation`, `setMigratable`, `registerVault`)

### INV-6: Registry coherence on create
```
forall v: uint64, owner: address, data: bytes, salt: bytes32 ::
    if !blocked(v) && validVersion(v) then
        let predicted = factory.predictVaultAddress(v, owner, data, salt) in
        let deployed = factory.create(v, owner, data, salt) in
        deployed == predicted && registered(deployed)
```

### INV-7: Registered prerequisite for upgrade
```
forall vault: address, vNew: uint64, data: bytes ::
    !registered(vault) ==> revert_on(factory.upgrade(vault, vNew, data))
```

### INV-8: Migrated emits newer version
```
forall vault: address, vNew: uint64, data: bytes ::
    if call_succeeds(factory.upgrade(vault, vNew, data)) then
        vNew > vault.version_before_call
```

## Temporal / Reentrancy (light)
- Factory functions are `nonpayable` and do not perform external callbacks except into proxy on upgrade; assume proxy upgradeToAndCall executes atomically. Assert no state changes after external failure (atomicity is enforced via revert).

## Harness Expectations
- Provide mock `VaultProxy` that honors `upgradeToAndCall` by setting its implementation and calling `upgrade(newVersion,data)` on mock impl.
- Provide mock `IUpgradeableVault` implementations where `factory()` returns the ConcreteFactory address and `version()` is stored state.
- Ensure `approveImplementation` is only successful when `implementation.factory() == this`.

## Mutation Targets (to kill)
- Removing owner checks on approve/block/migrate/register/authorizeUpgrade.
- Allowing zero impl in approveImplementation.
- Allowing upgrades without migratable or with blocked versions.
- Skipping registered check in upgrade.
- Ignoring predict vs deployed address mismatch.

## Notes
- lastVersion == implementations.length; checkVersion relies on this; no removals allowed (per storage lib).
- Batch upgrade reuses `_upgrade`; coverage via INV-3/4/7 suffices.