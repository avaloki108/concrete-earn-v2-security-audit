# TODO — Certora Prover, Certora Mutate, and Gambit Plan

## 1) Scope and Priorities
- Targets (in order): ConcreteFactory, VaultProxy, UpgradeableVault, ConcreteStandardVaultImpl, ConcreteAsyncVaultImpl, ConcretePredepositVaultImpl, ConcreteBridgedVaultImpl, AllocateModule, BaseStrategy/MultisigStrategy, TwoWayFeeSplitter.
- Focus: asset custody, share mint/burn math, async withdrawal state machine, allocation/strategy pulls, upgradeability, fee paths, bridge/remote flows.

## 2) Environment & Baseline
- Sync Foundry build (0.8.27), ensure remappings align with certora CLI.
- Extract interfaces for proofs: IConcrete* suite, IVaultProxy, IAllocateModule, strategies.
- Generate minimal harnesses for vault flavors (standard/async/predeposit/bridged) with stub strategies and mock ERC20.

## 3) Certora Prover (CP) — Specs
- Safety invariants:
  - Conservation: totalAssets + external strategy assets tracks deposits - withdrawals - fees.
  - Share math: previewDeposit/mint/redeem/withdraw monotonicity and bounded rounding error.
  - Async queue: no premature claims; settled ≤ requested; state transitions valid (Queued → Pending → Claimable/Expired).
  - Allocation: only authorized rebalances; no asset loss on allocate/deallocate; slippage bounds respected.
  - Fee splitter: sum of splits == 100%; no stuck fees; recipients updatable only by auth; reentrancy-safe.
  - Upgrades: only authorized; proxiableUUID matches; storage layout stable (no slot clobber).
- Temporal properties:
  - No reentrancy on deposit/withdraw/claim/settle/fund movements (use non-reentrant or guarded).
  - Liveness: queued withdrawals eventually become claimable or revert to safe state.
- Access control:
  - Roles (curator/governance/guardian/allocator/pauser) gate sensitive paths; hooks cannot bypass auth.
- Bridge/remote (bridged vault):
  - Messages validated once; no replay; remote totals consistent with local accounting.

## 4) Certora Prover — Methodology
- Write CVL specs per contract; reuse shared library lemmas for ERC4626 math and allocation accounting.
- Model external calls: strategies abstracted with ghost balances; ERC20 with fee-on-transfer toggle.
- Use modular proofs: start with VaultProxy/UpgradeableVault (upgrade safety), then Standard vault (core math), then Async (state machine), then Predeposit/Bridged, then AllocateModule, then strategies, then FeeSplitter.
- Run CP with incremental strengthening; capture counterexamples and add assumptions/aux lemmas sparingly.

## 5) Certora Mutate — Mutation Campaign
- Mutation targets: deposit/withdraw/share math, fee calculation, async settlement bounds, allocation slippage checks, role checks, upgrade guards.
- Exclusions: trivial style/rename mutants; keep semantic-affecting paths only.
- Goal: ensure specs kill mutants; expand specs if survivors appear (esp. rounding, access control, queue invariants).

## 6) Gambit — Scenario Generation
- Derive high-value scenarios:
  - Rapid deposit/withdraw cycles with small dust amounts (rounding).
  - Async queue churn with partial fills and overlapping epochs.
  - Allocation with adversarial strategy reports (over/under-report).
  - Upgrade mid-flight (pending withdrawals, active allocations).
  - Fee recipient changes while fees in flight; reentrancy via ERC777-like tokens.
  - Bridged vault: out-of-order messages, delayed fills, replay attempts.
- Map Gambit tests to Foundry/Echidna harnesses; reuse handlers where possible.
- Capture seeds and minimized traces; feed back into specs (CP) and mutation survivors.

## 7) Deliverables Checklist
- [ ] CVL spec set for each contract (core + periphery).
- [ ] Harness stubs/mocks for ERC20/strategies/hooks.
- [ ] CP run scripts with profiles (quick vs. deep).
- [ ] Mutation config and survivor analysis.
- [ ] Gambit scenario suite + seeds + minimized traces.
- [ ] Findings log with triage (true issues vs. spec gaps).

## 8) Execution Order (initial)
1. VaultProxy + UpgradeableVault (upgrade safety).
2. ConcreteStandardVaultImpl (baseline ERC4626 math).
3. ConcreteAsyncVaultImpl (queue/state machine).
4. AllocateModule (strategy moves).
5. Strategies (Base/Multisig) and TwoWayFeeSplitter.
6. ConcretePredepositVaultImpl.
7. ConcreteBridgedVaultImpl.
8. Cross-check survivors with Gambit traces; refine specs and rerun CP/Mutate.

## 9) Notes
- Keep proofs incremental; avoid over-constraining assumptions.
- Track gas/time budgets for CP; prioritize safety invariants before liveness.
- Document each counterexample root cause and whether it is a true bug or spec hole.