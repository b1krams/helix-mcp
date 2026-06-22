@echo off
echo Starting Helix MCP Server... >&2
echo [INFO] To stop, press Ctrl+C or close this window. >&2
echo. >&2
#uv run python -m helix_mcp.server
uvx mcp-proxy --named-server-config config.json --allow-origin "*" --port 8001 --stateless
