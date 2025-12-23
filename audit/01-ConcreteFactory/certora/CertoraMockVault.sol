pragma solidity ^0.8.24;

// SPDX-License-Identifier: MIT

import {IUpgradeableVault} from "../../../src/interface/IUpgradeableVault.sol";
import {OwnableUpgradeable} from "@openzeppelin-upgradeable/access/OwnableUpgradeable.sol";

/// @notice Minimal mock vault for Certora harnessing.
/// - Reports its factory
/// - Stores/updates version on initialize/upgrade
/// - Keeps last upgrade payload for inspection
contract CertoraMockVault is IUpgradeableVault, OwnableUpgradeable {
    address private immutable _factory;
    uint64 public version;
    bytes public lastData;

    constructor(address factory_) {
        _factory = factory_;
    }

    function factory() external view override returns (address) {
        return _factory;
    }

    function initialize(
        uint64 initialVersion,
        address owner_,
        bytes calldata data
    ) external override initializer {
        version = initialVersion;
        lastData = data;
        __Ownable_init(owner_);
    }

    function upgrade(uint64 newVersion, bytes calldata data) external override {
        // In production vaults this would be access-controlled; for harnessing we allow proof to drive caller.
        version = newVersion;
        lastData = data;
    }
}
