#!/usr/bin/env bash
set -euo pipefail

# Certora run script for ConcreteFactory
# Requirements:
# - certora-cli installed and available in PATH
# - CERTORAKEY exported in the environment

ROOT_DIR="$(dirname "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)")/../.."
SPEC="${ROOT_DIR}/audit/01-ConcreteFactory/cvl/ConcreteFactory.spec"

echo "Running Certora on ConcreteFactory..."
echo "Root: ${ROOT_DIR}"
echo "Spec: ${SPEC}"

certoraRun \
  "${ROOT_DIR}/src/factory/ConcreteFactory.sol" \
  "${ROOT_DIR}/src/factory/VaultProxy.sol" \
  "${ROOT_DIR}/audit/01-ConcreteFactory/certora/CertoraMockVault.sol" \
  --verify ConcreteFactory:"${SPEC}" \
  --solc /home/dok/.local/bin/solc \
  --optimistic_loop \
  --loop_iter 3 \
  --packages \
      @openzeppelin="${ROOT_DIR}/node_modules/@openzeppelin" \
      @openzeppelin-contracts="${ROOT_DIR}/node_modules/@openzeppelin/contracts" \
      @openzeppelin-upgradeable="${ROOT_DIR}/node_modules/@openzeppelin/contracts-upgradeable" \
  --msg "ConcreteFactory invariants: owner-gated approvals, migratable/blocked constraints, registry coherence" \
  "$@"
