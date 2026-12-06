// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/**
 * @title QGuard8004Vault
 * @notice ERC-8004 Trustless Agent Identity + Post-Quantum Commitment Registry
 *         paired with an HTTP x402 tUSD8 spending-cap & nonce replay escrow on QDay Aevum.
 */
interface IERC20 {
    function transferFrom(address sender, address recipient, uint256 amount) external returns (bool);
    function balanceOf(address account) external view returns (uint256);
    function decimals() external view returns (uint8);
}

contract QGuard8004Vault {
    address public immutable tusd8Token;
    address public owner;

    struct AgentIdentity {
        address operator;
        bytes32 pqKeyCommitment; // ML-DSA / SPHINCS+ public key commitment hash
        string metadataUri;
        uint16 reputationScore;  // 0..1000 (700 = 70.0 threshold)
        uint256 perTxCap;        // in tUSD8 base units (6 decimals)
        uint256 dailyCap;        // rolling 24h cap
        uint256 spentToday;
        uint64 lastResetTime;
        bool active;
    }

    mapping(uint256 => AgentIdentity) public agents;
    mapping(bytes32 => bool) public usedPaymentNonces;
    uint256 public nextAgentId = 1;

    event AgentRegistered(uint256 indexed agentId, address indexed operator, bytes32 pqKeyCommitment, uint256 perTxCap, uint256 dailyCap);
    event ValidationRecorded(uint256 indexed agentId, uint16 newReputation, string evidenceRef);
    event X402PaymentSettled(uint256 indexed agentId, address indexed payee, uint256 amount, bytes32 paymentNonce);

    modifier onlyOwner() {
        require(msg.sender == owner, "ONLY_OWNER");
        _;
    }

    constructor(address _tusd8Token) {
        require(_tusd8Token != address(0), "ZERO_TOKEN");
        tusd8Token = _tusd8Token;
        owner = msg.sender;
    }

    function registerAgent(
        bytes32 pqKeyCommitment,
        string calldata metadataUri,
        uint256 perTxCap,
        uint256 dailyCap
    ) external returns (uint256 agentId) {
        require(pqKeyCommitment != bytes32(0), "PQ_COMMITMENT_REQUIRED");
        require(perTxCap > 0 && dailyCap >= perTxCap, "INVALID_CAPS");

        agentId = nextAgentId++;
        agents[agentId] = AgentIdentity({
            operator: msg.sender,
            pqKeyCommitment: pqKeyCommitment,
            metadataUri: metadataUri,
            reputationScore: 750,
            perTxCap: perTxCap,
            dailyCap: dailyCap,
            spentToday: 0,
            lastResetTime: uint64(block.timestamp),
            active: true
        });
        emit AgentRegistered(agentId, msg.sender, pqKeyCommitment, perTxCap, dailyCap);
    }

    function recordValidation(uint256 agentId, int16 delta, string calldata evidenceRef) external onlyOwner {
        AgentIdentity storage agent = agents[agentId];
        require(agent.active, "INACTIVE_AGENT");
        int256 updated = int256(uint256(agent.reputationScore)) + int256(delta);
        if (updated < 0) updated = 0;
        if (updated > 1000) updated = 1000;
        agent.reputationScore = uint16(uint256(updated));
        emit ValidationRecorded(agentId, agent.reputationScore, evidenceRef);
    }

    function settleX402Payment(
        uint256 agentId,
        address payee,
        uint256 amount,
        bytes32 paymentNonce
    ) external {
        AgentIdentity storage agent = agents[agentId];
        require(agent.active, "AGENT_INACTIVE");
        require(msg.sender == agent.operator || msg.sender == owner, "UNAUTHORIZED");
        require(payee != address(0) && amount > 0, "BAD_TRANSFER");
        require(agent.reputationScore >= 700, "REPUTATION_BELOW_70");
        require(!usedPaymentNonces[paymentNonce], "REPLAY_NONCE_USED");
        require(amount <= agent.perTxCap, "EXCEEDS_PER_TX_CAP");

        if (block.timestamp >= uint256(agent.lastResetTime) + 1 days) {
            agent.spentToday = 0;
            agent.lastResetTime = uint64(block.timestamp);
        }
        require(agent.spentToday + amount <= agent.dailyCap, "EXCEEDS_DAILY_CAP");

        usedPaymentNonces[paymentNonce] = true;
        agent.spentToday += amount;

        require(IERC20(tusd8Token).transferFrom(agent.operator, payee, amount), "TUSD8_TRANSFER_FAILED");
        emit X402PaymentSettled(agentId, payee, amount, paymentNonce);
    }
}
