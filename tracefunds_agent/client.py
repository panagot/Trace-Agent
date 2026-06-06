"""HTTP client for the (private) Tracefunds API.

This module is the open integration surface. It does not implement tracing,
labeling or report generation — it calls documented Tracefunds endpoints and
shapes the responses for an agent or MCP host.

All flows target BNB Smart Chain (BSC).
"""

from __future__ import annotations

import os
from typing import Any

import httpx

CHAIN = "bsc"

DEFAULT_TIMEOUT = 60.0


def _api_base() -> str:
    return os.getenv("TRACEFUNDS_API_BASE", "https://tracefunds.app/api").rstrip("/")


def _api_key() -> str:
    return os.getenv("TRACEFUNDS_API_KEY", "")


# Mode metadata is served to clients via `list_analysis_modes` so that adopters
# and new modes do not require changes in the agent shell.
ANALYSIS_MODES: dict[str, dict[str, Any]] = {
    "single_tx": {
        "price_usd": 5,
        "input": "tx",
        "label": "Single transaction",
        "summary": "Decode one transaction: native, token and NFT movements with labeled counterparties.",
    },
    "address_screen": {
        "price_usd": 10,
        "input": "wallet",
        "label": "Address risk screen",
        "summary": "Risk-screen an address before you send or approve: labels, recent activity, flags.",
    },
    "approval_audit": {
        "price_usd": 10,
        "input": "wallet",
        "label": "Approval & allowance audit",
        "summary": "ERC-20 allowances and NFT operator approvals, risk-ranked, with revoke links.",
    },
    "incident": {
        "price_usd": 20,
        "input": "wallet",
        "label": "Wallet drain / incident",
        "summary": "Map every outflow from a compromised wallet, with a verification checklist.",
    },
    "outbound_trace": {
        "price_usd": 20,
        "input": "wallet",
        "label": "Outbound fund trace",
        "summary": "Investigator-style follow-the-money on outgoing transfers only.",
    },
    "wallet_survey": {
        "price_usd": 20,
        "input": "wallet",
        "label": "Wallet activity survey",
        "summary": "Neutral inbound/outbound activity summary — no drain assumed.",
    },
}


def price_usd(mode: str) -> int:
    """Return the USD price for a mode, or raise if the mode is unknown."""
    if mode not in ANALYSIS_MODES:
        raise TracefundsError(f"Unknown mode '{mode}'. Valid modes: {', '.join(ANALYSIS_MODES)}")
    return int(ANALYSIS_MODES[mode]["price_usd"])


def input_kind(mode: str) -> str:
    """Return the expected input for a mode: 'tx' or 'wallet'."""
    if mode not in ANALYSIS_MODES:
        raise TracefundsError(f"Unknown mode '{mode}'.")
    return str(ANALYSIS_MODES[mode]["input"])


class TracefundsError(RuntimeError):
    """Raised when the Tracefunds API returns an error or is unreachable."""


class TracefundsClient:
    """Thin async client over the Tracefunds API.

    Example:
        async with TracefundsClient() as client:
            preview = await client.triage("single_tx", "0xabc...")
    """

    def __init__(self, base_url: str | None = None, api_key: str | None = None) -> None:
        self.base_url = (base_url or _api_base()).rstrip("/")
        self.api_key = api_key if api_key is not None else _api_key()

    async def __aenter__(self) -> "TracefundsClient":
        self._client = httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, headers=self._headers())
        return self

    async def __aexit__(self, *_: object) -> None:
        await self._client.aclose()

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        try:
            resp = await self._client.post(url, json=payload)
        except httpx.HTTPError as exc:  # network-level failure
            raise TracefundsError(f"Could not reach Tracefunds API: {exc}") from exc
        if resp.status_code == 402:
            raise TracefundsError("Payment required before running this trace.")
        if resp.status_code >= 400:
            raise TracefundsError(
                f"Tracefunds API error {resp.status_code}: {resp.text[:300]}"
            )
        return resp.json()

    async def triage(self, mode: str, target: str) -> dict[str, Any]:
        """Free, rate-limited preview for a mode (counts, top destination, labels).

        `target` is a transaction hash for `single_tx`, otherwise a wallet address.
        """
        price_usd(mode)  # validates the mode
        return await self._post(
            "/triage",
            {"chain": CHAIN, "mode": mode, "target": target},
        )

    async def run_trace(self, mode: str, target: str, entitlement: str) -> dict[str, Any]:
        """Run a paid report. `entitlement` is issued by `verify_bsc_payment`."""
        price_usd(mode)
        return await self._post(
            "/live-trace",
            {
                "chain": CHAIN,
                "mode": mode,
                "target": target,
                "entitlement": entitlement,
            },
        )

    async def verify_payment(self, reference_id: str, tx_hash: str) -> dict[str, Any]:
        """Ask the backend to verify an on-chain USDC transfer and issue an entitlement.

        Verification is performed server-side so the payment gate cannot be bypassed
        by the agent or any MCP host.
        """
        return await self._post(
            "/payments/verify",
            {"chain": CHAIN, "reference_id": reference_id, "tx_hash": tx_hash},
        )
