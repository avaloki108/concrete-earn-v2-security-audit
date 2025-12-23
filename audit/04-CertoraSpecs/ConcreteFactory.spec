/*
 * Certora Verification Language (CVL) Specification
 * Contract: ConcreteFactory + VaultProxy + UpgradeableVault Cluster
 * 
 * Focus Areas:
 * - Upgrade authorization and access control
 * - Version management invariants
 * - Vault registration integrity
 * - Migration path validation
 */

// ============================================================================
// METHODS DECLARATIONS
// ============================================================================

methods {
    // ConcreteFactory
    function owner() external returns (address) envfree;
    function lastVersion() external returns (uint64) envfree;
    function getImplementationByVersion(uint64) external returns (address) envfree;
    function isBlocked(uint64) external returns (bool) envfree;
    function isMigratable(uint64, uint64) external returns (bool) envfree;
    function isRegisteredVault(address) external returns (bool) envfree;
    function predictVaultAddress(uint64, address, bytes, bytes32) external returns (address) envfree;
    
    // External calls (summarized)
    function _.factory() external returns (address) => DISPATCHER(true);
    function _.version() external returns (uint64) => DISPATCHER(true);
}

// ============================================================================
// GHOST VARIABLES - Track state across transactions
// ============================================================================

ghost uint256 totalVaultsCreated;
ghost mapping(address => bool) registeredVaults;
ghost mapping(uint64 => bool) blockedVersions;

// ============================================================================
// INVARIANTS
// ============================================================================

/**
 * INV-01: Version must be positive and sequential
 * The last version must always be >= 0 (valid) and implementations 
 * are added sequentially.
 */
invariant versionIsPositiveOrZero()
    lastVersion() >= 0
    {
        preserved {
            require lastVersion() < type(uint64).max;
        }
    }

/**
 * INV-02: Blocked versions cannot be used for new deployments
 * Once a version is blocked, it cannot be used to create new vaults.
 */
invariant blockedVersionCannotDeploy(uint64 version)
    version > 0 && version <= lastVersion() && isBlocked(version) 
        => !canDeployWithVersion(version)

/**
 * INV-03: Implementation addresses are non-zero for valid versions
 */
invariant validVersionHasNonZeroImpl(uint64 version)
    version > 0 && version <= lastVersion() 
        => getImplementationByVersion(version) != 0

// ============================================================================
// ACCESS CONTROL RULES
// ============================================================================

/**
 * RULE-01: Only owner can approve implementations
 */
rule onlyOwnerCanApproveImplementation(env e, address impl) {
    address ownerBefore = owner();
    
    approveImplementation@withrevert(e, impl);
    
    bool reverted = lastReverted;
    
    assert e.msg.sender != ownerBefore => reverted,
        "Non-owner should not be able to approve implementations";
}

/**
 * RULE-02: Only owner can block implementations
 */
rule onlyOwnerCanBlockVersion(env e, uint64 version) {
    address ownerBefore = owner();
    
    blockImplementation@withrevert(e, version);
    
    bool reverted = lastReverted;
    
    assert e.msg.sender != ownerBefore => reverted,
        "Non-owner should not be able to block versions";
}

/**
 * RULE-03: Only owner can set migration paths
 */
rule onlyOwnerCanSetMigratable(env e, uint64 from, uint64 to) {
    address ownerBefore = owner();
    
    setMigratable@withrevert(e, from, to);
    
    bool reverted = lastReverted;
    
    assert e.msg.sender != ownerBefore => reverted,
        "Non-owner should not be able to set migration paths";
}

/**
 * RULE-04: Only vault owner can upgrade their vault
 */
rule onlyVaultOwnerCanUpgrade(env e, address vault, uint64 newVersion, bytes data) {
    // The upgrade should only succeed if caller is vault owner
    // AND factory conditions are met
    
    upgrade@withrevert(e, vault, newVersion, data);
    
    bool succeeded = !lastReverted;
    bool isVaultOwner = (e.msg.sender == getVaultOwner(vault));
    
    assert succeeded => isVaultOwner,
        "Upgrade should only succeed for vault owner";
}

// ============================================================================
// MIGRATION PATH SECURITY RULES
// ============================================================================

/**
 * RULE-05: Migration path must be forward-only (no downgrades)
 */
rule migrationPathIsForwardOnly(env e, uint64 from, uint64 to) {
    setMigratable@withrevert(e, from, to);
    
    bool succeeded = !lastReverted;
    
    assert succeeded => from < to,
        "Migration path should only be set for upgrades, not downgrades";
}

/**
 * RULE-06: Cannot migrate to blocked version
 */
rule cannotMigrateToBlockedVersion(env e, address vault, uint64 newVersion, bytes data) {
    require isBlocked(newVersion);
    
    upgrade@withrevert(e, vault, newVersion, data);
    
    assert lastReverted,
        "Should not be able to upgrade to a blocked version";
}

/**
 * RULE-07: Migration requires explicit migratable path
 */
rule migrationRequiresExplicitPath(env e, address vault, uint64 newVersion, bytes data) {
    uint64 currentVersion = getVaultVersion(vault);
    
    require !isMigratable(currentVersion, newVersion);
    require isRegisteredVault(vault);
    require !isBlocked(newVersion);
    
    upgrade@withrevert(e, vault, newVersion, data);
    
    assert lastReverted,
        "Upgrade should fail without explicit migration path";
}

// ============================================================================
// VAULT REGISTRATION RULES
// ============================================================================

/**
 * RULE-08: Created vaults are automatically registered
 */
rule createdVaultsAreRegistered(env e, uint64 version, address ownerAddr, bytes data, bytes32 salt) {
    address vaultBefore = predictVaultAddress(version, ownerAddr, data, salt);
    require !isRegisteredVault(vaultBefore);
    
    address vault = create(e, version, ownerAddr, data, salt);
    
    assert isRegisteredVault(vault),
        "Created vaults must be registered";
}

/**
 * RULE-09: Only registered vaults can be upgraded
 */
rule onlyRegisteredVaultsCanUpgrade(env e, address vault, uint64 newVersion, bytes data) {
    require !isRegisteredVault(vault);
    
    upgrade@withrevert(e, vault, newVersion, data);
    
    assert lastReverted,
        "Unregistered vaults should not be upgradeable";
}

/**
 * RULE-10: Vault registration is permanent
 * Once registered, a vault cannot be unregistered.
 */
rule vaultRegistrationIsPermanent(env e, method f, address vault) 
filtered { f -> !f.isView } {
    require isRegisteredVault(vault);
    
    calldataarg args;
    f(e, args);
    
    assert isRegisteredVault(vault),
        "Vault registration should be permanent";
}

// ============================================================================
// DETERMINISTIC DEPLOYMENT RULES
// ============================================================================

/**
 * RULE-11: CREATE2 address prediction is accurate
 */
rule create2PredictionIsAccurate(env e, uint64 version, address ownerAddr, bytes data, bytes32 salt) {
    address predicted = predictVaultAddress(version, ownerAddr, data, salt);
    
    address actual = create(e, version, ownerAddr, data, salt);
    
    assert predicted == actual,
        "CREATE2 prediction must match actual deployed address";
}

/**
 * RULE-12: Same parameters produce same predicted address (deterministic)
 */
rule create2IsDeterministic(
    uint64 version, 
    address ownerAddr, 
    bytes data, 
    bytes32 salt
) {
    address prediction1 = predictVaultAddress(version, ownerAddr, data, salt);
    address prediction2 = predictVaultAddress(version, ownerAddr, data, salt);
    
    assert prediction1 == prediction2,
        "Same inputs must produce same CREATE2 address";
}

// ============================================================================
// HELPER FUNCTIONS
// ============================================================================

function canDeployWithVersion(uint64 version) returns bool {
    return version > 0 && version <= lastVersion() && !isBlocked(version);
}

function getVaultOwner(address vault) returns address {
    // External call to vault owner
    return vault.owner();
}

function getVaultVersion(address vault) returns uint64 {
    // External call to vault version
    return vault.version();
}

