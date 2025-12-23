# Certora Setup for ConcreteFactory

This folder contains the harness and run script to check ConcreteFactory invariants via Certora Prover.

## Files
- `CertoraMockVault.sol`: Minimal `IUpgradeableVault` mock used in proofs (tracks `factory`, `version`, `lastData`, and ownership).
- `run.sh`: Wrapper to run Certora with the factory, proxy, interfaces, and mock.

## Requirements
- `certora-cli` installed and on your PATH.
- `CERTORAKEY` set in the environment.
- Node modules installed to resolve OpenZeppelin packages (`npm install` at repo root).
- Solidity 0.8.24 solver (configured via `--solc solc8.24` in the script).

## How to Run
From repo root:
```bash
./audit/01-ConcreteFactory/certora/run.sh
```
You can pass additional Certora flags after the script, e.g.:
```bash
./audit/01-ConcreteFactory/certora/run.sh --packages other=path --disable_auto_proofs
```

## What’s Proved (per `cvl/ConcreteFactory.spec`)
- Owner-gated `approveImplementation` / `blockImplementation` / `setMigratable` / `registerVault`.
- Vault-owner-only upgrades; must be registered.
- No blocked version usage in create/upgrade; migratable matrix and version monotonicity required.
- Implementation non-zero for valid versions.
- `create` matches `predictVaultAddress` and registers the vault.

## Tips
- If loops explode, adjust `--loop_iter` (default 3) in `run.sh`.
- For faster iteration, add `--rule <name>` to focus on a single invariant.
- To inspect counterexamples, rerun with `--verify ... --settings -enableEVMExtension true` for richer traces.
- Keep mocks minimal: they should only model storage touched by proofs (version, owner, factory).