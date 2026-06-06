# Trace Agent

**On-chain fund-flow intelligence for autonomous agents — on BNB Chain.**

Trace Agent is the open integration layer that lets any AI agent triage a BSC
wallet or transaction, take payment, and return a [Tracefunds](https://tracefunds.app)
fund-flow report. It ships two reusable pieces:

- a **hosted uAgent** for [Agentverse](https://agentverse.ai) (Chat Protocol, discoverable on ASI:One), and
- the **Tracefunds MCP server** — mode-aware tools any MCP host (Cursor, Claude, another agent) can call.

Payment uses a reusable **BSC USDC pay-to-trace adapter**: pay a treasury address with a
reference ID, the transfer is verified on-chain, and a one-time entitlement unlocks the report.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Chain: BNB Smart Chain](https://img.shields.io/badge/chain-BSC-F0B90B.svg)](https://www.bnbchain.org/)
[![Agentverse](https://img.shields.io/badge/runs%20on-Agentverse-5F4BB6.svg)](https://agentverse.ai)

---

## Table of contents

- [Why this exists](#why-this-exists)
- [Architecture](#architecture)
- [Analysis modes](#analysis-modes)
- [How payment works](#how-payment-works)
- [Repository layout](#repository-layout)
- [Quickstart](#quickstart)
- [MCP tools](#mcp-tools)
- [Use it from Cursor / Claude](#use-it-from-cursor--claude)
- [Configuration](#configuration)
- [Public vs private](#public-vs-private)
- [Roadmap](#roadmap)
- [Acknowledgements](#acknowledgements)
- [License](#license)

---

## Why this exists

Wallet drains, scam payments, and approval exploits happen in chat — Telegram, Discord,
agent front-ends — long before a victim opens a block explorer. Tracefunds already turns
public BSC data into reports people forward to exchanges and investigators. **Trace Agent
makes that capability callable by other agents**, with payment built in.

It is designed as **reusable infrastructure**, not a single-use wrapper:

- The **MCP tools** are generic enough for any agent to adopt.
- The **payment adapter** (request → on-chain verify → entitlement) is a pattern any
  paid agent service can reuse, and is built to extend toward [x402](https://www.x402.org/).

---

## Architecture

```
            ┌──────────────────────────────────────────────┐
   user /   │            Agentverse  ·  ASI:One             │
   agent ──▶│   Trace Agent (uAgent, Chat Protocol)         │
            │   • parse request   • route to mode           │
            │   • free triage     • payment instructions    │
            └───────────────┬───────────────┬──────────────┘
                            │               │
                  Tracefunds MCP        BSC USDC adapter
                 (this repo, open)     (request / verify)
                            │               │
                            ▼               ▼
            ┌──────────────────────────────────────────────┐
            │   Tracefunds API  (private backend)           │
            │   indexing · entity labels · report engine    │
            │   server-side payment gate / entitlements     │
            └───────────────┬──────────────────────────────┘
                            ▼
                    BNB Smart Chain (public data)
```

**Open (this repo):** the uAgent, the MCP server, the payment-adapter pattern, docs.
**Private:** the Tracefunds trace engine, entity labels, and report generation.

The agent never runs traces itself and never holds the payment gate. It orchestrates;
the Tracefunds backend verifies payment and produces the report.

---

## Analysis modes

Trace Agent routes each request to one of six live modes (more are planned). Pricing is
per report, by workload.

| Mode | Input | Price | What you get |
|------|-------|-------|--------------|
| `single_tx` | tx hash | **$5** | Decode one transaction — native, token and NFT movements, labeled counterparties |
| `address_screen` | wallet | **$10** | Risk-screen an address before you send or approve |
| `approval_audit` | wallet | **$10** | ERC-20 allowances + NFT operator approvals, risk-ranked, revoke links |
| `incident` | wallet | **$20** | Wallet drain / hack — full outflow map + verification checklist |
| `outbound_trace` | wallet | **$20** | Investigator-style follow-the-money on outgoing transfers |
| `wallet_survey` | wallet | **$20** | Neutral inbound/outbound activity summary |

Modes are served dynamically via `list_analysis_modes`, so adopters and new modes do not
require code changes in the agent shell.

---

## How payment works

```
1. Agent calls  create_payment_request(mode)
        → returns { treasury, amount_usdc, reference_id, chain: "bsc" }
2. User sends USDC on BSC to `treasury`, including `reference_id`.
3. Agent calls  verify_bsc_payment(reference_id, tx_hash)
        → Tracefunds backend confirms the on-chain transfer and issues a
          one-time entitlement for that report tier.
4. Agent calls  run_trace(mode, address|tx, entitlement)
        → full report returned, plus a link to the interactive case on tracefunds.app.
```

- The payment gate is enforced **server-side**. The agent cannot bypass it.
- Each entitlement is **single-use** and bound to one report tier.
- [Stripe](https://tracefunds.app) checkout remains the web fallback for non-agent users.

See [`docs/PAYMENTS.md`](./docs/PAYMENTS.md) for the full flow and the x402 direction.

---

## Repository layout

```
Trace-Agent/
├── agent.py                  # Agentverse uAgent entrypoint (Chat Protocol)
├── mcp_server.py             # Tracefunds MCP server entrypoint
├── tracefunds_agent/
│   ├── __init__.py
│   ├── client.py             # Tracefunds API client + ANALYSIS_MODES
│   └── payments.py           # BSC USDC payment-request / verify helpers
├── examples/
│   └── mcp-config.json       # Drop-in MCP host config (Cursor / Claude)
├── docs/
│   ├── ARCHITECTURE.md
│   └── PAYMENTS.md
├── .env.example
├── requirements.txt
├── pyproject.toml
├── CONTRIBUTING.md
└── LICENSE
```

---

## Quickstart

> Requires Python 3.10+.

```bash
git clone https://github.com/panagot/Trace-Agent.git
cd Trace-Agent
python -m venv .venv && . .venv/Scripts/activate   # Windows
# source .venv/bin/activate                        # macOS / Linux
pip install -r requirements.txt
cp .env.example .env        # then fill in the values
```

### Run the MCP server

```bash
python mcp_server.py
```

### Run the uAgent locally

```bash
python agent.py
```

The terminal prints an Agent Inspector URL. Open it to connect a **Mailbox** and make the
agent reachable from Agentverse, or paste the agent into a **Hosted Agent** on Agentverse
for a fully managed deployment. See [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md).

---

## MCP tools

| Tool | Purpose |
|------|---------|
| `list_analysis_modes()` | Return the available modes with input type and price |
| `triage_bsc(mode, target)` | Free, rate-limited preview (counts, top destination, basic labels) |
| `create_payment_request(mode)` | Return treasury address, USDC amount, and a unique reference ID |
| `verify_bsc_payment(reference_id, tx_hash)` | Verify the on-chain USDC transfer → entitlement |
| `run_trace(mode, target, entitlement)` | Run the paid report and return the result + report link |

All tools are thin clients over the Tracefunds API; the heavy lifting stays server-side.

---

## Use it from Cursor / Claude

Add the server to your MCP host config (see [`examples/mcp-config.json`](./examples/mcp-config.json)):

```json
{
  "mcpServers": {
    "tracefunds": {
      "command": "python",
      "args": ["mcp_server.py"],
      "env": {
        "TRACEFUNDS_API_BASE": "https://tracefunds.app/api",
        "TRACEFUNDS_API_KEY": "your_partner_api_key"
      }
    }
  }
}
```

Then ask your assistant things like *“Screen this BSC address before I send”* or
*“Decode this transaction hash.”*

---

## Configuration

Copy `.env.example` to `.env` and set:

| Variable | Description |
|----------|-------------|
| `TRACEFUNDS_API_BASE` | Base URL of the Tracefunds API (default `https://tracefunds.app/api`) |
| `TRACEFUNDS_API_KEY` | Partner key for authenticated calls |
| `AGENT_SEED` | Stable seed phrase so your agent keeps its address across restarts |
| `AGENTVERSE_API_KEY` | Agentverse key for mailbox / hosted registration |
| `BSC_RPC_URL` | BNB Smart Chain RPC endpoint |
| `TREASURY_ADDRESS` | Wallet that receives USDC payments |
| `USDC_CONTRACT` | USDC token contract on BSC |

---

## Public vs private

| Public (this repo) | Private (proprietary) |
|--------------------|------------------------|
| uAgent + Chat Protocol logic | Tracefunds trace engine |
| MCP server + tool definitions | Entity-label database |
| BSC USDC payment-adapter pattern | Report generation + UI |
| Docs, examples, config | Server-side entitlement store |

This repo is intentionally a **clean integration surface** other builders can read, fork,
and reuse. It does not expose Tracefunds’ core IP.

---

## Roadmap

- [ ] Hosted Trace Agent live on Agentverse + ASI:One discovery
- [ ] MCP package published with adoption guide
- [ ] BSC USDC pay-to-trace adapter (request → verify → entitlement)
- [ ] End-to-end demo: chat → on-chain pay → report, one mode per tier
- [ ] Tokenize the agent on [Agent Launch](https://agent-launch.ai)
- [ ] **x402** payment-flow compatibility for cross-agent settlement
- [ ] Additional modes exposed via `list_analysis_modes`

---

## Acknowledgements

Built for the **Agent Launch Flash Grants** program (Fetch.ai · BNB Chain).
Trace Agent is the open agent/payment layer on top of [tracefunds.app](https://tracefunds.app).

- Product: https://tracefunds.app
- Live demo: https://tracefunds.app/analyze
- Contact: hello@tracefunds.app

---

## License

[MIT](./LICENSE) © 2026 Panagiotis Pollis
