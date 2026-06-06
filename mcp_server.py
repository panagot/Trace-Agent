"""Tracefunds MCP server.

Exposes the Tracefunds BSC fund-flow capabilities as MCP tools any host
(Cursor, Claude, another agent) can call. The tools are thin clients over the
Tracefunds API; tracing and labeling stay server-side.

Run:
    python mcp_server.py
"""

from __future__ import annotations

from typing import Any

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

from tracefunds_agent.client import ANALYSIS_MODES, TracefundsClient, TracefundsError
from tracefunds_agent.payments import create_payment_request

load_dotenv()

mcp = FastMCP("tracefunds")


@mcp.tool()
def list_analysis_modes() -> dict[str, Any]:
    """List the available Tracefunds analysis modes for BNB Smart Chain.

    Returns each mode with its expected input ('tx' or 'wallet'), USD price,
    and a one-line summary.
    """
    return {"chain": "bsc", "modes": ANALYSIS_MODES}


@mcp.tool()
async def triage_bsc(mode: str, target: str) -> dict[str, Any]:
    """Free, rate-limited preview for a BSC wallet or transaction.

    Args:
        mode: one of the keys from `list_analysis_modes` (e.g. 'single_tx').
        target: a transaction hash for 'single_tx', otherwise a wallet address.
    """
    try:
        async with TracefundsClient() as client:
            return await client.triage(mode, target)
    except TracefundsError as exc:
        return {"error": str(exc)}


@mcp.tool()
def create_payment_request_tool(mode: str) -> dict[str, Any]:
    """Create a USDC-on-BSC payment request for a paid report.

    Returns the treasury address, the USDC amount, and a unique reference ID the
    user should include so the backend can match their on-chain transfer.
    """
    try:
        return create_payment_request(mode).to_dict()
    except (TracefundsError, RuntimeError) as exc:
        return {"error": str(exc)}


@mcp.tool()
async def verify_bsc_payment(reference_id: str, tx_hash: str) -> dict[str, Any]:
    """Verify a USDC-on-BSC payment and obtain a one-time entitlement.

    Verification runs server-side; the entitlement returned here is required by
    `run_trace` and cannot be forged client-side.
    """
    try:
        async with TracefundsClient() as client:
            return await client.verify_payment(reference_id, tx_hash)
    except TracefundsError as exc:
        return {"error": str(exc)}


@mcp.tool()
async def run_trace(mode: str, target: str, entitlement: str) -> dict[str, Any]:
    """Run a paid Tracefunds report after payment has been verified.

    Args:
        mode: the analysis mode.
        target: transaction hash or wallet address, matching the mode's input.
        entitlement: the value returned by `verify_bsc_payment`.
    """
    try:
        async with TracefundsClient() as client:
            return await client.run_trace(mode, target, entitlement)
    except TracefundsError as exc:
        return {"error": str(exc)}


if __name__ == "__main__":
    mcp.run()
