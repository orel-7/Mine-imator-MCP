"""FastMCP first, dependency-free MCP stdio fallback second.

The fallback implements the small standard JSON-RPC subset every MCP client
needs for tools: initialize, tools/list, tools/call, and ping. It keeps the
bridge usable if FastMCP cannot be installed because of a network issue.
"""
from __future__ import annotations

import inspect
import json
import sys
from typing import Any, Callable, get_type_hints

try:  # Prefer the requested FastMCP implementation when it is available.
    from fastmcp import FastMCP as FastMCP  # type: ignore[no-redef]
    USING_FASTMCP = True
except ModuleNotFoundError:
    USING_FASTMCP = False

    def _schema(fn: Callable[..., Any]) -> dict[str, Any]:
        properties: dict[str, Any] = {}
        required: list[str] = []
        hints = get_type_hints(fn)
        for parameter in inspect.signature(fn).parameters.values():
            if parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
                continue
            annotation = hints.get(parameter.name, parameter.annotation)
            properties[parameter.name] = {"type": "object" if annotation is dict or getattr(annotation, "__origin__", None) is dict else "string"}
            if parameter.default is inspect.Parameter.empty:
                required.append(parameter.name)
        return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}

    class FastMCP:  # noqa: D101 - compatibility surface mirrors FastMCP
        def __init__(self, name: str):
            self.name, self._tools = name, {}

        def tool(self):
            def register(fn: Callable[..., Any]) -> Callable[..., Any]:
                self._tools[fn.__name__] = fn
                return fn
            return register

        def run(self, transport: str = "stdio") -> None:
            if transport != "stdio":
                raise ValueError("The built-in MCP fallback supports stdio only")
            for raw in sys.stdin:
                try:
                    request = json.loads(raw)
                    method = request.get("method")
                    request_id = request.get("id")
                    if method == "notifications/initialized":
                        continue
                    if method == "initialize":
                        result = {"protocolVersion": request.get("params", {}).get("protocolVersion", "2025-03-26"), "capabilities": {"tools": {}}, "serverInfo": {"name": self.name, "version": "0.1.0"}}
                    elif method == "ping":
                        result = {}
                    elif method == "tools/list":
                        result = {"tools": [{"name": name, "description": inspect.getdoc(fn) or "", "inputSchema": _schema(fn)} for name, fn in self._tools.items()]}
                    elif method == "tools/call":
                        params = request.get("params", {})
                        fn = self._tools.get(params.get("name"))
                        if fn is None:
                            raise ValueError(f"Unknown tool: {params.get('name')}")
                        value = fn(**params.get("arguments", {}))
                        result = {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False, default=str)}], "isError": bool(isinstance(value, dict) and value.get("ok") is False)}
                    else:
                        raise ValueError(f"Unsupported MCP method: {method}")
                    if request_id is not None:
                        print(json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}), flush=True)
                except Exception as exc:  # Send protocol errors rather than corrupting stdout.
                    if 'request_id' in locals() and request_id is not None:
                        print(json.dumps({"jsonrpc": "2.0", "id": request_id, "error": {"code": -32603, "message": str(exc)}}), flush=True)
