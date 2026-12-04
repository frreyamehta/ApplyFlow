"""Optional stdio MCP server exposing Apply Flow's local knowledge lookup."""

import sqlite3

from mcp.server.fastmcp import FastMCP

from .knowledge_base import answer_question

mcp = FastMCP("Apply Flow")


@mcp.tool()
def search_local_knowledge(question: str) -> str:
    """Search the local candidate profile and project docs; cite evidence or say I don't know."""
    try:
        return answer_question(question)
    except (OSError, sqlite3.Error, ValueError):
        return "I don't know based on the indexed sources."


def main():
    """Run the MCP server over stdio for a local MCP host."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
