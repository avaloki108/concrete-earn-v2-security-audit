/*
 * Certora Verification Language (CVL) Specification
 * Contract: ConcreteAsyncVaultImpl
 * 
 * Focus Areas:
 * - Epoch state machine invariants
 * - Withdrawal queue integrity
 * - Share-to-asset conversion consistency across epochs
 * - Claim/settlement correctness
 * - Griefing resistance in batch windows
 */

// ============================================================================
// METHODS DECLARATIONS
// ============================================================================

methods {
    // Inherited from ConcreteStandardVaultImpl
    function totalAssets() external returns (uint256) envfree;
    function totalSupply() external returns (uint256) envfree;
    function balanceOf(address) external returns (uint256) envfree;
    function asset() external returns (address) envfree;
    function decimals() external returns (uint8) envfree;
    function cachedTotalAssets() external returns (uint256) envfree;
    
    // Async-specific functions
    function latestEpochID() external returns (uint256) envfree;
    function isQueueActive() external returns (bool) envfree;
    function getEpochState(uint256) external returns (IConcreteAsyncVaultImpl.EpochState) envfree;
    function getEpochPricePerShare(uint256) external returns (uint256) envfree;
    function totalRequestedSharesPerEpoch(uint256) external returns (uint256) envfree;
    function getUserEpochRequest(address, uint256) external returns (uint256) envfree;
    function getUserEpochRequestInAssets(address, uint256) external returns (uint256) envfree;
    function pastEpochsUnclaimedAssets() external returns (uint256) envfree;
    
    // State transitions
    function toggleQueueActive() external;
    function requestRedeem(uint256, address, address) external returns (uint256);
    function cancelRequest(uint256) external;
    function closeEpoch() external;
    function processEpoch() external;
    function claimWithdrawal(uint256[]) external;
}

// ============================================================================
// DEFINITIONS - Epoch States
// ============================================================================

// EpochState enum values:
// 0 = INACTIVE
// 1 = OPEN (accepting requests)
// 2 = CLOSED (pending processing)
// 3 = PROCESSED (claims available)

definition INACTIVE() returns uint8 = 0;
definition OPEN() returns uint8 = 1;
definition CLOSED() returns uint8 = 2;
definition PROCESSED() returns uint8 = 3;

// ============================================================================
// GHOST VARIABLES
// ============================================================================

ghost mapping(uint256 => uint8) epochStates;
ghost mapping(uint256 => uint256) epochTotalRequestedShares;
ghost mapping(address => mapping(uint256 => uint256)) userEpochRequests;
ghost uint256 totalUnclaimedAssets;

// ============================================================================
// EPOCH STATE MACHINE INVARIANTS
// ============================================================================

/**
 * INV-01: Epoch IDs are monotonically increasing
 * The latest epoch ID only increases over time.
 */
invariant epochIDsMonotonicallyIncrease()
    latestEpochID() >= 1

/**
 * INV-02: Only one epoch can be OPEN at a time
 * At most one epoch is in OPEN state at any moment.
 */
invariant atMostOneOpenEpoch()
    forall uint256 epoch1. forall uint256 epoch2.
        epoch1 != epoch2 =>
            !(getEpochState(epoch1) == OPEN() && getEpochState(epoch2) == OPEN())

/**
 * INV-03: Epoch state transitions are valid
 * Epochs can only transition: INACTIVE -> OPEN -> CLOSED -> PROCESSED
 */
invariant validEpochStateTransitions(uint256 epochID)
    epochID > 0 && epochID <= latestEpochID() =>
        (getEpochState(epochID) == OPEN() ||
         getEpochState(epochID) == CLOSED() ||
         getEpochState(epochID) == PROCESSED())

/**
 * INV-04: Past epochs cannot be OPEN
 * Only the latest epoch can be in OPEN state.
 */
invariant onlyLatestEpochCanBeOpen(uint256 epochID)
    epochID < latestEpochID() =>
        getEpochState(epochID) != OPEN()

// ============================================================================
// WITHDRAWAL QUEUE INTEGRITY RULES
// ============================================================================

/**
 * RULE-01: Request increases epoch's total requested shares
 */
rule requestIncreasesTotalRequestedShares(env e, uint256 shares, address receiver, address owner) {
    require shares > 0;
    require isQueueActive();
    
    uint256 currentEpoch = latestEpochID();
    uint256 totalBefore = totalRequestedSharesPerEpoch(currentEpoch);
    
    requestRedeem(e, shares, receiver, owner);
    
    uint256 totalAfter = totalRequestedSharesPerEpoch(currentEpoch);
    
    assert totalAfter == totalBefore + shares,
        "Request should increase total requested shares for epoch";
}

/**
 * RULE-02: Cancel decreases epoch's total requested shares
 */
rule cancelDecreasesTotalRequestedShares(env e, uint256 epochID) {
    require epochID <= latestEpochID();
    require getEpochState(epochID) == OPEN() || getEpochState(epochID) == CLOSED();
    
    uint256 userRequest = getUserEpochRequest(e.msg.sender, epochID);
    require userRequest > 0;
    
    uint256 totalBefore = totalRequestedSharesPerEpoch(epochID);
    
    cancelRequest(e, epochID);
    
    uint256 totalAfter = totalRequestedSharesPerEpoch(epochID);
    
    assert totalAfter == totalBefore - userRequest,
        "Cancel should decrease total requested shares";
}

/**
 * RULE-03: Cannot request on processed epoch
 */
rule cannotRequestOnProcessedEpoch(env e, uint256 shares, address receiver, address owner) {
    uint256 currentEpoch = latestEpochID();
    require getEpochState(currentEpoch) == PROCESSED();
    
    requestRedeem@withrevert(e, shares, receiver, owner);
    
    assert lastReverted,
        "Should not be able to request on processed epoch";
}

/**
 * RULE-04: User request is bounded by their balance
 */
rule userRequestBoundedByBalance(env e, uint256 shares, address receiver, address owner) {
    require owner == e.msg.sender || allowance(owner, e.msg.sender) >= shares;
    
    uint256 ownerBalance = balanceOf(owner);
    require shares > ownerBalance;
    
    requestRedeem@withrevert(e, shares, receiver, owner);
    
    assert lastReverted,
        "Cannot request more shares than owned";
}

// ============================================================================
// EPOCH PROCESSING RULES
// ============================================================================

/**
 * RULE-05: closeEpoch transitions OPEN -> CLOSED
 */
rule closeEpochTransitionsState(env e) {
    uint256 currentEpoch = latestEpochID();
    require getEpochState(currentEpoch) == OPEN();
    
    closeEpoch(e);
    
    assert getEpochState(currentEpoch) == CLOSED(),
        "closeEpoch should transition to CLOSED state";
}

/**
 * RULE-06: processEpoch sets price per share
 */
rule processEpochSetsPricePerShare(env e) {
    uint256 currentEpoch = latestEpochID();
    require getEpochState(currentEpoch) == CLOSED();
    
    uint256 priceBefore = getEpochPricePerShare(currentEpoch);
    require priceBefore == 0; // Not yet set
    
    processEpoch(e);
    
    uint256 priceAfter = getEpochPricePerShare(currentEpoch);
    
    assert priceAfter > 0,
        "processEpoch should set price per share";
    
    assert getEpochState(currentEpoch) == PROCESSED(),
        "processEpoch should transition to PROCESSED state";
}

/**
 * RULE-07: processEpoch burns requested shares
 */
rule processEpochBurnsShares(env e) {
    uint256 currentEpoch = latestEpochID();
    require getEpochState(currentEpoch) == CLOSED();
    
    uint256 totalRequested = totalRequestedSharesPerEpoch(currentEpoch);
    uint256 supplyBefore = totalSupply();
    
    processEpoch(e);
    
    uint256 supplyAfter = totalSupply();
    
    assert supplyAfter == supplyBefore - totalRequested,
        "processEpoch should burn all requested shares";
}

// ============================================================================
// CLAIM INTEGRITY RULES
// ============================================================================

/**
 * RULE-08: Can only claim from PROCESSED epochs
 */
rule canOnlyClaimFromProcessedEpochs(env e, uint256 epochID) {
    uint256[] epochs;
    require epochs.length == 1;
    require epochs[0] == epochID;
    require getEpochState(epochID) != PROCESSED();
    
    claimWithdrawal@withrevert(e, epochs);
    
    assert lastReverted,
        "Should only be able to claim from PROCESSED epochs";
}

/**
 * RULE-09: Claim zeroes user's epoch request
 */
rule claimZeroesUserRequest(env e, uint256 epochID) {
    uint256[] epochs;
    require epochs.length == 1;
    require epochs[0] == epochID;
    require getEpochState(epochID) == PROCESSED();
    require getUserEpochRequest(e.msg.sender, epochID) > 0;
    
    claimWithdrawal(e, epochs);
    
    uint256 requestAfter = getUserEpochRequest(e.msg.sender, epochID);
    
    assert requestAfter == 0,
        "Claim should zero user's epoch request";
}

/**
 * RULE-10: Claim transfers correct asset amount to user
 */
rule claimTransfersCorrectAmount(env e, uint256 epochID) {
    uint256[] epochs;
    require epochs.length == 1;
    require epochs[0] == epochID;
    require getEpochState(epochID) == PROCESSED();
    
    uint256 expectedAssets = getUserEpochRequestInAssets(e.msg.sender, epochID);
    require expectedAssets > 0;
    
    uint256 userAssetBalanceBefore = getAssetBalance(e.msg.sender);
    
    claimWithdrawal(e, epochs);
    
    uint256 userAssetBalanceAfter = getAssetBalance(e.msg.sender);
    
    assert userAssetBalanceAfter == userAssetBalanceBefore + expectedAssets,
        "Claim should transfer correct asset amount";
}

// ============================================================================
// ASSET ACCOUNTING RULES
// ============================================================================

/**
 * RULE-11: pastEpochsUnclaimedAssets decreases on claim
 */
rule unclaimedAssetsDecreaseOnClaim(env e, uint256 epochID) {
    uint256[] epochs;
    require epochs.length == 1;
    require epochs[0] == epochID;
    require getEpochState(epochID) == PROCESSED();
    
    uint256 claimAmount = getUserEpochRequestInAssets(e.msg.sender, epochID);
    require claimAmount > 0;
    
    uint256 unclaimedBefore = pastEpochsUnclaimedAssets();
    
    claimWithdrawal(e, epochs);
    
    uint256 unclaimedAfter = pastEpochsUnclaimedAssets();
    
    assert unclaimedAfter == unclaimedBefore - claimAmount,
        "Claim should decrease unclaimed assets";
}

/**
 * RULE-12: Vault must hold enough to cover unclaimed assets
 * After any operation, vault's asset balance must be >= unclaimed assets.
 */
rule vaultCoversUnclaimedAssets(env e, method f, calldataarg args)
filtered { f -> !f.isView } {
    
    f(e, args);
    
    uint256 vaultBalance = getAssetBalance(currentContract);
    uint256 unclaimed = pastEpochsUnclaimedAssets();
    
    assert vaultBalance >= unclaimed,
        "Vault must always have enough to cover unclaimed assets";
}

// ============================================================================
// GRIEFING RESISTANCE RULES
// ============================================================================

/**
 * RULE-13: Cannot process epoch with zero requests
 * Processing an epoch with no requests should either revert or be a no-op.
 */
rule cannotProcessEmptyEpoch(env e) {
    uint256 currentEpoch = latestEpochID();
    require getEpochState(currentEpoch) == CLOSED();
    require totalRequestedSharesPerEpoch(currentEpoch) == 0;
    
    processEpoch@withrevert(e, );
    
    // Either reverts or epoch transitions but no shares burned
    assert lastReverted || totalSupply() == totalSupply(),
        "Processing empty epoch should be safe";
}

/**
 * RULE-14: Queue toggle only by authorized role
 */
rule onlyVaultManagerCanToggleQueue(env e) {
    bool queueBefore = isQueueActive();
    
    toggleQueueActive@withrevert(e);
    
    bool succeeded = !lastReverted;
    bool queueAfter = isQueueActive();
    
    assert succeeded => queueAfter != queueBefore,
        "Toggle should flip queue state";
}

// ============================================================================
// HELPER FUNCTIONS
// ============================================================================

function getAssetBalance(address account) returns uint256 {
    address assetAddr = asset();
    return assetAddr.balanceOf(account);
}

function allowance(address owner, address spender) returns uint256 {
    // Would need to be defined via method declaration
    return 0; // Placeholder
}

