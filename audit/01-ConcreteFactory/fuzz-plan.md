concrete-earn-v2-bug-bounty/audit/01-ConcreteFactory/fuzz-plan.md
# ConcreteFactory — Fuzz Harness Plan

## Goals
- Stress deploy/upgrade mechanics, registry coherence, and owner gating.
- Exercise Create2 determinism, migratable/blocked matrices, and unauthorized paths.
- Detect edge-case regressions: zero-impl approvals, blocked version usage, version bounds, salt collisions, and stale registry entries.

## Harness Outline (Foundry/Echidna-style)
- Actors:
  - `factoryOwner` (authorized for approve/block/migrate/register/authorizeUpgrade).
  - `vaultOwnerA/B` (own vault proxies; only they can upgrade their vault).
  - `attacker` (unauthorized; attempts privilege escalation and misuse).
- Mocks:
  - `MockImpl` implementing `IUpgradeableVault` with `factory()` returning factory address, `version` storage, `initialize`, `upgrade`, and `owner` getter/setter.
  - `MockProxy` or direct `VaultProxy` configured to accept `upgradeToAndCall` to update impl and forward `upgrade`.
- Utilities:
  - Random bytes `data` for init/upgrade payloads.
  - Random salts for Create2.

## Invariants to Assert
- `lastVersion` monotonic non-decreasing after `approveImplementation`.
- `getImplementationByVersion(v) != address(0)` for all valid `v`.
- `blocked(v)` ⇒ `create` and `upgrade` with `v` revert.
- `migratable[from][to]` only meaningful when `from < to`; `upgrade` reverts if `to <= from` or matrix false.
- `isRegisteredVault(vault)` must be true before any successful `upgrade`.
- `create` result equals `predictVaultAddress` and is registered on success.
- Only vault owner may upgrade its vault; only factory owner may approve/block/migrate/register/authorizeUpgrade.
- Successful `upgrade` strictly increases `version`.

## Test Scenarios
1. **Approve Flow**
   - Approve random nonzero impls with correct `factory()`; expect `lastVersion`++.
   - Attempt approve with zero address or wrong `factory()`; expect revert.
2. **Create Flow**
   - Create with valid version/unblocked; assert deployed == predicted and registered.
   - Create with blocked version or invalid version (0 or > lastVersion); expect revert.
   - Salt collision with same params should revert deploy (already registered address).
3. **Block/Migrate Matrices**
   - Block version then attempt create/upgrade → revert.
   - Set migratable(from,to) with from>=to → revert.
   - Upgrade with migratable=false → revert.
4. **Upgrade Flow**
   - Register mock vaults; attempt unauthorized caller upgrade → revert.
   - Attempt upgrade to blocked version or <= current version → revert.
   - Successful upgrade updates version (monotonic) and emits `Migrated`.
5. **Batch Upgrade**
   - Mismatched arrays lengths → revert.
   - Mixed vaults: expect revert on first failing element; ensure state rollback per call.
6. **Register Vault**
   - onlyOwner can register; zero address or already registered → revert.
   - vault.factory() must equal factory; otherwise revert.
7. **Edge Cases**
   - Rapid sequences: approve→block→create/upgrade to blocked (should revert).
   - Random salts and data fuzz; ensure registry not corrupted.
   - `checkVersion` guards: fuzz invalid indices.

## Instrumentation / Coverage Hooks
- Track counters for `revert` vs `success` per entrypoint.
- Snapshot `lastVersion` before/after mutators.
- Capture predicted vs deployed address mismatch (should never happen).
- Emit logs for matrix toggles and version transitions.

## Foundry Cheatcodes (conceptual)
- `vm.expectRevert` for negative paths.
- `vm.assume` for constraining fuzz inputs (nonzero impl, valid factory()).
- `vm.prank`/`vm.startPrank` for actor switching.
- `vm.recordLogs` to assert events (Deployed, Migrated, ApprovedImplementation, Blocked, Migratable, VaultRegistered).

## Minimization Targets
- Unauthorized upgrade acceptance.
- Blocked version used for deploy/upgrade.
- Zero impl approved or used.
- Registry false negatives/positives (isRegisteredVault desync).
- Version non-monotonicity after upgrade.