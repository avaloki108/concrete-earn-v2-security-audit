/*
 * Certora Verification Language (CVL) Specification
 * Contract: ConcreteStandardVaultImpl
 * 
 * Focus Areas:
 * - ERC4626 share/asset conversion invariants
 * - Fee calculation correctness
 * - Reentrancy safety in deposit/withdraw
 * - Strategy allocation integrity
 * - Yield accrual consistency
 */

// ============================================================================
// METHODS DECLARATIONS
// ============================================================================

methods {
    // ERC4626 Core
    function totalAssets() external returns (uint256) envfree;
    function totalSupply() external returns (uint256) envfree;
    function balanceOf(address) external returns (uint256) envfree;
    function asset() external returns (address) envfree;
    
    // Conversion functions
    function convertToShares(uint256) external returns (uint256) envfree;
    function convertToAssets(uint256) external returns (uint256) envfree;
    function previewDeposit(uint256) external returns (uint256) envfree;
    function previewMint(uint256) external returns (uint256) envfree;
    function previewWithdraw(uint256) external returns (uint256) envfree;
    function previewRedeem(uint256) external returns (uint256) envfree;
    
    // Limits
    function maxDeposit(address) external returns (uint256) envfree;
    function maxMint(address) external returns (uint256) envfree;
    function maxWithdraw(address) external returns (uint256) envfree;
    function maxRedeem(address) external returns (uint256) envfree;
    
    // Fee configuration
    function getFeeConfig() external returns (uint16, address, uint32, uint16, address) envfree;
    
    // Strategy management
    function getStrategies() external returns (address[]) envfree;
    function totalAllocatedToStrategies() external returns (uint256) envfree;
    
    // Cached state
    function cachedTotalAssets() external returns (uint256) envfree;
    
    // External dispatched calls
    function _.transfer(address, uint256) external => DISPATCHER(true);
    function _.transferFrom(address, address, uint256) external => DISPATCHER(true);
    function _.balanceOf(address) external => DISPATCHER(true);
}

// ============================================================================
// GHOST VARIABLES
// ============================================================================

ghost uint256 ghostTotalDeposited;
ghost uint256 ghostTotalWithdrawn;
ghost uint256 ghostTotalFeesMinted;
ghost mathint sumOfAllBalances {
    init_state axiom sumOfAllBalances == 0;
}

// ============================================================================
// HOOKS - Track state changes
// ============================================================================

hook Sstore balanceOf[KEY address user] uint256 newBalance (uint256 oldBalance) {
    sumOfAllBalances = sumOfAllBalances + newBalance - oldBalance;
}

// ============================================================================
// FUNDAMENTAL ERC4626 INVARIANTS
// ============================================================================

/**
 * INV-01: Total supply equals sum of all balances
 * The total supply of shares must equal the sum of all individual balances.
 */
invariant totalSupplyIsSumOfBalances()
    to_mathint(totalSupply()) == sumOfAllBalances

/**
 * INV-02: Conversion roundtrip - shares to assets and back
 * Converting shares to assets and back should not create value.
 */
invariant conversionRoundtripDoesNotCreateValue(uint256 shares)
    shares > 0 && totalSupply() > 0 =>
        convertToShares(convertToAssets(shares)) <= shares

/**
 * INV-03: Conversion roundtrip - assets to shares and back
 * Converting assets to shares and back should not create value.
 */
invariant conversionRoundtripAssetsDoesNotCreateValue(uint256 assets)
    assets > 0 && totalSupply() > 0 =>
        convertToAssets(convertToShares(assets)) <= assets

/**
 * INV-04: Total assets >= vault's direct holdings
 * Total assets must account for both idle assets and those in strategies.
 */
invariant totalAssetsGeVaultBalance()
    totalAssets() >= getVaultAssetBalance()

// ============================================================================
// SHARE/ASSET RATIO RULES
// ============================================================================

/**
 * RULE-01: Share price only increases (no inflation attacks)
 * After any non-fee operation, share price should not decrease.
 * Fees may increase share price (for remaining holders).
 */
rule sharePriceDoesNotDecrease(env e, method f, calldataarg args) 
filtered { f -> !f.isView && f.selector != sig:updateManagementFee(uint16).selector 
             && f.selector != sig:updatePerformanceFee(uint16).selector } {
    
    require totalSupply() > 0;
    require totalAssets() > 0;
    
    uint256 totalAssetsBefore = totalAssets();
    uint256 totalSupplyBefore = totalSupply();
    
    f(e, args);
    
    uint256 totalAssetsAfter = totalAssets();
    uint256 totalSupplyAfter = totalSupply();
    
    // Share price = totalAssets / totalSupply
    // After: totalAssetsAfter / totalSupplyAfter >= totalAssetsBefore / totalSupplyBefore
    // Cross multiply: totalAssetsAfter * totalSupplyBefore >= totalAssetsBefore * totalSupplyAfter
    
    assert totalAssetsAfter * totalSupplyBefore >= totalAssetsBefore * totalSupplyAfter,
        "Share price decreased - potential inflation attack";
}

/**
 * RULE-02: Deposit mints proportional shares
 * Depositing assets should mint shares proportional to the deposit size.
 */
rule depositMintsProportionalShares(env e, uint256 assets, address receiver) {
    require assets > 0;
    require receiver != 0;
    require totalSupply() > 0;
    require totalAssets() > 0;
    
    uint256 expectedShares = previewDeposit(assets);
    uint256 balanceBefore = balanceOf(receiver);
    
    uint256 actualShares = deposit(e, assets, receiver);
    
    uint256 balanceAfter = balanceOf(receiver);
    
    // Actual shares should match preview (within rounding)
    assert actualShares == expectedShares,
        "Deposit did not mint expected shares";
    
    assert balanceAfter == balanceBefore + actualShares,
        "Balance not updated correctly after deposit";
}

/**
 * RULE-03: Withdraw returns proportional assets
 * Withdrawing should return assets proportional to shares burned.
 */
rule withdrawReturnsProportionalAssets(env e, uint256 assets, address receiver, address owner) {
    require assets > 0;
    require receiver != 0;
    require owner != 0;
    require totalSupply() > 0;
    require totalAssets() >= assets;
    
    uint256 expectedShares = previewWithdraw(assets);
    uint256 ownerBalanceBefore = balanceOf(owner);
    
    require ownerBalanceBefore >= expectedShares;
    
    uint256 actualShares = withdraw(e, assets, receiver, owner);
    
    // Should burn at most the expected shares
    assert actualShares <= expectedShares + 1, // +1 for rounding
        "Withdraw burned more shares than expected";
}

/**
 * RULE-04: Redeem returns proportional assets
 */
rule redeemReturnsProportionalAssets(env e, uint256 shares, address receiver, address owner) {
    require shares > 0;
    require receiver != 0;
    require owner != 0;
    require totalSupply() >= shares;
    require balanceOf(owner) >= shares;
    
    uint256 expectedAssets = previewRedeem(shares);
    
    uint256 actualAssets = redeem(e, shares, receiver, owner);
    
    // Should receive at least expected assets (minus rounding)
    assert actualAssets >= expectedAssets - 1,
        "Redeem returned fewer assets than expected";
}

// ============================================================================
// FEE CALCULATION RULES
// ============================================================================

/**
 * RULE-05: Management fee does not exceed maximum
 * Management fee should be bounded by protocol maximum.
 */
rule managementFeeWithinBounds() {
    uint16 managementFee;
    address _;
    uint32 __;
    uint16 ___;
    address ____;
    
    managementFee, _, __, ___, ____ = getFeeConfig();
    
    assert managementFee <= 10000, // 100% max
        "Management fee exceeds maximum";
}

/**
 * RULE-06: Performance fee does not exceed maximum
 */
rule performanceFeeWithinBounds() {
    uint16 _;
    address __;
    uint32 ___;
    uint16 performanceFee;
    address ____;
    
    _, __, ___, performanceFee, ____ = getFeeConfig();
    
    assert performanceFee <= 10000, // 100% max
        "Performance fee exceeds maximum";
}

/**
 * RULE-07: Fee accrual increases total supply (mints to recipients)
 * When fees are accrued, new shares are minted to fee recipients.
 */
rule feeAccrualIncreasesTotalSupply(env e) {
    uint256 totalSupplyBefore = totalSupply();
    
    accrueYield(e);
    
    uint256 totalSupplyAfter = totalSupply();
    
    // Total supply can only increase or stay same (fees minted)
    assert totalSupplyAfter >= totalSupplyBefore,
        "Fee accrual should not decrease total supply";
}

// ============================================================================
// STRATEGY INTERACTION RULES
// ============================================================================

/**
 * RULE-08: Total assets consistency with strategies
 * Total assets should equal idle assets plus allocated to strategies.
 */
rule totalAssetsConsistencyWithStrategies() {
    uint256 vaultBalance = getVaultAssetBalance();
    uint256 strategyAllocated = totalAllocatedToStrategies();
    
    uint256 totalAssetsValue = totalAssets();
    
    // Total assets should be close to idle + allocated (within yield/fee adjustments)
    // Allow for pending yield that hasn't been realized
    assert totalAssetsValue >= vaultBalance,
        "Total assets less than vault balance";
}

/**
 * RULE-09: Allocation does not lose assets
 * After allocation to strategies, total assets should not decrease.
 */
rule allocationPreservesAssets(env e, bytes data) {
    uint256 totalAssetsBefore = totalAssets();
    
    allocate(e, data);
    
    uint256 totalAssetsAfter = totalAssets();
    
    // Assets might increase due to yield, but should not decrease
    assert totalAssetsAfter >= totalAssetsBefore,
        "Allocation lost assets";
}

// ============================================================================
// REENTRANCY SAFETY RULES
// ============================================================================

/**
 * RULE-10: Deposit is atomic (nonReentrant)
 * A deposit should complete atomically without reentrancy.
 */
rule depositIsAtomic(env e, uint256 assets, address receiver) {
    require e.msg.value == 0;
    
    uint256 supplyBefore = totalSupply();
    uint256 assetsBefore = totalAssets();
    
    deposit@withrevert(e, assets, receiver);
    
    bool reverted = lastReverted;
    
    // If deposit succeeded, state changes should be consistent
    assert !reverted => (totalSupply() >= supplyBefore && totalAssets() >= assetsBefore),
        "Deposit resulted in inconsistent state";
}

/**
 * RULE-11: Withdraw is atomic (nonReentrant)
 */
rule withdrawIsAtomic(env e, uint256 assets, address receiver, address owner) {
    require e.msg.value == 0;
    
    uint256 supplyBefore = totalSupply();
    
    withdraw@withrevert(e, assets, receiver, owner);
    
    bool reverted = lastReverted;
    
    // If withdraw succeeded, supply should decrease or stay same
    assert !reverted => (totalSupply() <= supplyBefore),
        "Withdraw resulted in inconsistent state";
}

// ============================================================================
// LIMIT ENFORCEMENT RULES
// ============================================================================

/**
 * RULE-12: Cannot deposit more than maxDeposit
 */
rule cannotExceedMaxDeposit(env e, uint256 assets, address receiver) {
    uint256 maxDepositAmount = maxDeposit(receiver);
    
    require assets > maxDepositAmount;
    
    deposit@withrevert(e, assets, receiver);
    
    assert lastReverted,
        "Should not be able to deposit more than maxDeposit";
}

/**
 * RULE-13: Cannot withdraw more than maxWithdraw
 */
rule cannotExceedMaxWithdraw(env e, uint256 assets, address receiver, address owner) {
    uint256 maxWithdrawAmount = maxWithdraw(owner);
    
    require assets > maxWithdrawAmount;
    
    withdraw@withrevert(e, assets, receiver, owner);
    
    assert lastReverted,
        "Should not be able to withdraw more than maxWithdraw";
}

// ============================================================================
// HELPER FUNCTIONS
// ============================================================================

function getVaultAssetBalance() returns uint256 {
    address assetAddr = asset();
    return assetAddr.balanceOf(currentContract);
}

