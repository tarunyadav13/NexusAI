import os
import psycopg
import sqlglot
from sqlglot import exp
from nexusai.agentic.llm import GeminiLLM

READONLY_DB_URL = os.getenv(
    "DATABASE_URL", "postgresql://nexus_readonly:readonly_pass@localhost:5432/nexus_org"
)


def get_compact_schema() -> str:
    query = """
    SELECT table_schema || '.' || table_name AS tbl,
           string_agg(column_name || ' (' || data_type || ')', ', ') AS cols
    FROM information_schema.columns
    WHERE table_schema IN ('humanresources', 'sales', 'production', 'purchasing', 'operations')
    GROUP BY 1 ORDER BY 1;
    """
    with psycopg.connect(READONLY_DB_URL) as conn:
        rows = conn.execute(query).fetchall()
    return "\n".join(f"- {tbl}: {cols}" for tbl, cols in rows)


def validate_readonly_sql(sql: str) -> str:
    clean_sql = (
        sql.strip()
        .removeprefix("```sql")
        .removeprefix("```")
        .removesuffix("```")
        .strip()
        .rstrip(";")
    )
    parsed = sqlglot.parse_one(clean_sql, read="postgres")
    if not isinstance(parsed, (exp.Select, exp.Union)):
        raise ValueError("Blocked non-SELECT query for security.")
    return clean_sql


def query_enterprise_db(question: str) -> dict:
    llm = GeminiLLM()
    schema = get_compact_schema()
    prompt = (
        f"You are a PostgreSQL expert. Write ONE valid PostgreSQL SELECT query (add LIMIT 20) "
        f"to answer the question using ONLY these tables:\n{schema}\n\n"
        f"Return ONLY raw SQL with no markdown or explanation.\nQuestion: {question}"
    )
    raw_sql = llm.generate(prompt)
    try:
        sql = validate_readonly_sql(raw_sql)
        with psycopg.connect(READONLY_DB_URL) as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                cols = [desc[0] for desc in cur.description]
                rows = cur.fetchall()
    except Exception as err:
        retry_prompt = f"{prompt}\n\nPrevious SQL failed:\n{raw_sql}\nError: {err}\nFix the SQL:"
        sql = validate_readonly_sql(llm.generate(retry_prompt))
        with psycopg.connect(READONLY_DB_URL) as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                cols = [desc[0] for desc in cur.description]
                rows = cur.fetchall()

    return {"sql": sql, "columns": cols, "rows": rows[:20]}