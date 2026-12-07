# NexusAI — Enterprise Agentic RAG & Multi-Tool Knowledge Platform

An end-to-end **Enterprise Agentic Retrieval-Augmented Generation (RAG)** platform combining hybrid retrieval, semantic search, BM25 keyword search, cross-encoder reranking, multi-source document ingestion, live web search, enterprise database querying, and Model Context Protocol (MCP) integrations.

NexusAI intelligently routes queries across three knowledge sources:

- **Enterprise Database:** Structured organizational data stored in PostgreSQL (AdventureWorks).
- **Internal Knowledge Base:** Unstructured documents indexed in Qdrant using hybrid retrieval.
- **External Web:** Real-time web research powered by Tavily.

Built with **LangGraph, Google Gemini, Qdrant, PostgreSQL, and FastMCP**, NexusAI provides context-grounded answers with source citations, database execution traces, and a networked MCP architecture.

---

## Key Features

### 1. Multi-Source Document Ingestion

- PDF, DOCX, and TXT document processing.
- Webpage ingestion through URLs.
- Automated text extraction and cleaning.
- Recursive character-based chunking (1200 chunk size / 200 overlap).
- SHA-256 fingerprinting and duplicate detection.
- Metadata enrichment and JSONL persistence.

### 2. Embedding Generation and Vector Storage

- Google Gemini embedding generation.
- 768-dimensional dense embeddings.
- Persistent Qdrant vector database integration.
- Efficient semantic similarity search.

### 3. Hybrid Retrieval Pipeline

- Dense semantic retrieval using vector embeddings.
- BM25 keyword-based retrieval.
- Reciprocal Rank Fusion (RRF) for combining retrieval results.
- BGE cross-encoder reranking (`BAAI/bge-reranker-base`).
- Context selection and ranking for answer generation.

### 4. Enterprise PostgreSQL & Safe Text-to-SQL

NexusAI integrates a PostgreSQL 16 enterprise database powered by the **AdventureWorks dataset**.

Key capabilities:

- Containerized PostgreSQL database automatically initialized with the AdventureWorks enterprise schema.
- Includes 68 enterprise tables across `humanresources`, `sales`, `production`, `purchasing`, and `person` schemas.
- Additional `operations.support_tickets` table for internal support operations.
- Natural-language questions converted into executable SQL queries using Google Gemini.
- Database results returned as structured context for LLM-based answer generation.

**Defense-in-Depth SQL Security:**

- Uses a restricted `nexus_readonly` PostgreSQL role with SELECT-only permissions for organizational data.
- Validates generated SQL using `sqlglot` AST parsing.
- Blocks non-SELECT statements before execution.
- Prevents unauthorized database modifications through the read-only query interface.

**Self-Correcting SQL Execution:**

- Captures SQL generation, parsing, and database execution errors.
- Passes error feedback to the LLM.
- Automatically retries SQL generation within bounded retry limits.

### 5. Three-Way Agentic Routing (LangGraph)

NexusAI uses a LangGraph-based state machine to intelligently determine the most appropriate knowledge source for each query.

The agent dynamically routes queries across:

1. **Enterprise Database (MCP):** Structured SQL queries against PostgreSQL.
2. **Internal Knowledge Base:** Hybrid retrieval using Qdrant and BM25.
3. **Live Web Search:** External research using Tavily.

Additional capabilities:

- Query analysis and classification.
- Evidence sufficiency grading.
- Bounded query rewriting and retrieval retries.
- Context aggregation from multiple sources.
- Grounded answer generation.
- Inline `[S1]`, `[S2]` source citations.

### 6. Networked MCP Server & Client (Streamable HTTP)

NexusAI exposes its capabilities through a dedicated **Model Context Protocol (MCP) server**.

The MCP server runs as an independent containerized microservice and communicates with the LangGraph agent through Streamable HTTP.

**Architecture:**

- Dedicated `mcp-server` Docker service.
- Streamable HTTP transport (`http://mcp-server:8001/mcp`).
- Official MCP Python SDK client integration.
- Dynamic tool discovery and invocation.
- Optional STDIO transport for compatible local IDE clients.

**Exposed MCP Tools:**

| Tool | Description |
|---|---|
| `query_org_database` | Natural-language Text-to-SQL queries against AdventureWorks PostgreSQL. |
| `list_open_tickets` | Retrieves open support tickets, optionally filtered by department. |
| `create_support_ticket` | Creates and persists structured support tickets. |
| `search_documents` | Hybrid retrieval across indexed Qdrant collections. |
| `ask_nexusai` | Executes the complete Agentic RAG workflow. |
| `list_documents` | Lists documents available in the knowledge base. |
| `get_document_details` | Retrieves metadata and details about indexed documents. |
| `search_web` | Performs external web searches using Tavily. |
| `read_webpage` | Extracts and reads webpage content. |

**Exposed MCP Resources:**

| Resource URI | Description |
|---|---|
| `org://database/schema` | Provides the PostgreSQL enterprise database schema catalog. |

This architecture separates tool execution from the main application, allowing NexusAI capabilities to be consumed by compatible MCP clients.

### 7. Evaluation and Observability

NexusAI includes dedicated evaluation and benchmarking pipelines.

**Retrieval Evaluation:**

- Precision@K
- Recall@K
- Mean Reciprocal Rank (MRR)
- NDCG@5

**Answer Quality Evaluation:**

- Faithfulness
- Answer Relevance
- Citation Coverage

**Performance Monitoring:**

- Retrieval latency benchmarking.
- Agent execution metrics.
- MLflow experiment tracking.
- Evaluation result visualization.

### 8. Interactive Streamlit Dashboard

A multi-page Streamlit workspace providing:

- Internal Chat
- Document Manager
- Knowledge Base Ingestion
- Research Assistant
- Retrieval Explorer
- Agentic RAG Interface
- SQL & MCP Execution Traces
- Analytics Dashboard
- Evaluation Dashboard

---

## Architecture

The following diagram illustrates the end-to-end NexusAI architecture, including document ingestion, hybrid retrieval, agentic routing, networked MCP integration, and enterprise PostgreSQL connectivity.

```text
                         USER
                          |
                          v
                    STREAMLIT UI
                          |
             +------------+------------+
             |                         |
             v                         v
      DOCUMENT INGESTION         AGENTIC RAG
             |                   (LangGraph)
             v                         |
      Text Extraction                  v
             |                  3-WAY QUERY ROUTER
             v                         |
       Text Cleaning         +---------+---------+
             |               |         |         |
             v               v         v         v
         Chunking           MCP    HYBRID     TAVILY
             |             CLIENT  SEARCH      WEB
             v               |         |         |
      Gemini Embeddings       |         v         |
             |               |    QDRANT + BM25  |
             v               |         |         |
          QDRANT             |         v         |
                             |     RRF + BGE     |
                             |     RERANKER      |
                             |         |         |
                             v         |         |
                        MCP SERVER    |         |
                       (Streamable    |         |
                        HTTP :8001)   |         |
                             |         |         |
                             v         |         |
                         POSTGRESQL   |         |
                        (AdventureWorks        |
                         + Support Tickets)    |
                             |         |         |
                             +----+----+---------+
                                  |
                                  v
                         EVIDENCE GRADING
                                  |
                                  v
                         ANSWER GENERATION
                                  |
                                  v
                        GROUNDED ANSWER
                          + CITATIONS
                                  |
                                  v
                                 USER
```

---

## Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python 3.11 |
| LLM & Embeddings | Google Gemini |
| Agent Framework | LangGraph |
| MCP Framework | FastMCP, Official MCP Python SDK |
| MCP Transport | Streamable HTTP, STDIO |
| Enterprise Database | PostgreSQL 16, AdventureWorks |
| Database Connectivity | Psycopg |
| SQL Validation | SQLGlot |
| Vector Database | Qdrant |
| Retrieval | Dense Retrieval, BM25, RRF |
| Reranking | BGE Cross-Encoder |
| Web Search | Tavily |
| Evaluation | Custom Evaluation Pipeline |
| Experiment Tracking | MLflow |
| Frontend | Streamlit |
| Containerization | Docker, Docker Compose |
| Testing | Pytest |

---

## Project Structure

```text
NexusAI/
│
├── db/
│   ├── Dockerfile
│   └── init_enterprise.sql
│
├── data/
│   ├── evaluation/
│   ├── raw/
│   ├── processed/
│   └── sample_documents/
│
├── docs/
│
├── frontend/
│   ├── components/
│   ├── views/
│   ├── app.py
│   └── config.py
│
├── scripts/
│   ├── index_documents.py
│   ├── ingest_documents.py
│   ├── run_agentic_rag.py
│   ├── evaluate_retrieval.py
│   ├── evaluate_answers.py
│   └── benchmark_retrieval.py
│
├── src/nexusai/
│   ├── agentic/               # LangGraph workflow and MCP client
│   ├── database/               # Text-to-SQL and SQL validation
│   ├── embeddings/             # Gemini embedding generation
│   ├── evaluation/             # Retrieval and answer evaluation
│   ├── ingestion/              # Document and webpage ingestion
│   ├── mcp_server/             # Streamable HTTP MCP server
│   ├── observability/          # Logging and experiment tracking
│   ├── reranking/              # BGE cross-encoder
│   ├── retrieval/              # Hybrid retrieval and BM25
│   └── vectorstore/            # Qdrant integration
│
├── tests/
│   ├── unit/
│   ├── integration/
│   └── evaluation/
│
├── .env.example
├── .gitignore
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

---

## Application Screenshots

### 1. Internal Document Chat

Ask questions about indexed documents using Retrieval-Augmented Generation (RAG), with evidence-based answers and citations.

![NexusAI Internal Chat](screenshots/01-chat-internal-rag.png)

### 2. Knowledge Base & URL Ingestion

Upload PDF, TXT, and DOCX documents or ingest webpages directly into the knowledge base.

![NexusAI Knowledge Base](screenshots/02-knowledge-base-url-ingestion.png)

### 3. Webpage-Based Question Answering

Retrieve and use indexed webpage content to generate answers with source citations.

![NexusAI Webpage Chat](screenshots/03-chat-webpage-answer.png)

### 4. Agentic RAG Research

Use an agentic workflow to determine whether a query requires internal retrieval or external web research.

![NexusAI Agentic RAG](screenshots/04-agentic-rag-research.png)

### 5. Evidence & Source Citations

View the evidence used to generate answers, including internal documents and external web sources.

![NexusAI Citations](screenshots/05-agentic-rag-citations.png)

### 6. Agentic RAG Execution Metrics

Inspect query rewriting, evidence sufficiency, retry count, and web retrieval results.

![NexusAI Execution Metrics](screenshots/06-agentic-rag-execution-metrics.png)

### 7. Evaluation Dashboard

Monitor retrieval quality, answer quality, and system performance through evaluation metrics.

![NexusAI Evaluation Dashboard](screenshots/07-evaluation-dashboard.png)

### 8. Enterprise Database & Text-to-SQL

Query structured AdventureWorks enterprise data using natural language and inspect the generated SQL queries and database results.

![NexusAI Enterprise Text-to-SQL](screenshots/08-enterprise-text-to-sql.png)
![NexusAI Enterprise Text-to-SQL](screenshots/09-enterprise-text-to-sql.png)
![NexusAI Enterprise Text-to-SQL](screenshots/10-enterprise-text-to-sql.png)


### 9. SQL Validation & Execution

Demonstrate AST-based SQL validation, read-only database access, and safe SQL execution.


### 10. MCP Server & Tool Integration

Show the networked Streamable HTTP MCP server, client connection, and available tools.

![NexusAI MCP Integration](screenshots/10-mcp-server-integration.png)
![NexusAI MCP Integration](screenshots/11-mcp-server-integration.png)


### 11. Support Ticket Management

Demonstrate support ticket creation, department-based filtering, and PostgreSQL persistence through MCP tools.

![NexusAI Support Tickets](screenshots/11-support-ticket-management.png)
![NexusAI Support Tickets](screenshots/12-support-ticket-management.png)

### 12. Three-Way Agentic Query Routing

Visualize how NexusAI routes queries between PostgreSQL, internal document retrieval, and external web search.


---

## Getting Started

### Prerequisites

- Docker Desktop
- Python 3.11 (for local development)
- Google Gemini API key
- Tavily API key (for web search functionality)

### 1. Clone the Repository

```bash
git clone https://github.com/tarunyadav13/NexusAI.git

cd NexusAI
```

### 2. Configure Environment Variables

Create your environment configuration using the provided example:

```bash
copy .env.example .env
```

Add your API keys to `.env`:

```dotenv
GEMINI_API_KEY=your_gemini_api_key
TAVILY_API_KEY=your_tavily_api_key
```

Configure the remaining variables according to `.env.example`.

**Important:** Never commit API keys, database passwords, or other sensitive credentials to version control.

### 3. Start All Services

Build and start the application using Docker Compose:

```bash
docker compose up -d --build
```

The first startup initializes the PostgreSQL database and seeds the AdventureWorks dataset.

Docker Compose also starts the application, Qdrant, MCP server, and other configured services.

### 4. Access the Application

| Service | Endpoint |
|---|---|
| NexusAI Streamlit Dashboard | `http://localhost:8501` |
| MCP Server (Streamable HTTP) | `http://localhost:8001/mcp` |
| Qdrant Dashboard | `http://localhost:6333/dashboard` |
| PostgreSQL | `localhost:5432` |

### 5. Ingest Documents

Place supported documents inside:

```text
data/raw/
```

Alternatively, upload documents or ingest webpages directly through the Streamlit Knowledge Base interface.

Run document indexing:

```bash
docker compose exec nexusai python scripts/index_documents.py
```

### 6. Run Agentic RAG from the CLI

Execute an agentic query:

```bash
docker compose exec nexusai python scripts/run_agentic_rag.py --query "How many employees work in each department?"
```

The agent analyzes the query and routes it to the appropriate knowledge source.

---

## Enterprise Database & Text-to-SQL

NexusAI integrates PostgreSQL with the AdventureWorks enterprise dataset to support natural-language querying of structured organizational information.

The workflow:

1. User submits a natural-language question.
2. LangGraph identifies the enterprise database as the appropriate knowledge source.
3. The MCP client invokes `query_org_database`.
4. Gemini generates the SQL query.
5. SQLGlot parses and validates the generated SQL AST.
6. The validated SELECT query executes against PostgreSQL using restricted database permissions.
7. Structured results are returned to the agent.
8. Gemini generates a context-grounded natural-language answer.

The SQL generation and execution process includes bounded error-feedback retries to handle invalid SQL and database execution errors.

---

## MCP Integration

NexusAI provides a dedicated MCP server that exposes its capabilities to external MCP-compatible clients.

Unlike a process-local STDIO-only integration, NexusAI uses a **networked Streamable HTTP architecture**.

The server runs independently inside Docker Compose:

```text
MCP Server: http://localhost:8001/mcp
```

The LangGraph application connects to the server using the official MCP Python SDK and dynamically discovers and invokes available tools.

The MCP integration exposes:

- Enterprise PostgreSQL querying.
- Support ticket management.
- Hybrid document retrieval.
- End-to-end Agentic RAG.
- Document management.
- External web search and webpage reading.

An optional STDIO transport is available for compatible local IDE integrations.

---

## Evaluation

NexusAI includes independent workflows for evaluating retrieval quality, answer quality, and system performance.

### Run Retrieval Evaluation

```bash
docker compose exec nexusai python scripts/evaluate_retrieval.py
```

### Run Answer Quality Evaluation

```bash
docker compose exec nexusai python scripts/evaluate_answers.py
```

### Run Retrieval Benchmarking

```bash
docker compose exec nexusai python scripts/benchmark_retrieval.py
```

Evaluation results can be inspected through the Streamlit Evaluation Dashboard.

---

## Configuration & Data Persistence

- Docker Compose manages the application services.
- Qdrant stores persistent vector embeddings.
- MLflow stores experiment tracking data.
- PostgreSQL stores enterprise database records and support tickets.
- Document directories are mounted into the application container.
- API keys and private configuration are supplied through environment variables.

Persistent Docker volumes help preserve application data across container restarts.

---

## Future Improvements

- OCR-based document processing.
- Advanced table and image extraction.
- More sophisticated semantic chunking.
- Expanded evaluation datasets and experiments.
- Additional MCP tools and third-party integrations.
- Enhanced multi-agent collaboration.
- Cloud deployment and scalable infrastructure.
- Advanced authentication and role-based access control.

---

## License

This project is currently available for educational and portfolio demonstration purposes. A formal open-source license can be added separately.
