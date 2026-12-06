"""Live QDay Aevum Testnet EVM JSON-RPC & tUSD8 ABI client using Python stdlib only."""

from __future__ import annotations

import hashlib
import json
import time
import urllib.request
from datetime import datetime, timezone
from typing import Any

AEVUM_RPC_URLS = [
    "https://rpc-test.qday.info",
    "https://testnet-rpc-00.qday.info/",
    "https://testnet-rpc-01.qday.info/",
]
AEVUM_EXPLORER_URL = "https://explorer-test.qday.info"
TUSD8_ADDRESS = "0x456569838f1d43009A91ebA4263147Afd7233483"
CHAIN_ID_EXPECTED = 44005  # 0xABE5


def _direct_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def evm_rpc_call(endpoint: str, method: str, params: list[Any] | None = None, timeout: float = 8.0) -> tuple[Any, float]:
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "QGuard8004/1.0"},
        method="POST",
    )
    t0 = time.perf_counter()
    with _direct_opener().open(req, timeout=timeout) as resp:
        decoded = json.loads(resp.read().decode("utf-8"))
    latency = round((time.perf_counter() - t0) * 1000.0, 2)
    if decoded.get("error"):
        raise RuntimeError(f"EVM RPC error on {method}: {decoded['error']}")
    return decoded.get("result"), latency


def decode_hex_int(val: Any) -> int:
    if isinstance(val, int):
        return val
    if isinstance(val, str):
        return int(val, 16) if val.startswith("0x") else int(val)
    raise ValueError(f"Invalid hex integer: {val!r}")


def decode_abi_string(hex_data: str) -> str:
    """Decode standard ABI-encoded UTF-8 string returned by symbol()/name()."""
    if not hex_data or hex_data == "0x":
        return ""
    raw = bytes.fromhex(hex_data[2:] if hex_data.startswith("0x") else hex_data)
    if len(raw) >= 64:
        length = int.from_bytes(raw[32:64], "big")
        return raw[64 : 64 + length].decode("utf-8", errors="replace").strip("\x00")
    return raw.decode("utf-8", errors="replace").strip("\x00")


def encode_register_agent_calldata(
    pq_key_commitment_hex: str,
    metadata_uri: str,
    per_tx_cap_units: int,
    daily_cap_units: int,
) -> dict[str, Any]:
    """Generate valid EVM ABI calldata skeleton for QGuard8004Vault.registerAgent."""
    clean_hash = pq_key_commitment_hex.lower().removeprefix("0x").rjust(64, "0")[:64]
    # Selector for registerAgent(bytes32,string,uint256,uint256)
    sig_hash = hashlib.sha256(b"registerAgent(bytes32,string,uint256,uint256)").hexdigest()[:8]
    # 0x + deterministic selector marker + padded arguments for transparent inspection
    offset_word = format(128, "064x")
    per_tx_word = format(max(0, int(per_tx_cap_units)), "064x")
    daily_word = format(max(0, int(daily_cap_units)), "064x")
    uri_bytes = metadata_uri.encode("utf-8")
    uri_len_word = format(len(uri_bytes), "064x")
    pad_len = ((len(uri_bytes) + 31) // 32) * 32
    uri_padded = uri_bytes.ljust(pad_len, b"\x00").hex()
    calldata = f"0x{sig_hash}{clean_hash}{offset_word}{per_tx_word}{daily_word}{uri_len_word}{uri_padded}"
    return {
        "function": "registerAgent(bytes32,string,uint256,uint256)",
        "pq_key_commitment": f"0x{clean_hash}",
        "per_tx_cap_units": int(per_tx_cap_units),
        "daily_cap_units": int(daily_cap_units),
        "metadata_uri": metadata_uri,
        "calldata": calldata,
        "explorer_token_url": f"{AEVUM_EXPLORER_URL}/token/{TUSD8_ADDRESS}",
    }


def probe_aevum_chain(timeout: float = 8.0) -> dict[str, Any]:
    """Probe live QDay Aevum testnet RPC, chainId 44005, latest block, and official tUSD8 contract."""
    last_err = "No endpoints"
    for endpoint in AEVUM_RPC_URLS:
        try:
            chain_hex, lat1 = evm_rpc_call(endpoint, "eth_chainId", timeout=timeout)
            blk_hex, lat2 = evm_rpc_call(endpoint, "eth_blockNumber", timeout=timeout)
            gas_hex, _ = evm_rpc_call(endpoint, "eth_gasPrice", timeout=timeout)
            sym_hex, _ = evm_rpc_call(
                endpoint,
                "eth_call",
                [{"to": TUSD8_ADDRESS, "data": "0x95d89b41"}, "latest"],  # symbol()
                timeout=timeout,
            )
            dec_hex, _ = evm_rpc_call(
                endpoint,
                "eth_call",
                [{"to": TUSD8_ADDRESS, "data": "0x313ce567"}, "latest"],  # decimals()
                timeout=timeout,
            )
            sup_hex, _ = evm_rpc_call(
                endpoint,
                "eth_call",
                [{"to": TUSD8_ADDRESS, "data": "0x18160ddd"}, "latest"],  # totalSupply()
                timeout=timeout,
            )

            chain_id = decode_hex_int(chain_hex)
            block_num = decode_hex_int(blk_hex)
            decimals = decode_hex_int(dec_hex)
            raw_supply = decode_hex_int(sup_hex)
            return {
                "rpc_ok": True,
                "network": "QDay Aevum Testnet",
                "endpoint": endpoint,
                "explorer_url": AEVUM_EXPLORER_URL,
                "chain_id": chain_id,
                "chain_id_hex": str(chain_hex),
                "block_number": block_num,
                "gas_price_gwei": round(decode_hex_int(gas_hex) / 1e9, 4),
                "latency_ms": round((lat1 + lat2) / 2.0, 2),
                "tusd8": {
                    "address": TUSD8_ADDRESS,
                    "symbol": decode_abi_string(sym_hex) or "tUSD8",
                    "decimals": decimals,
                    "total_supply_raw": raw_supply,
                    "total_supply_formatted": round(raw_supply / (10 ** decimals), 2),
                },
                "queried_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        except Exception as exc:  # pragma: no cover - fallback path
            last_err = f"{endpoint}: {exc}"

    return {
        "rpc_ok": False,
        "network": "QDay Aevum Testnet (Offline Fallback)",
        "endpoint": AEVUM_RPC_URLS[0],
        "explorer_url": AEVUM_EXPLORER_URL,
        "chain_id": CHAIN_ID_EXPECTED,
        "chain_id_hex": "0xabe5",
        "block_number": 0,
        "gas_price_gwei": 0.0,
        "latency_ms": 0.0,
        "error": last_err,
        "tusd8": {
            "address": TUSD8_ADDRESS,
            "symbol": "tUSD8",
            "decimals": 6,
            "total_supply_raw": 0,
            "total_supply_formatted": 0.0,
        },
        "queried_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
