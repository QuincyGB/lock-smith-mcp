"""Annotation tests: every tool declares all four MCP behaviour hints
as explicit booleans matching the handler's real semantics (some
directories, e.g. OpenAI's, reject tools missing any of the four).
Mirrors the published sibling wrappers' test_annotations.py."""

from __future__ import annotations

import asyncio

from lock_smith_mcp.server import mcp

EXPECTED = {
    "lock_audit": {
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
    "lock_approval_check": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
    "lock_contract_check": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
    "lock_re_audit": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    "lock_contract_watch": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    "lock_approval_watch": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
}


def test_all_tools_declare_all_four_hints():
    tools = asyncio.run(mcp.list_tools())
    assert {t.name for t in tools} == set(EXPECTED)
    for tool in tools:
        ann = tool.annotations
        assert ann is not None, tool.name
        got = {
            "readOnlyHint": ann.readOnlyHint,
            "destructiveHint": ann.destructiveHint,
            "idempotentHint": ann.idempotentHint,
            "openWorldHint": ann.openWorldHint,
        }
        assert all(isinstance(v, bool) for v in got.values()), (tool.name, got)
        assert got == EXPECTED[tool.name]
