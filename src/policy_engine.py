"""Deterministic ERC-8004 Agent Identity, Reputation & x402 tUSD8 Policy Guardrail Engine."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from src.aevum_rpc import AEVUM_EXPLORER_URL, TUSD8_ADDRESS


def make_pq_commitment(public_key_label: str) -> str:
    return "0x" + hashlib.sha256(f"ML-DSA-65:{public_key_label}".encode("utf-8")).hexdigest()


def default_registry_state() -> dict[str, Any]:
    return {
        "agents": {
            1: {
                "agent_id": 1,
                "name": "QDay Alpha Research Agent",
                "operator": "0x3cfb0922bdbc730c3f167b9ac857b8a7652c8341",
                "pq_key_commitment": make_pq_commitment("qday-alpha-research-v1"),
                "reputation_score": 92.4,  # out of 100
                "per_tx_cap_tusd8": 25.0,
                "daily_cap_tusd8": 100.0,
                "spent_today_tusd8": 12.5,
                "active": True,
                "validations": 18,
            },
            2: {
                "agent_id": 2,
                "name": "Aevum Treasury Arbitrage Bot",
                "operator": "0x7a16ff8270133fc063aa12d549cb419f70c19d82",
                "pq_key_commitment": make_pq_commitment("aevum-treasury-arb-v2"),
                "reputation_score": 81.0,
                "per_tx_cap_tusd8": 50.0,
                "daily_cap_tusd8": 250.0,
                "spent_today_tusd8": 210.0,
                "active": True,
                "validations": 9,
            },
            3: {
                "agent_id": 3,
                "name": "Unverified Rogue Scraper",
                "operator": "0xdead00000000000000000000000000000000bEEF",
                "pq_key_commitment": "0x" + ("0" * 64),  # missing valid PQ commitment
                "reputation_score": 41.5,  # below 70.0 minimum threshold
                "per_tx_cap_tusd8": 10.0,
                "daily_cap_tusd8": 20.0,
                "spent_today_tusd8": 0.0,
                "active": True,
                "validations": 1,
            },
        },
        "used_nonces": set(),
        "audit_log": [],
    }


class QGuardPolicyEngine:
    """Stateful x402 settlement & ERC-8004 trust guardrail simulator."""

    def __init__(self) -> None:
        self.state = default_registry_state()

    def list_agents(self) -> list[dict[str, Any]]:
        return [dict(v) for v in self.state["agents"].values()]

    def evaluate_x402_settlement(
        self,
        agent_id: int,
        payee: str,
        amount_tusd8: float,
        payment_nonce: str,
        resource_path: str = "/v1/oracle/inference",
    ) -> dict[str, Any]:
        agent = self.state["agents"].get(int(agent_id))
        if not agent:
            return self._deny(agent_id, payee, amount_tusd8, payment_nonce, "AGENT_NOT_FOUND", 404)

        if not agent["active"]:
            return self._deny(agent_id, payee, amount_tusd8, payment_nonce, "AGENT_INACTIVE", 403)

        if agent["pq_key_commitment"] == "0x" + ("0" * 64):
            return self._deny(agent_id, payee, amount_tusd8, payment_nonce, "MISSING_PQ_KEY_COMMITMENT", 403)

        if agent["reputation_score"] < 70.0:
            return self._deny(
                agent_id,
                payee,
                amount_tusd8,
                payment_nonce,
                f"REPUTATION_BELOW_THRESHOLD ({agent['reputation_score']} < 70.0)",
                403,
            )

        if amount_tusd8 <= 0:
            return self._deny(agent_id, payee, amount_tusd8, payment_nonce, "NON_POSITIVE_AMOUNT", 400)

        norm_nonce = str(payment_nonce).strip()
        if not norm_nonce or norm_nonce in self.state["used_nonces"]:
            return self._deny(agent_id, payee, amount_tusd8, norm_nonce, "REPLAY_NONCE_DETECTED", 409)

        if amount_tusd8 > agent["per_tx_cap_tusd8"]:
            return self._deny(
                agent_id,
                payee,
                amount_tusd8,
                norm_nonce,
                f"EXCEEDS_PER_TX_CAP ({amount_tusd8} > {agent['per_tx_cap_tusd8']} tUSD8)",
                403,
            )

        if agent["spent_today_tusd8"] + amount_tusd8 > agent["daily_cap_tusd8"]:
            return self._deny(
                agent_id,
                payee,
                amount_tusd8,
                norm_nonce,
                f"EXCEEDS_DAILY_CAP ({agent['spent_today_tusd8'] + amount_tusd8:.2f} > {agent['daily_cap_tusd8']} tUSD8)",
                403,
            )

        # Settlement approved: mutate state & emit deterministic SHA-256 settlement receipt
        self.state["used_nonces"].add(norm_nonce)
        agent["spent_today_tusd8"] = round(agent["spent_today_tusd8"] + amount_tusd8, 6)
        receipt_body = json.dumps(
            {
                "agent_id": agent["agent_id"],
                "operator": agent["operator"],
                "payee": payee,
                "token": TUSD8_ADDRESS,
                "amount_tusd8": amount_tusd8,
                "nonce": norm_nonce,
                "resource": resource_path,
                "pq_commitment": agent["pq_key_commitment"],
            },
            sort_keys=True,
        )
        tx_digest = "0x" + hashlib.sha256(receipt_body.encode("utf-8")).hexdigest()
        record = {
            "http_flow": "402 Payment Required -> 200 OK",
            "status_code": 200,
            "decision": "APPROVED_SETTLED",
            "reason": "ERC-8004 reputation + PQ commitment + tUSD8 caps + fresh nonce verified",
            "agent_id": agent["agent_id"],
            "agent_name": agent["name"],
            "payee": payee,
            "amount_tusd8": amount_tusd8,
            "payment_nonce": norm_nonce,
            "remaining_daily_cap_tusd8": round(agent["daily_cap_tusd8"] - agent["spent_today_tusd8"], 4),
            "receipt_hash": tx_digest,
            "explorer_token_url": f"{AEVUM_EXPLORER_URL}/token/{TUSD8_ADDRESS}",
        }
        self.state["audit_log"].insert(0, record)
        return record

    def _deny(
        self,
        agent_id: int,
        payee: str,
        amount_tusd8: float,
        nonce: str,
        reason: str,
        code: int,
    ) -> dict[str, Any]:
        record = {
            "http_flow": f"402 Payment Required -> {code} BLOCKED",
            "status_code": code,
            "decision": "BLOCKED_BY_POLICY",
            "reason": reason,
            "agent_id": int(agent_id),
            "payee": payee,
            "amount_tusd8": amount_tusd8,
            "payment_nonce": nonce,
        }
        self.state["audit_log"].insert(0, record)
        return record
