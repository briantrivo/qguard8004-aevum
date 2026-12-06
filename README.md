# QGuard8004 — Post-Quantum ERC-8004 Agent Registry & `tUSD8` x402 Escrow for QDay Aevum

**Built for Aevum Builder Challenge #1 (QDay) on DoraHacks (`$1,500 USDT`)**

`QGuard8004` bridges **ERC-8004 Trustless Agent Identities** with **post-quantum key commitments (`pqKeyCommitment`)** and **bounded `tUSD8` x402 HTTP payment guardrails** running against the live **QDay Aevum Testnet (`Chain ID 44005 / 0xABE5`)**.

## Key Features
1. **Live QDay Aevum EVM JSON-RPC & `tUSD8` Probe (`src/aevum_rpc.py`)**
   - Queries `https://rpc-test.qday.info` (`eth_chainId`, `eth_blockNumber`, `eth_gasPrice`) and executes real `eth_call` reads against the official `tUSD8` contract (`0x456569838f1d43009A91ebA4263147Afd7233483`, 6 decimals).
2. **Post-Quantum ERC-8004 Registry + x402 Escrow Solidity Contract (`contracts/QGuard8004Vault.sol`)**
   - Enforces `bytes32 pqKeyCommitment` (ML-DSA / SPHINCS+ hash), minimum ERC-8004 reputation (`>= 70.0`), per-tx `tUSD8` cap, rolling 24h daily cap, and `bytes32 paymentNonce` anti-replay protection before `IERC20(tUSD8).transferFrom`.
3. **Interactive War Room & Static GitHub Pages Studio (`web/index.html`, `docs/index.html`)**
   - Dual-mode frontend connecting to Python REST API (`http://127.0.0.1:8830/`) locally or running standalone on GitHub Pages (`https://briantrivo.github.io/qguard8004-aevum/`).

## Quick Start (Zero External Runtime Dependencies)
Requires Python `3.10+`:
```bash
python -m unittest discover -s tests -v
python scripts/probe_live.py
python -m src.server
```

## License
MIT — see [LICENSE](LICENSE).
