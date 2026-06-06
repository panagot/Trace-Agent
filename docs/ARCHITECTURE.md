# Architecture

Trace Agent is a thin orchestration layer. It does not run traces and does not
hold the payment gate — both live on the Tracefunds backend.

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

## Components

### Trace Agent (`agent.py`)

A uAgent that speaks the ASI:One-compatible Chat Protocol. It parses a message,
routes to one of the six modes, runs a free triage preview, and returns USDC
payment instructions. After payment it verifies the transfer and runs the report.

### Tracefunds MCP (`mcp_server.py`)

A `FastMCP` server exposing five tools: `list_analysis_modes`, `triage_bsc`,
`create_payment_request_tool`, `verify_bsc_payment`, and `run_trace`. Any MCP host
can call them, so the capability is reusable beyond this agent.

### Shared client (`tracefunds_agent/`)

`client.py` wraps the Tracefunds API; `payments.py` builds the USDC payment
request. These are shared by both entrypoints to keep behavior consistent.

## Deployment options on Agentverse

| Option | When to use |
|--------|-------------|
| **Hosted Agent** | Fastest. Paste `agent.py` into a new Agentverse agent; fully managed, discoverable. |
| **Mailbox Agent** | Run locally (`python agent.py`), connect via the Inspector URL; useful when you need libraries the hosted runtime restricts. |
| **Proxy** | Continuous local operation with marketplace visibility. |

The same code runs in all three modes — only the connection method differs.

## Statelessness

Hosted agents reset globals between calls; durable values (e.g. pending payment
references) should be kept in Agent Storage rather than module-level state.
