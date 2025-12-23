# Mythril2 Symbolic Execution Analysis Summary

**Date**: December 22, 2025  
**Tool**: Mythril2 (myth2)  
**Analysis Mode**: Bytecode symbolic execution  
**Timeout**: 120s per contract  
**Max Depth**: 32  
**Transactions**: 2  

---

## FINDINGS SUMMARY

### ConcreteStandardVaultImpl

| Severity | SWC-ID | Title | Function | Description |
|----------|--------|-------|----------|-------------|
| **Medium** | SWC-110 | Exception State | constructor | An assertion violation was triggered in the constructor (sourceMap: 17684) |

**Details**: The constructor contains a path that can trigger an assertion violation. This typically indicates:
- Use of `assert()` for input validation (should use `require()`)
- Potential invariant violation in initialization logic
- Edge case in bytecode initialization

**Transaction Trace**:
- Initial state with attacker address `0xaffeaffeaffeaffeaffeaffeaffeaffeaffeaffe`
- Call to selector `0x95d89b41` (likely `symbol()`)

---

### TwoWayFeeSplitter

| Severity | SWC-ID | Title | Function | Description |
|----------|--------|-------|----------|-------------|
| **Medium** | SWC-110 | Exception State | fallback | An assertion violation was triggered in the fallback function |

**Details**: The FeeSplitter fallback contains a path that triggers an assertion. 

**Transaction Trace**:
1. Call to `0x8da5cb5b` (`owner()`)
2. Second call with empty calldata triggers assertion

**Risk Assessment**: 
- Assertion failures in fallback can block legitimate operations
- May indicate improper state initialization
- Could be exploited for DoS attacks

---

## RECOMMENDATIONS

### 1. Replace `assert()` with `require()` for Input Validation

```solidity
// BAD: Using assert for input validation
assert(condition);

// GOOD: Using require for input validation  
require(condition, "Error message");
```

### 2. Review Constructor Initialization Logic

The ConcreteStandardVaultImpl constructor inherits from multiple contracts. Ensure:
- All parent constructors are properly called
- Storage slots are properly initialized
- No implicit state assumptions

### 3. Review FeeSplitter Fallback

The TwoWayFeeSplitter should:
- Handle all fallback scenarios gracefully
- Not rely on assertions in fallback paths
- Consider adding `receive()` function for ETH handling

---

## CONTRACTS ANALYZED

| Contract | Bytecode Size | Findings | Status |
|----------|---------------|----------|--------|
| ConcreteStandardVaultImpl | ~70KB | 1 Medium | ✓ Completed |
| ConcreteAsyncVaultImpl | ~80KB | In Progress | Pending |
| TwoWayFeeSplitter | ~5KB | 1 Medium | ✓ Completed |
| BaseStrategy | ~15KB | Pending | Not analyzed |

---

## NEXT STEPS

1. Manual review of assertion locations in source code
2. Verify if assertions are intentional invariant checks or input validation errors
3. Cross-reference with Slither reentrancy findings
4. Create Certora specs to formally verify absence of assertion violations

---

*Full JSON results available in individual result files*

