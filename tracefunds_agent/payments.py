"""BSC USDC pay-to-trace adapter helpers.

The pattern is deliberately simple and reusable by any paid agent service:

    1. create_payment_request(mode)  -> treasury, amount, reference_id
    2. user sends USDC on BSC to `treasury`, tagged with `reference_id`
    3. backend verifies the transfer on-chain and issues a one-time entitlement

Building this so it can later be expressed as an x402 payment flow for
cross-agent settlement (see docs/PAYMENTS.md).
"""

from __future__ import annotations

import os
import uuid
from dataclasses import asdict, dataclass

from .client import CHAIN, price_usd

# Binance-Peg USD Coin (USDC) on BNB Smart Chain.
DEFAULT_USDC_CONTRACT = "0x8AC76a51cc950d9822D68b83fE1Ad97B32Cd580d"


@dataclass(frozen=True)
class PaymentRequest:
    """A payment instruction a user (or agent) can fulfill on BSC."""

    chain: str
    mode: str
    amount_usd: int
    amount_usdc: str
    treasury_address: str
    usdc_contract: str
    reference_id: str
    instructions: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _treasury() -> str:
    addr = os.getenv("TREASURY_ADDRESS")
    if not addr:
        raise RuntimeError("TREASURY_ADDRESS is not configured (see .env.example).")
    return addr


def _usdc_contract() -> str:
    return os.getenv("USDC_CONTRACT", DEFAULT_USDC_CONTRACT)


def new_reference_id(mode: str) -> str:
    """Short, unique reference a user includes so the backend can match the transfer."""
    return f"TF-{mode}-{uuid.uuid4().hex[:12]}"


def create_payment_request(mode: str) -> PaymentRequest:
    """Build a USDC-on-BSC payment request for the given analysis mode."""
    amount = price_usd(mode)
    treasury = _treasury()
    reference = new_reference_id(mode)
    instructions = (
        f"Send {amount} USDC on BNB Smart Chain to {treasury}. "
        f"Include the reference '{reference}' in the transaction memo/data if your "
        f"wallet supports it, then share the transaction hash to unlock your report."
    )
    return PaymentRequest(
        chain=CHAIN,
        mode=mode,
        amount_usd=amount,
        amount_usdc=str(amount),
        treasury_address=treasury,
        usdc_contract=_usdc_contract(),
        reference_id=reference,
        instructions=instructions,
    )
