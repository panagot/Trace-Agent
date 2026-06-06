"""Trace Agent — open integration layer for Tracefunds BSC fund-flow reports.

This package contains the reusable client and payment helpers shared by the
Agentverse uAgent (`agent.py`) and the Tracefunds MCP server (`mcp_server.py`).

The Tracefunds trace engine, entity labels and report generation are proprietary
and live behind the API; everything here is a thin, open client.
"""

from .client import ANALYSIS_MODES, TracefundsClient, TracefundsError
from .payments import PaymentRequest, create_payment_request

__all__ = [
    "ANALYSIS_MODES",
    "TracefundsClient",
    "TracefundsError",
    "PaymentRequest",
    "create_payment_request",
]

__version__ = "0.1.0"
