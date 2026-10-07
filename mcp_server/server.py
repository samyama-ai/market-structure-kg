"""MCP server for the Market Structure KG. Run: python -m mcp_server.server

Engine and tenant come from SAMYAMA_URL and SAMYAMA_GRAPH (etl/config.py). Needs: pip install -e '.[mcp]'
The tools themselves are in mcp_server/tools.py.
"""
from fastmcp import FastMCP

from etl.config import ENGINE_URL, GRAPH
from etl.helpers import Engine
from mcp_server import tools

mcp = FastMCP("marketstructure-kg")
db = Engine(ENGINE_URL, GRAPH)


@mcp.tool()
def run_cypher(query: str) -> list:
    """Run a read-only openCypher query on the graph and return its rows. Write clauses are refused."""
    return tools.run_cypher(db, query)


@mcp.tool()
def group_entities() -> list:
    """The market maker's own legal entities: name, LEI, country, and regulator and register number if any."""
    return tools.group_entities(db)


@mcp.tool()
def issuer_exposure(issuer_name: str, limit: int = 10) -> list:
    """ETFs holding an issuer's instruments (exact name, e.g. 'JPMorgan Chase & Co.'), value in USD millions,
    largest first. limit: 1 to 100 rows."""
    return tools.issuer_exposure(db, issuer_name, limit)


@mcp.tool()
def venue_funds(mic: str) -> list:
    """How many ETFs list on a venue (ISO MIC, e.g. 'ARCX'), and how many list there and nowhere else."""
    return tools.venue_funds(db, mic)


if __name__ == "__main__":
    mcp.run()
