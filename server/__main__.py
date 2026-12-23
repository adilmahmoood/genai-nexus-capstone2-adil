"""Entry point for running the Veldra MCP server over stdio: `python -m server`."""

from .server import mcp

if __name__ == "__main__":
    mcp.run(transport="stdio")
