# Payments: BSC USDC pay-to-trace adapter

A small, reusable pattern for charging per agent action on BNB Smart Chain.

## Flow

```
create_payment_request(mode)
        → { treasury, amount_usdc, reference_id, usdc_contract, chain: "bsc" }

user sends USDC on BSC to `treasury` (amount = report tier), noting reference_id

verify_bsc_payment(reference_id, tx_hash)
        → backend confirms the on-chain USDC transfer to treasury for the
          expected amount, then issues a one-time `entitlement`

run_trace(mode, target, entitlement)
        → report unlocked
```

## Design rules

- **Server-side gate.** Verification and entitlement issuance happen on the
  Tracefunds backend. The agent and any MCP host are untrusted; they cannot mint
  entitlements.
- **One-time, tier-bound.** An entitlement unlocks exactly one report at one tier
  ($5 / $10 / $20). It is consumed on use.
- **Reference matching.** The `reference_id` lets the backend match a specific
  transfer to a specific request, even with identical amounts.
- **Idempotent verify.** Re-checking the same `tx_hash` returns the same result
  rather than issuing a second entitlement.

## Amounts

USDC on BNB Smart Chain (Binance-Peg, contract
`0x8AC76a51cc950d9822D68b83fE1Ad97B32Cd580d`) uses 18 decimals. Human amounts in
this repo are expressed in whole USDC; on-chain unit conversion is handled by the
backend during verification.

## Web fallback

Non-agent users can pay by card via Stripe checkout on
[tracefunds.app](https://tracefunds.app). The same entitlement model gates the
report regardless of payment method.

## Toward x402

The request/verify split maps cleanly onto an [x402](https://www.x402.org/)
payment flow (HTTP 402 challenge → payment proof → resource). Adopting x402 would
let other agents settle programmatically without bespoke reference handling. This
is on the roadmap; the current adapter is intentionally simple and explicit.
