"""Live QDay Aevum Testnet (Chain ID 44005) verification probe for QGuard8004."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.aevum_rpc import encode_register_agent_calldata, probe_aevum_chain
from src.policy_engine import QGuardPolicyEngine, make_pq_commitment


def main() -> int:
    chain = probe_aevum_chain()
    if not chain.get("rpc_ok") or chain.get("chain_id") != 44005:
        print(f"FAIL: Live QDay Aevum probe failed: {chain}", file=sys.stderr)
        return 1

    engine = QGuardPolicyEngine()
    ok_res = engine.evaluate_x402_settlement(
        1,
        "0x9999999999999999999999999999999999991234",
        12.5,
        "qday-nonce-live-001",
    )
    replay_res = engine.evaluate_x402_settlement(
        1,
        "0x9999999999999999999999999999999999991234",
        12.5,
        "qday-nonce-live-001",
    )
    rogue_res = engine.evaluate_x402_settlement(
        3,
        "0x9999999999999999999999999999999999991234",
        5.0,
        "qday-nonce-rogue-001",
    )
    cd = encode_register_agent_calldata(
        make_pq_commitment("qday-alpha-research-v1"),
        "https://briantrivo.github.io/qguard8004-aevum/agent.json",
        25_000_000,
        100_000_000,
    )

    print(
        f"AEVUM_RPC OK chainId={chain['chain_id']} ({chain['chain_id_hex']}) "
        f"block=#{chain['block_number']} latency={chain['latency_ms']}ms"
    )
    print(
        f"TUSD8_LIVE addr={chain['tusd8']['address']} symbol={chain['tusd8']['symbol']} "
        f"decimals={chain['tusd8']['decimals']} supply={chain['tusd8']['total_supply_formatted']:,.2f}"
    )
    print(f"X402_OK={ok_res['decision']} REPLAY={replay_res['reason']} ROGUE={rogue_res['reason']}")
    print(f"CALLDATA_LEN={len(cd['calldata'])}")
    print("LIVE PROBE PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
