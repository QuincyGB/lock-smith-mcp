"""2026-12-11 route prune: /v1/re-audit is hidden from sale."""
import asyncio, httpx, pytest
from lock_smith_mcp.client import ROUTE_PRICES, LockSmithClient
from lock_smith_mcp.schemas import ROUTE_SCHEMAS
from lock_smith_mcp.server import mcp

def test_five_routes_only():
    assert ROUTE_PRICES == {"/v1/audit": 100000, "/v1/approval-check": 30000,
        "/v1/contract-check": 100000, "/v1/contract-watch": 30000,
        "/v1/approval-watch": 30000}
    assert set(ROUTE_SCHEMAS) == set(ROUTE_PRICES)
    assert "lock_re_audit" not in {t.name for t in asyncio.run(mcp.list_tools())}
    with pytest.raises(ValueError):
        LockSmithClient(http=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))).call_route("/v1/re-audit", {})
