# Contributing

Thanks for your interest in Trace Agent.

This repository is the **open integration layer** for Tracefunds — the uAgent, the MCP
server, and the BSC USDC payment-adapter pattern. The Tracefunds trace engine and entity
labels are proprietary and live behind the API.

## Ways to contribute

- Improve the MCP tool ergonomics or add adapters for other MCP hosts.
- Harden the payment-verification flow (retries, edge cases, x402 compatibility).
- Documentation, examples, and integration guides for other agents.

## Development

```bash
python -m venv .venv && . .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
```

Please keep changes scoped to the integration layer. Pull requests that try to reconstruct
or expose the private trace engine will not be merged.

## Style

- Python 3.10+, type hints encouraged.
- `ruff` for linting (`line-length = 100`).
- Keep tools thin: orchestration here, heavy logic stays server-side.
