# Gambit Mutation Testing Summary

**Date**: December 22, 2025  
**Tool**: Gambit (Certora)  
**Purpose**: Validate test/spec coverage by generating code mutations  

---

## MUTATION STATISTICS

| Contract | Mutants Generated | Mutations Types |
|----------|------------------|-----------------|
| ConcreteStandardVaultImpl | 50 | RequireMutation, BinaryOpMutation, IfStatementMutation, DeleteExpressionMutation, SwapArgumentsOperatorMutation |
| ConcreteFactory | 30 | RequireMutation, BinaryOpMutation, IfStatementMutation |
| Conversion (lib) | 20 | BinaryOpMutation, SwapArgumentsOperatorMutation |

---

## KEY MUTATION CATEGORIES

### 1. RequireMutation (Critical)
- Mutations that change `require(condition)` to `require(true)` or `require(false)`
- Tests security-critical validation paths
- **Example**: `require(receiver != address(0))` → `require(true)`

### 2. BinaryOpMutation (High)
- Mutations that swap arithmetic operators (+, -, *, /)
- Tests mathematical correctness
- **Example**: `assets + totalAssetsBeforeDeposit` → `assets * totalAssetsBeforeDeposit`

### 3. IfStatementMutation (High)  
- Mutations that change if conditions to always true/false
- Tests branch coverage
- **Example**: `if (assets > maxAssets)` → `if (true)`

### 4. SwapArgumentsOperatorMutation (Medium)
- Mutations that swap comparison operands
- Tests boundary conditions
- **Example**: `_executeWithdraw(...) < assets` → `assets < _executeWithdraw(...)`

### 5. DeleteExpressionMutation (Medium)
- Mutations that remove side-effecting statements
- Tests statement necessity
- **Example**: `h.preDeposit(...)` → `assert(true)`

---

## NOTABLE MUTANTS FOR SECURITY REVIEW

### Mutant #1: Allocate Balance Check Bypass
```solidity
// Original
require(IERC20(asset()).balanceOf(address(this)) >= _lockedAssets(), InsufficientBalance());

// Mutant
require(false, InsufficientBalance());
```
**Impact**: If this check is removed, vault could allocate more assets than available.
**Test Coverage Required**: Fuzz test that attempts over-allocation.

### Mutant #2: Receiver Validation Bypass
```solidity
// Original
require(receiver != address(0), InvalidReceiver());

// Mutant
require(true, InvalidReceiver());
```
**Impact**: Allows deposit to address(0), burning user funds.
**Test Coverage Required**: Unit test with zero address receiver.

### Mutant #5: Deposit Limit Arithmetic
```solidity
// Original
assets + totalAssetsBeforeDeposit <= maxDepositAmount

// Mutant
assets * totalAssetsBeforeDeposit <= maxDepositAmount
```
**Impact**: Could allow deposits exceeding max limit.
**Test Coverage Required**: Edge case testing at deposit limits.

### Mutant #10: Withdraw Comparison Swap
```solidity
// Original
_executeWithdraw(...) < assets

// Mutant  
assets < _executeWithdraw(...)
```
**Impact**: Could revert valid withdrawals or allow invalid ones.
**Test Coverage Required**: Fuzz test withdrawal amounts.

---

## RECOMMENDATIONS

1. **Enhance Fuzz Testing**
   - Add invariant tests that would catch BinaryOpMutation and SwapArgumentsOperatorMutation
   - Current property tests in `test/property/` should be expanded

2. **Add Boundary Tests**
   - Test edge cases at maxDeposit, minWithdraw limits
   - Test with zero addresses, empty arrays

3. **Hook Coverage**
   - Ensure all hook paths (pre/post deposit/mint/withdraw/redeem) are tested
   - DeleteExpressionMutation on hooks should be caught by integration tests

4. **Certora Spec Integration**
   - Use these mutants to validate Certora specs
   - Specs should detect at least 80% of mutants (mutation score)

---

## NEXT STEPS

1. Run existing test suite against mutants to calculate mutation score
2. Identify surviving mutants (tests that don't catch the mutation)
3. Add targeted tests for surviving mutants
4. Re-run Certora Prover on mutated contracts to validate spec coverage

---

*Full mutation details in `gambit_results.json` files*

