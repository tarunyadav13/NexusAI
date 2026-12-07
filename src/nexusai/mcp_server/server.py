import os
import json
import logging
from pathlib import Path

import psycopg
from mcp.server.fastmcp import FastMCP

from nexusai.retrieval.hybrid_retriever import HybridRetriever
from nexusai.agentic.graph import build_agentic_graph
from nexusai.agentic.web_search import WebSearchService
from nexusai.ingestion.url_loader import URLLoader
from nexusai.database.sql_agent import query_enterprise_db, get_compact_schema


logging.basicConfig(
    level=logging.INFO,
    stream=__import__("sys").stderr,
)
logger = logging.getLogger(__name__)

MCP_HOST = os.getenv("MCP_HOST", "0.0.0.0")
MCP_PORT = int(os.getenv("MCP_PORT", "8001"))
MCP_TRANSPORT = os.getenv("MCP_TRANSPORT", "streamable-http")

WRITE_DB_URL = os.getenv(
    "DATABASE_WRITE_URL",
    "postgresql://postgres:postgres_admin_password@localhost:5432/nexus_org",
)

mcp = FastMCP("NexusAI-Enterprise", host=MCP_HOST, port=MCP_PORT)

ROOT_DIR = Path(__file__).resolve().parents[3]
PROCESSED_DIR = ROOT_DIR / "data" / "processed"


# =========================================
# MCP RESOURCES (ENTERPRISE SCHEMA)
# =========================================

@mcp.resource("org://database/schema")
def get_enterprise_schema() -> str:
    """Live PostgreSQL enterprise schema across HR, Sales, Production, Purchasing, and Operations."""
    try:
        return get_compact_schema()
    except Exception as exc:
        logger.exception("Failed to fetch enterprise schema")
        return f"Error loading schema: {exc}"


# =========================================
# ENTERPRISE POSTGRESQL TOOLS
# =========================================

@mcp.tool(
    description="Query the company PostgreSQL database (AdventureWorks: employees, departments, sales orders, products, vendors, and support tickets) using natural language."
)
def query_org_database(natural_language_query: str) -> dict:
    if not natural_language_query.strip():
        return {"error": "Query cannot be empty"}

    try:
        res = query_enterprise_db(natural_language_query)
        return {
            "query": natural_language_query,
            "executed_sql": res["sql"],
            "columns": res["columns"],
            "rows": [list(map(str, r)) for r in res["rows"]],
            "row_count": len(res["rows"]),
        }
    except Exception as exc:
        logger.exception("Enterprise database query failed")
        return {"error": str(exc)}


@mcp.tool(
    description="List live internal support tickets from operations.support_tickets, optionally filtered by department (e.g., IT, Sales, Operations)."
)
def list_open_tickets(department: str = "") -> dict:
    try:
        with psycopg.connect(WRITE_DB_URL) as conn:
            if department.strip():
                rows = conn.execute(
                    """
                    SELECT ticket_id, title, department, priority, status, created_at
                    FROM operations.support_tickets
                    WHERE LOWER(department) = LOWER(%s)
                    ORDER BY ticket_id DESC
                    """,
                    (department.strip(),),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT ticket_id, title, department, priority, status, created_at
                    FROM operations.support_tickets
                    ORDER BY ticket_id DESC
                    """
                ).fetchall()

        tickets = [
            {
                "ticket_id": r[0],
                "title": r[1],
                "department": r[2],
                "priority": r[3],
                "status": r[4],
                "created_at": str(r[5]),
            }
            for r in rows
        ]
        return {"tickets": tickets, "count": len(tickets)}
    except Exception as exc:
        logger.exception("Failed to list support tickets")
        return {"error": str(exc)}


@mcp.tool(
    description="Create a new internal support ticket in the enterprise operations database."
)
def create_support_ticket(title: str, department: str, priority: str = "MEDIUM") -> dict:
    if not title.strip() or not department.strip():
        return {"error": "Title and department are required"}

    clean_priority = priority.strip().upper()
    if clean_priority not in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
        clean_priority = "MEDIUM"

    try:
        with psycopg.connect(WRITE_DB_URL) as conn:
            row = conn.execute(
                """
                INSERT INTO operations.support_tickets (title, department, priority)
                VALUES (%s, %s, %s)
                RETURNING ticket_id, status, created_at
                """,
                (title.strip(), department.strip(), clean_priority),
            ).fetchone()
            conn.commit()

        return {
            "ticket_id": row[0],
            "title": title.strip(),
            "department": department.strip(),
            "priority": clean_priority,
            "status": row[1],
            "created_at": str(row[2]),
        }
    except Exception as exc:
        logger.exception("Failed to create support ticket")
        return {"error": str(exc)}


# =========================================
# INTERNAL DOCUMENT SEARCH
# =========================================

@mcp.tool(
    description="Search the locally indexed knowledge base using hybrid retrieval. Returns relevant document chunks with source information."
)
def search_documents(query: str, limit: int = 5) -> dict:
    if not query.strip():
        return {"error": "Query cannot be empty"}

    retriever = HybridRetriever(final_top_k=max(1, min(limit, 20)))

    try:
        results = retriever.search(query)
        return {
            "query": query,
            "results": results.get("results", []),
            "result_count": len(results.get("results", [])),
        }
    except Exception as exc:
        logger.exception("Document search failed")
        return {"error": str(exc)}
    finally:
        retriever.close()


# =========================================
# AGENTIC NEXUSAI
# =========================================

@mcp.tool(
    description="Ask NexusAI a question using Agentic RAG. Retrieves internal documents, optionally searches the web, evaluates evidence, and returns a grounded answer with citations."
)
def ask_nexusai(query: str, use_web: bool = True) -> dict:
    if not query.strip():
        return {"error": "Query cannot be empty"}

    graph, retriever = build_agentic_graph()

    try:
        result = graph.invoke(
            {
                "original_query": query,
                "current_query": query,
                "rewritten_query": query,
                "documents": [],
                "web_results": [],
                "use_web": use_web,
                "relevance_score": 0.0,
                "evidence_sufficient": False,
                "retry_count": 0,
                "max_retries": 2,
                "answer": "",
                "citations": [],
            }
        )

        return {
            "query": query,
            "answer": result.get("answer", ""),
            "citations": result.get("citations", []),
            "evidence_score": result.get("relevance_score", 0.0),
            "evidence_sufficient": result.get("evidence_sufficient", False),
            "retry_count": result.get("retry_count", 0),
            "web_search_used": use_web,
            "web_results_count": len(result.get("web_results", [])),
        }
    except Exception as exc:
        logger.exception("Agentic RAG failed")
        return {"error": str(exc)}
    finally:
        retriever.close()


# =========================================
# LIST DOCUMENTS
# =========================================

@mcp.tool(
    description="List all documents indexed in the NexusAI knowledge base, including their titles, source paths, and source types."
)
def list_documents() -> dict:
    documents = []

    if not PROCESSED_DIR.exists():
        return {"documents": [], "count": 0}

    for file_path in PROCESSED_DIR.glob("*.jsonl"):
        try:
            with open(file_path, "r", encoding="utf-8") as file:
                for line in file:
                    if not line.strip():
                        continue
                    record = json.loads(line)
                    metadata = record.get("metadata", {})
                    documents.append(
                        {
                            "document_id": record.get("document_id", file_path.stem),
                            "source": metadata.get(
                                "source", metadata.get("source_path", "")
                            ),
                            "source_type": metadata.get("source_type", "document"),
                            "title": metadata.get("title", ""),
                            "filename": file_path.name,
                        }
                    )
        except Exception:
            logger.exception("Could not read %s", file_path)

    return {"documents": documents, "count": len(documents)}


# =========================================
# DOCUMENT DETAILS
# =========================================

@mcp.tool(
    description="Retrieve metadata and source information for a specific indexed document using its document ID."
)
def get_document_details(document_id: str) -> dict:
    if not document_id.strip():
        return {"error": "Document ID cannot be empty"}

    for file_path in PROCESSED_DIR.glob("*.jsonl"):
        try:
            with open(file_path, "r", encoding="utf-8") as file:
                for line in file:
                    if not line.strip():
                        continue
                    record = json.loads(line)
                    current_id = record.get("document_id")
                    if str(current_id) == document_id:
                        return {
                            "document_id": current_id,
                            "metadata": record.get("metadata", {}),
                            "filename": file_path.name,
                        }
        except Exception:
            logger.exception("Could not inspect %s", file_path)

    return {"error": f"Document '{document_id}' not found"}


# =========================================
# WEB MCP SEARCH
# =========================================

@mcp.tool(
    description="Search the live internet using Tavily and return relevant results with titles, URLs, summaries, and relevance scores."
)
def search_web(query: str, max_results: int = 5) -> dict:
    if not query.strip():
        return {"error": "Query cannot be empty"}

    try:
        service = WebSearchService()
        return service.search(
            query=query, max_results=max(1, min(max_results, 10))
        )
    except Exception as exc:
        logger.exception("Web MCP search failed")
        return {"error": str(exc)}


# =========================================
# WEBPAGE READER
# =========================================

@mcp.tool(
    description="Fetch a webpage and extract its readable text, title, and URL for external research."
)
def read_webpage(url: str) -> dict:
    try:
        loader = URLLoader()
        document = loader.load(url)
        page = document.pages[0]
        return {
            "url": url,
            "title": page.metadata.get("title", document.filename),
            "content": page.text,
            "source_type": "webpage",
        }
    except Exception as exc:
        logger.exception("Webpage reading failed")
        return {"error": str(exc)}


if __name__ == "__main__":
    mcp.run(transport=MCP_TRANSPORT)