"""Unit and HTTP API integration tests for QGuard8004 (Aevum Testnet)."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from src.aevum_rpc import (
    TUSD8_ADDRESS,
    decode_abi_string,
    decode_hex_int,
    encode_register_agent_calldata,
)
from src.policy_engine import QGuardPolicyEngine, make_pq_commitment
from src.server import QGuardHandler


class TestAevumRPCAndABI(unittest.TestCase):
    def test_decode_hex_int_variants(self) -> None:
        self.assertEqual(decode_hex_int("0xabe5"), 44005)
        self.assertEqual(decode_hex_int("0x4c3705"), 4994821)
        self.assertEqual(decode_hex_int(44005), 44005)

    def test_decode_abi_string_tusd8(self) -> None:
        raw = (
            "0x"
            + format(32, "064x")
            + format(5, "064x")
            + b"tUSD8".ljust(32, b"\x00").hex()
        )
        self.assertEqual(decode_abi_string(raw), "tUSD8")

    def test_encode_register_agent_calldata_structure(self) -> None:
        pq = make_pq_commitment("agent-alpha")
        cd = encode_register_agent_calldata(pq, "https://example.org/agent.json", 25_000_000, 100_000_000)
        self.assertTrue(cd["calldata"].startswith("0x"))
        self.assertEqual(cd["per_tx_cap_units"], 25_000_000)
        self.assertIn(TUSD8_ADDRESS, cd["explorer_token_url"])

    def test_solidity_contract_exists_and_implements_erc8004(self) -> None:
        sol_path = Path(__file__).resolve().parent.parent / "contracts" / "QGuard8004Vault.sol"
        self.assertTrue(sol_path.exists())
        src = sol_path.read_text(encoding="utf-8")
        self.assertIn("registerAgent", src)
        self.assertIn("settleX402Payment", src)
        self.assertIn("pqKeyCommitment", src)


class TestPolicyEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = QGuardPolicyEngine()

    def test_approved_settlement_updates_spent_today_and_returns_receipt(self) -> None:
        res = self.engine.evaluate_x402_settlement(1, "0x1111111111111111111111111111111111111111", 10.0, "nonce-001")
        self.assertEqual(res["status_code"], 200)
        self.assertEqual(res["decision"], "APPROVED_SETTLED")
        self.assertTrue(res["receipt_hash"].startswith("0x"))
        self.assertAlmostEqual(res["remaining_daily_cap_tusd8"], 77.5, places=2)

    def test_blocks_replay_nonce(self) -> None:
        first = self.engine.evaluate_x402_settlement(1, "0x1111111111111111111111111111111111111111", 5.0, "nonce-dup")
        second = self.engine.evaluate_x402_settlement(1, "0x1111111111111111111111111111111111111111", 5.0, "nonce-dup")
        self.assertEqual(first["status_code"], 200)
        self.assertEqual(second["status_code"], 409)
        self.assertEqual(second["reason"], "REPLAY_NONCE_DETECTED")

    def test_blocks_per_tx_cap_exceeded(self) -> None:
        res = self.engine.evaluate_x402_settlement(1, "0x1111111111111111111111111111111111111111", 40.0, "nonce-big")
        self.assertEqual(res["status_code"], 403)
        self.assertIn("EXCEEDS_PER_TX_CAP", res["reason"])

    def test_blocks_daily_cap_exceeded(self) -> None:
        res = self.engine.evaluate_x402_settlement(2, "0x1111111111111111111111111111111111111111", 45.0, "nonce-day")
        self.assertEqual(res["status_code"], 403)
        self.assertIn("EXCEEDS_DAILY_CAP", res["reason"])

    def test_blocks_missing_pq_commitment_and_low_reputation(self) -> None:
        res = self.engine.evaluate_x402_settlement(3, "0x1111111111111111111111111111111111111111", 2.0, "nonce-rogue")
        self.assertEqual(res["status_code"], 403)
        self.assertEqual(res["reason"], "MISSING_PQ_KEY_COMMITMENT")

    def test_blocks_unknown_agent_and_non_positive_amount(self) -> None:
        missing = self.engine.evaluate_x402_settlement(999, "0x1111", 5.0, "n1")
        bad_amt = self.engine.evaluate_x402_settlement(1, "0x1111", 0.0, "n2")
        self.assertEqual(missing["status_code"], 404)
        self.assertEqual(bad_amt["status_code"], 400)


class TestHTTPServer(unittest.TestCase):
    server: ThreadingHTTPServer
    thread: threading.Thread
    base_url: str

    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), QGuardHandler)
        port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def _opener(self) -> urllib.request.OpenerDirector:
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def test_health_agents_and_contract_endpoints(self) -> None:
        with self._opener().open(f"{self.base_url}/api/health", timeout=5) as r:
            self.assertEqual(r.status, 200)
            self.assertEqual(json.loads(r.read().decode())["chain_id"], 44005)
        with self._opener().open(f"{self.base_url}/api/agents", timeout=5) as r:
            self.assertEqual(r.status, 200)
            self.assertGreaterEqual(len(json.loads(r.read().decode())["agents"]), 3)
        with self._opener().open(f"{self.base_url}/api/contract.sol", timeout=5) as r:
            self.assertEqual(r.status, 200)
            self.assertIn("QGuard8004Vault", r.read().decode())

    def test_calldata_endpoint(self) -> None:
        with self._opener().open(f"{self.base_url}/api/calldata?per_tx_tusd8=15&daily_tusd8=90", timeout=5) as r:
            self.assertEqual(r.status, 200)
            data = json.loads(r.read().decode())
            self.assertEqual(data["per_tx_cap_units"], 15_000_000)

    def test_post_settle_x402_endpoint(self) -> None:
        body = json.dumps({
            "agent_id": 1,
            "payee": "0x2222222222222222222222222222222222222222",
            "amount_tusd8": 6.0,
            "payment_nonce": "http-nonce-001",
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/settle-x402",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self._opener().open(req, timeout=5) as r:
            self.assertEqual(r.status, 200)
            res = json.loads(r.read().decode())
            self.assertEqual(res["decision"], "APPROVED_SETTLED")

    def test_unknown_route_returns_404(self) -> None:
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._opener().open(f"{self.base_url}/api/nope", timeout=5)
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
