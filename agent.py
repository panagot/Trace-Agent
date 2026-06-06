"""Trace Agent — Agentverse uAgent (Chat Protocol).

A conversational front door to Tracefunds on BNB Smart Chain. The agent:

    • parses a user message (BSC address / tx hash / natural language)
    • routes to the right analysis mode
    • returns a free triage preview
    • issues USDC payment instructions, then unlocks the paid report

Heavy tracing stays on the Tracefunds backend; this agent orchestrates only.

Run locally:
    python agent.py
Then open the printed Inspector URL to connect a Mailbox, or paste this code
into a Hosted Agent on https://agentverse.ai.
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from uuid import uuid4

from dotenv import load_dotenv
from uagents import Agent, Context, Protocol

try:
    # Standard ASI:One-compatible chat protocol.
    from uagents_core.contrib.protocols.chat import (
        ChatAcknowledgement,
        ChatMessage,
        TextContent,
        chat_protocol_spec,
    )
except ImportError as exc:  # pragma: no cover - helpful message if dep missing
    raise SystemExit(
        "The chat protocol module is required. Install/upgrade uagents:\n"
        "    pip install -U uagents\n"
        f"(import error: {exc})"
    )

from tracefunds_agent.client import ANALYSIS_MODES, TracefundsClient, TracefundsError, input_kind
from tracefunds_agent.payments import create_payment_request

load_dotenv()

AGENT_SEED = os.getenv("AGENT_SEED", "trace-agent-dev-seed-change-me")

agent = Agent(
    name="trace-agent",
    seed=AGENT_SEED,
    mailbox=True,
)

chat = Protocol(spec=chat_protocol_spec)

TX_RE = re.compile(r"0x[a-fA-F0-9]{64}")
ADDR_RE = re.compile(r"0x[a-fA-F0-9]{40}")

# Lightweight keyword routing for natural-language requests.
KEYWORD_MODES: list[tuple[str, str]] = [
    ("drain", "incident"),
    ("hack", "incident"),
    ("stolen", "incident"),
    ("approval", "approval_audit"),
    ("allowance", "approval_audit"),
    ("revoke", "approval_audit"),
    ("screen", "address_screen"),
    ("before i send", "address_screen"),
    ("safe to send", "address_screen"),
    ("outbound", "outbound_trace"),
    ("where did", "outbound_trace"),
    ("activity", "wallet_survey"),
    ("survey", "wallet_survey"),
]


def _now():
    return datetime.now(timezone.utc)


def _text(msg: str) -> ChatMessage:
    return ChatMessage(
        timestamp=_now(),
        msg_id=uuid4(),
        content=[TextContent(type="text", text=msg)],
    )


def route_mode(text: str, has_tx: bool) -> str:
    """Pick an analysis mode from the user's message."""
    lowered = text.lower()
    for keyword, mode in KEYWORD_MODES:
        if keyword in lowered:
            return mode
    # A bare transaction hash defaults to single-transaction decode.
    return "single_tx" if has_tx else "address_screen"


def extract_target(text: str, mode: str) -> str | None:
    """Pull a tx hash or wallet address from the message based on the mode."""
    if input_kind(mode) == "tx":
        match = TX_RE.search(text)
        return match.group(0) if match else None
    # Wallet modes: avoid matching the 40-char prefix of a 64-char tx hash.
    if TX_RE.search(text):
        return None
    match = ADDR_RE.search(text)
    return match.group(0) if match else None


def help_text() -> str:
    lines = [
        "I'm Trace Agent — on-chain fund-flow intelligence for BNB Smart Chain.",
        "Paste a BSC address or transaction hash, or tell me what happened.",
        "",
        "Modes I can run:",
    ]
    for key, meta in ANALYSIS_MODES.items():
        lines.append(f"  • {meta['label']} (${meta['price_usd']}) — {meta['summary']}")
    lines.append("")
    lines.append("Triage previews are free; full reports are paid in USDC on BSC.")
    return "\n".join(lines)


async def handle_request(text: str) -> str:
    has_tx = bool(TX_RE.search(text))
    has_addr = bool(ADDR_RE.search(text))

    if not has_tx and not has_addr:
        return help_text()

    mode = route_mode(text, has_tx)
    target = extract_target(text, mode)
    if not target:
        needed = "transaction hash" if input_kind(mode) == "tx" else "wallet address"
        return f"For a {ANALYSIS_MODES[mode]['label']} I need a BSC {needed}. Please paste it."

    meta = ANALYSIS_MODES[mode]

    # 1) Free triage preview.
    try:
        async with TracefundsClient() as client:
            preview = await client.triage(mode, target)
    except TracefundsError as exc:
        return f"I couldn't reach the triage service right now: {exc}"

    summary = preview.get("summary") or preview.get("message") or "Triage complete."

    # 2) Payment instructions for the full report.
    pay = create_payment_request(mode)
    return (
        f"Mode: {meta['label']} (${meta['price_usd']})\n"
        f"Target: {target}\n\n"
        f"Free preview:\n{summary}\n\n"
        f"To unlock the full report:\n{pay.instructions}\n\n"
        f"Reference: {pay.reference_id}\n"
        f"After paying, reply with your transaction hash and I'll verify it and run the report."
    )


@chat.on_message(ChatMessage)
async def on_chat(ctx: Context, sender: str, msg: ChatMessage) -> None:
    # Acknowledge receipt per the chat protocol.
    await ctx.send(
        sender,
        ChatAcknowledgement(timestamp=_now(), acknowledged_msg_id=msg.msg_id),
    )

    user_text = " ".join(
        c.text for c in msg.content if isinstance(c, TextContent)
    ).strip()

    if not user_text:
        await ctx.send(sender, _text(help_text()))
        return

    try:
        reply = await handle_request(user_text)
    except Exception as exc:  # noqa: BLE001 - never crash the chat loop
        ctx.logger.exception("request failed")
        reply = f"Something went wrong handling that: {exc}"

    await ctx.send(sender, _text(reply))


@chat.on_message(ChatAcknowledgement)
async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement) -> None:
    ctx.logger.debug(f"ack from {sender} for {msg.acknowledged_msg_id}")


agent.include(chat, publish_manifest=True)


if __name__ == "__main__":
    agent.run()
