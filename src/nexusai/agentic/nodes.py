import os
import re
import json
import asyncio
import logging

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from nexusai.agentic.llm import GeminiLLM
from nexusai.agentic.web_search import WebSearchService


logger = logging.getLogger(__name__)

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://localhost:8001/mcp")


class AgenticRAGNodes:

    def __init__(self, retriever):
        self.retriever = retriever
        self.llm = GeminiLLM()
        self.web_search = WebSearchService()

    # -----------------------------------------
    # MCP STREAMABLE HTTP CLIENT HELPER
    # -----------------------------------------

    async def _call_mcp_tool(self, tool_name: str, arguments: dict) -> dict:
        async with streamablehttp_client(MCP_SERVER_URL) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments=arguments)
                if result.content:
                    raw_text = result.content[0].text
                    try:
                        return json.loads(raw_text)
                    except json.JSONDecodeError:
                        return {"raw_output": raw_text}
                return {"error": "Empty response from MCP server"}

    # -----------------------------------------
    # QUERY ANALYSIS (3-WAY ROUTER)
    # -----------------------------------------

    def analyze_query(self, state):
        query = state["original_query"].strip()

        prompt = f"""
Classify this user query into ONE routing target.

Question:
{query}

Rules:
- Return DATABASE if the question asks about structured company records: employees, departments, salaries, sales orders, revenue, products, inventory, vendors, or internal support tickets (listing or creating tickets).
- Return WEB if the question requires live external internet info, recent news, or public websites.
- Return INTERNAL if the question is about uploaded documents, PDFs, policies, or general knowledge base content.

Return ONLY one word: DATABASE, WEB, or INTERNAL.
"""

        decision = self.llm.generate(prompt).strip().upper()

        use_db = decision.startswith("DATABASE")
        use_web = decision.startswith("WEB")

        return {
            "current_query": query,
            "rewritten_query": query,
            "use_db": use_db,
            "use_web": use_web,
        }

    # -----------------------------------------
    # ENTERPRISE DATABASE VIA MCP CLIENT
    # -----------------------------------------

    def query_mcp_database(self, state):
        query = state.get("current_query", state["original_query"])
        q_lower = query.lower()

        try:
            # Route ticket mutations/listings directly to dedicated MCP ticket tools
            if "create" in q_lower and "ticket" in q_lower:
                extract_prompt = (
                    f"Extract ticket fields from: '{query}'. "
                    f'Return JSON ONLY: {{"title": "...", "department": "IT|Sales|Operations|Engineering", "priority": "LOW|MEDIUM|HIGH|CRITICAL"}}'
                )
                raw = self.llm.generate(extract_prompt).strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
                payload = json.loads(raw)
                mcp_res = asyncio.run(self._call_mcp_tool("create_support_ticket", payload))
                content = f"Created Support Ticket #{mcp_res.get('ticket_id')}: {mcp_res.get('title')} (Dept: {mcp_res.get('department')}, Priority: {mcp_res.get('priority')}, Status: {mcp_res.get('status')})"
                return {
                    "db_results": [{
                        "title": "Enterprise Support Ticket Created (MCP)",
                        "source": "postgres://nexus_org/operations.support_tickets",
                        "content": content,
                        "source_type": "enterprise_db",
                    }],
                    "executed_sql": "INSERT INTO operations.support_tickets ...",
                }

            if "ticket" in q_lower and any(w in q_lower for w in ("list", "show", "open", "all", "status")):
                mcp_res = asyncio.run(self._call_mcp_tool("list_open_tickets", {"department": ""}))
                tickets = mcp_res.get("tickets", [])
                content = "\n".join(
                    f"Ticket #{t['ticket_id']} [{t['priority']}] ({t['department']}): {t['title']} — {t['status']}"
                    for t in tickets
                ) or "No open support tickets found."
                return {
                    "db_results": [{
                        "title": "Enterprise Support Tickets (MCP)",
                        "source": "postgres://nexus_org/operations.support_tickets",
                        "content": content,
                        "source_type": "enterprise_db",
                    }],
                    "executed_sql": "SELECT * FROM operations.support_tickets ORDER BY ticket_id DESC",
                }

            # General Text-to-SQL query against AdventureWorks via MCP Server
            mcp_res = asyncio.run(
                self._call_mcp_tool("query_org_database", {"natural_language_query": query})
            )

            if "error" in mcp_res:
                logger.warning("MCP DB tool returned error: %s", mcp_res["error"])
                return {"db_results": [], "executed_sql": ""}

            cols = mcp_res.get("columns", [])
            rows = mcp_res.get("rows", [])
            executed_sql = mcp_res.get("executed_sql", "")

            if not rows:
                formatted_table = f"Executed SQL: {executed_sql}\nResult: 0 rows returned."
            else:
                header = " | ".join(cols)
                body = "\n".join(" | ".join(r) for r in rows)
                formatted_table = f"Executed SQL: {executed_sql}\n\n{header}\n{body}"

            return {
                "db_results": [{
                    "title": "AdventureWorks Enterprise Database (PostgreSQL via MCP)",
                    "source": f"postgres://nexus_org ({executed_sql})",
                    "content": formatted_table,
                    "source_type": "enterprise_db",
                }],
                "executed_sql": executed_sql,
            }

        except Exception as exc:
            logger.exception("MCP database node failed")
            return {
                "db_results": [],
                "executed_sql": "",
                "error": str(exc),
            }

    # -----------------------------------------
    # INTERNAL DOCUMENT RETRIEVAL
    # -----------------------------------------

    def retrieve_documents(self, state):
        query = state.get("current_query", state["original_query"])
        output = self.retriever.search(query)
        documents = output.get("results", [])

        normalized_documents = [
            {**item, "source_type": item.get("source_type", "document")}
            for item in documents
        ]

        return {"documents": normalized_documents}

    # -----------------------------------------
    # EXTERNAL WEB SEARCH
    # -----------------------------------------

    def search_web(self, state):
        query = state.get("current_query", state["original_query"])

        try:
            result = self.web_search.search(query, max_results=5)
            web_results = result.get("results", [])

            normalized_results = [
                {
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "source": item.get("url", ""),
                    "content": item.get("content", ""),
                    "score": item.get("score", 0.0),
                    "source_type": "web",
                }
                for item in web_results
            ]

            return {"web_results": normalized_results}

        except Exception as exc:
            logger.exception("External web search failed")
            return {"web_results": [], "error": str(exc)}

    # -----------------------------------------
    # EVIDENCE GRADING
    # -----------------------------------------

    def grade_evidence(self, state):
        documents = state.get("documents", [])
        web_results = state.get("web_results", [])
        db_results = state.get("db_results", [])

        evidence = db_results + documents + web_results

        if not evidence:
            return {
                "relevance_score": 0.0,
                "evidence_sufficient": False,
            }

        context = "\n\n".join(
            item.get("content", "")
            for item in evidence
            if item.get("content")
        )

        prompt = f"""
Evaluate whether the following evidence is sufficient
to answer the question accurately.

Question:
{state["original_query"]}

Evidence:
{context[:12000]}

Consider:
- Relevance
- Factual completeness
- Whether the evidence directly answers the question

Return ONLY a number between 0 and 1.
"""

        response = self.llm.generate(prompt)
        match = re.search(r"\b(?:0(?:\.\d+)?|1(?:\.0+)?)\b", response)
        score = float(match.group()) if match else 0.0

        return {
            "relevance_score": score,
            "evidence_sufficient": score >= 0.50,
        }

    # -----------------------------------------
    # QUERY REWRITING
    # -----------------------------------------

    def rewrite_query(self, state):
        prompt = f"""
Rewrite this question into a better retrieval query.

Original question:
{state["original_query"]}

Previous query:
{state.get("current_query", "")}

Return only the improved query.
"""

        rewritten = self.llm.generate(prompt).strip()
        if not rewritten:
            rewritten = state["original_query"]

        return {
            "current_query": rewritten,
            "retry_count": state.get("retry_count", 0) + 1,
        }

    # -----------------------------------------
    # ANSWER GENERATION
    # -----------------------------------------

    def generate_answer(self, state):
        documents = state.get("documents", [])
        web_results = state.get("web_results", [])
        db_results = state.get("db_results", [])

        evidence = db_results + documents + web_results

        if not evidence:
            return {
                "answer": (
                    "I could not find relevant information "
                    "in the enterprise database, knowledge base, or external web search."
                ),
                "citations": [],
            }

        context_parts = []
        citations = []
        seen_sources = {}

        for item in evidence:
            source = (
                item.get("url")
                or item.get("source_url")
                or item.get("source")
                or "Unknown source"
            )
            source = str(source)
            title = item.get("title", "")
            content = item.get("content", "")

            if not content:
                continue

            if source in seen_sources:
                citation_id = seen_sources[source]
            else:
                citation_id = f"S{len(citations) + 1}"
                seen_sources[source] = citation_id
                citations.append({
                    "id": citation_id,
                    "source": source,
                    "title": title,
                    "source_type": item.get("source_type", "document"),
                })

            context_parts.append(
                f"[{citation_id}]\n"
                f"Title: {title}\n"
                f"Source: {source}\n"
                f"Source type: {item.get('source_type', 'document')}\n"
                f"Content: {content}"
            )

        if not context_parts:
            return {
                "answer": "No usable evidence was found.",
                "citations": [],
            }

        context = "\n\n".join(context_parts)

        prompt = f"""
You are NexusAI, an evidence-grounded enterprise assistant.

Answer the user's question using ONLY the supplied evidence.

IMPORTANT RULES:

1. Do not invent facts.
2. Cite factual claims using [S1], [S2], etc.
3. Distinguish enterprise database records, internal knowledge-base documents, and live web sources when relevant.
4. If database SQL results are included, present numbers and tables clearly and mention the executed SQL query if helpful.
5. If evidence is insufficient, explicitly acknowledge it.
6. Never invent citations.
7. Give a structured, clear answer.

Question:
{state["original_query"]}

Evidence:
{context}

Answer:
"""

        answer = self.llm.generate(prompt)

        return {
            "answer": answer,
            "citations": citations,
        }