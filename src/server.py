"""Zero-dependency HTTP REST server and static web host for QGuard8004 (Aevum Testnet)."""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from src.aevum_rpc import encode_register_agent_calldata, probe_aevum_chain
from src.policy_engine import QGuardPolicyEngine, make_pq_commitment

ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT_DIR / "web"
CONTRACT_PATH = ROOT_DIR / "contracts" / "QGuard8004Vault.sol"

ENGINE = QGuardPolicyEngine()


class QGuardHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, code: int, payload: Any) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(raw)

    def _send_text(self, code: int, text: str, content_type: str) -> None:
        raw = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/api/health":
            self._send_json(200, {"status": "ok", "service": "qguard8004-aevum", "chain_id": 44005})
            return

        if path == "/api/chain-status":
            self._send_json(200, probe_aevum_chain())
            return

        if path == "/api/agents":
            self._send_json(200, {"agents": ENGINE.list_agents(), "audit_log": ENGINE.state["audit_log"][:12]})
            return

        if path == "/api/calldata":
            label = qs.get("label", ["qday-alpha-research-v1"])[0]
            uri = qs.get("uri", ["https://briantrivo.github.io/qguard8004-aevum/agent.json"])[0]
            per_tx = int(float(qs.get("per_tx_tusd8", ["25"])[0]) * 1_000_000)
            daily = int(float(qs.get("daily_tusd8", ["100"])[0]) * 1_000_000)
            cd = encode_register_agent_calldata(make_pq_commitment(label), uri, per_tx, daily)
            self._send_json(200, cd)
            return

        if path == "/api/contract.sol":
            txt = CONTRACT_PATH.read_text(encoding="utf-8") if CONTRACT_PATH.exists() else ""
            self._send_text(200, txt, "text/plain; charset=utf-8")
            return

        if path in ("/", "/index.html"):
            idx = WEB_DIR / "index.html"
            if idx.exists():
                self._send_text(200, idx.read_text(encoding="utf-8"), "text/html; charset=utf-8")
                return

        if path == "/icon.svg":
            svg = WEB_DIR / "icon.svg"
            if svg.exists():
                self._send_text(200, svg.read_text(encoding="utf-8"), "image/svg+xml; charset=utf-8")
                return

        self._send_json(404, {"error": f"Not found: {path}"})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path != "/api/settle-x402":
            self._send_json(404, {"error": f"POST route not found: {parsed.path}"})
            return

        length = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            res = ENGINE.evaluate_x402_settlement(
                agent_id=int(body["agent_id"]),
                payee=str(body.get("payee", "0x9999999999999999999999999999999999991234")),
                amount_tusd8=float(body["amount_tusd8"]),
                payment_nonce=str(body["payment_nonce"]),
                resource_path=str(body.get("resource_path", "/v1/oracle/inference")),
            )
            self._send_json(200, res)
        except Exception as exc:
            self._send_json(400, {"error": str(exc)})


def run_server(port: int | None = None) -> None:
    bind_port = port or int(os.environ.get("PORT", "8830"))
    server = ThreadingHTTPServer(("127.0.0.1", bind_port), QGuardHandler)
    print(f"QGuard8004 Studio serving at http://127.0.0.1:{bind_port}/", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    run_server()
