"""MCP server (stdio) exposing LockSmith as six tools.

Run it with an MCP host (Claude Desktop, Cursor, any MCP client):

    lock-smith-mcp            # after pip install
    python -m lock_smith_mcp  # from a checkout

Configuration is entirely from the environment of whoever runs it:

    AGENT_PRIVATE_KEY   EVM private key (0x...) of YOUR wallet holding
                        USDC on Base — used to pay the $0.10/call x402
                        charge automatically. Never shared with the tool
                        author; the key stays on your machine.
    AGENT_KEY_FILE      Alternative: path to a file containing the key.
    LOCK_SMITH_URL   Override the service base URL
                        (default: production).
    LOCK_SMITH_MAX_AMOUNT_UNITS
                        Spend guard per call, in USDC micro-units
                        (default 100000 = $0.10, the known price).

With no signer configured the tool never pays: it returns the parsed
402 challenge as a structured error so the calling agent can see the
price, asset, network and payTo and decide what to do.
"""

from __future__ import annotations

import os
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .client import (
    DEFAULT_BASE_URL,
    DEFAULT_MAX_AMOUNT_UNITS,
    PaymentRequiredError,
    LockSmithClient,
    LockSmithError,
    load_account_from_env,
)

mcp = FastMCP("lock-smith")


def build_client(env: dict | None = None) -> LockSmithClient:
    env = os.environ if env is None else env
    max_units_raw = (env.get("LOCK_SMITH_MAX_AMOUNT_UNITS") or "").strip()
    return LockSmithClient(
        base_url=(env.get("LOCK_SMITH_URL") or DEFAULT_BASE_URL),
        account=load_account_from_env(env),
        max_amount_units=int(max_units_raw) if max_units_raw else None,
    )


def run_audit(
    endpoint_url: str, client: LockSmithClient | None = None
) -> dict[str, Any]:
    """The tool's logic, kept transport-free so tests can drive it with a
    mock HTTP client. Returns the audit JSON, or a structured error
    dict (payment_required / upstream_error)."""
    client = client or build_client()
    try:
        return client.get_audit(endpoint_url)
    except PaymentRequiredError as exc:
        return exc.structured_error()
    except LockSmithError as exc:
        return {
            "error": "upstream_error",
            "status": exc.status,
            "detail": exc.detail,
        }


# Annotations (all four hints, matching the published sibling wrappers):
# the audit is a pure read — unpaid probes only, nothing written or
# mutated server-side — so readOnly and idempotent hold; a repeat call
# re-runs the battery (it settles its own $0.10 x402 charge per call, a
# payment, not a state change). openWorld: it reaches the external
# LockSmith API and the audited endpoint over the public internet.
@mcp.tool(
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=True,
    )
)
def lock_audit(endpoint_url: str) -> dict[str, Any]:
    """Run LockSmith's automated security audit on one x402 endpoint.

    Calls LockSmith (POST /v1/audit, $0.10 USDC on Base via x402). The
    audit is an 8-check non-destructive battery run with UNPAID probes
    only — paywall presence, challenge sanity, garbage/forged payment
    rejection, exposure surface (.env/.git/debug paths), error hygiene,
    body-cap sanity, discovery consistency — and returns a verdict
    (SECURE / FINDINGS / EXPOSED) with per-check status and detail.
    These are automated security checks, not a penetration test.

    Args:
        endpoint_url: Full URL of the x402 endpoint (paid route) to audit.
    """
    return run_audit(endpoint_url)


def run_route(path: str, body: dict, client: LockSmithClient | None = None) -> dict[str, Any]:
    """Transport-free logic for the generated per-route tools."""
    client = client or build_client()
    try:
        return client.call_route(path, body)
    except PaymentRequiredError as exc:
        return exc.structured_error()
    except LockSmithError as exc:
        return {"error": "upstream_error", "status": exc.status, "detail": exc.detail}


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True))
def lock_approval_check(wallet_address: str) -> dict[str, Any]:
    "POST /v1/approval-check ($0.03 USDC on Base via x402). Read one Base wallet's risky ERC-20 token approvals: Approval events scanned over a stated recent block window, current allowances read on-chain, unlimited allowances and allowances to EOAs or unverified spender contracts flagged, with a plain risk summary and the coverage limits stated in every response."
    body: dict[str, Any] = {"wallet_address": wallet_address}
    return run_route('/v1/approval-check', body)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True))
def lock_contract_check(contract_address: str) -> dict[str, Any]:
    'POST /v1/contract-check ($0.10 USDC on Base via x402). Structural risk report for one Base contract: EIP-1967 proxy implementation/admin/beacon slots, owner presence, Blockscout source-verification status, and contract age, with a plain risk summary. Reports only signals actually read on-chain or from the explorer; it does not simulate trades or audit contract logic.'
    body: dict[str, Any] = {"contract_address": contract_address}
    return run_route('/v1/contract-check', body)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=True))
def lock_re_audit(endpoint_url: str) -> dict[str, Any]:
    'POST /v1/re-audit ($0.05 USDC on Base via x402). Re-audit one x402 endpoint and report ONLY what changed since its last audit: verdict change, observed challenge-term changes (price, payTo, network, asset), and per-check status/severity changes across the same eight checks /v1/audit runs. The baseline is the stored snapshot of the prior audit; with no audit on record this call runs the audit, stores the baseline, and says so.'
    body: dict[str, Any] = {"endpoint_url": endpoint_url}
    return run_route('/v1/re-audit', body)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=True))
def lock_contract_watch(contract_address: str) -> dict[str, Any]:
    "POST /v1/contract-watch ($0.03 USDC on Base via x402). Watch one Base contract's mutable risk fields: EIP-1967 proxy implementation/admin/beacon, owner(), and Blockscout source-verification status — the signals /v1/contract-check reads. First call stores the baseline snapshot and says so; later calls return only the deltas (implementation / admin / beacon / owner / verification changes) against it."
    body: dict[str, Any] = {"contract_address": contract_address}
    return run_route('/v1/contract-watch', body)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=True))
def lock_approval_watch(wallet_address: str) -> dict[str, Any]:
    "POST /v1/approval-watch ($0.03 USDC on Base via x402). Watch one Base wallet's ERC-20 token approvals: the /v1/approval-check scan (Approval events over a stated recent block window + current allowance reads) with a stored baseline. First call stores the baseline and says so; later calls return only NEW or CHANGED approvals since it, plus approvals that no longer appear in the scan."
    body: dict[str, Any] = {"wallet_address": wallet_address}
    return run_route('/v1/approval-watch', body)


def main() -> None:
    mcp.run()  # stdio transport


if __name__ == "__main__":
    main()
