import json
import psycopg2
import psycopg2.extras
from openai import OpenAI
from config import PG_DSN, TABLE_NAME, EMBEDDING_DIM, EMBED_MODEL, TOP_K, OPENAI_API_KEY
_client = None
_conn   = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=OPENAI_API_KEY)
    return _client


def get_conn():
    global _conn
    if _conn is None or _conn.closed:
        _conn = psycopg2.connect(PG_DSN)
        _conn.autocommit = False
    return _conn

def init_db():
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")

        cur.execute(f"""
            CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                id        SERIAL PRIMARY KEY,
                text      TEXT        NOT NULL,
                embedding vector({EMBEDDING_DIM}) NOT NULL,
                type      TEXT,           -- source_file | pull_request | issue | commit
                source    TEXT,           -- file path, PR number, etc.
                metadata  JSONB
            );
        """)

        cur.execute(f"""
            CREATE INDEX IF NOT EXISTS chunks_embedding_idx
            ON {TABLE_NAME}
            USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 100);
        """)

        conn.commit()
    print("  DB initialized.")


def clear_table():
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute(f"TRUNCATE TABLE {TABLE_NAME};")
        conn.commit()
    print("  Table cleared.")

def embed_texts(texts: list[str]) -> list[list[float]]:
    client = get_client()

    cleaned = [t.replace("\n", " ") for t in texts]

    response = client.embeddings.create(
        model=EMBED_MODEL,
        input=cleaned,
    )

    return [item.embedding for item in response.data]

def store(chunks: list[dict], batch_size: int = 100) -> int:
    conn  = get_conn()
    total = 0

    for i in range(0, len(chunks), batch_size):
        batch   = chunks[i : i + batch_size]
        texts   = [c["text"]     for c in batch]
        metas   = [c["metadata"] for c in batch]
        vectors = embed_texts(texts)

        rows = [
            (
                text,
                vec,
                meta.get("type"),
                meta.get("source"),
                json.dumps(meta),
            )
            for text, vec, meta in zip(texts, vectors, metas)
        ]

        with conn.cursor() as cur:
            psycopg2.extras.execute_values(
                cur,
                f"""
                INSERT INTO {TABLE_NAME} (text, embedding, type, source, metadata)
                VALUES %s
                """,
                rows,
                template="(%s, %s::vector, %s, %s, %s::jsonb)",
            )
        conn.commit()

        total += len(batch)
        print(f"  Stored {total}/{len(chunks)} chunks...")

    return total

def search(
    query:       str,
    top_k:       int        = TOP_K,
    filter_type: str | None = None,
) -> list[dict]:
    conn   = get_conn()
    client = get_client()

    response = client.embeddings.create(
        model=EMBED_MODEL,
        input=[query.replace("\n", " ")],
    )
    query_vector = response.data[0].embedding

    where_clause = "WHERE type = %(filter_type)s" if filter_type else ""

    sql = f"""
        SELECT
            text,
            type,
            source,
            metadata,
            1 - (embedding <=> %(vec)s::vector) AS score
        FROM {TABLE_NAME}
        {where_clause}
        ORDER BY embedding <=> %(vec)s::vector
        LIMIT %(top_k)s;
    """

    params = {
        "vec":         query_vector,
        "top_k":       top_k,
        "filter_type": filter_type,
    }

    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()

    return [
        {
            "text":     row["text"],
            "score":    round(float(row["score"]), 4),
            "metadata": json.loads(row["metadata"]) if isinstance(row["metadata"], str) else row["metadata"],
        }
        for row in rows
    ]

def keyword_search(
    query:       str,
    top_k:       int        = TOP_K,
    filter_type: str | None = None,
) -> list[dict]:
    conn = get_conn()

    where_clauses = ["to_tsvector('english', text) @@ plainto_tsquery('english', %(query)s)"]
    if filter_type:
        where_clauses.append("type = %(filter_type)s")

    where = "WHERE " + " AND ".join(where_clauses)

    sql = f"""
        SELECT
            text,
            type,
            source,
            metadata,
            ts_rank(
                to_tsvector('english', text),
                plainto_tsquery('english', %(query)s)
            ) AS score
        FROM {TABLE_NAME}
        {where}
        ORDER BY score DESC
        LIMIT %(top_k)s;
    """

    params = {
        "query":       query,
        "top_k":       top_k,
        "filter_type": filter_type,
    }

    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()

    return [
        {
            "text":     row["text"],
            "score":    round(float(row["score"]), 4),
            "metadata": json.loads(row["metadata"]) if isinstance(row["metadata"], str) else row["metadata"],
        }
        for row in rows
    ]

def hybrid_search(
    query:        str,
    top_k:        int        = TOP_K,
    filter_type:  str | None = None,
    rrf_k:        int        = 60,   
    semantic_w:   float      = 0.5, 
    keyword_w:    float      = 0.5,    
) -> list[dict]:
    fetch_k = top_k * 3

    semantic_results = search(query,         top_k=fetch_k, filter_type=filter_type)
    keyword_results  = keyword_search(query, top_k=fetch_k, filter_type=filter_type)
    scores: dict[str, float]  = {}
    chunks: dict[str, dict]   = {}

    for rank, result in enumerate(semantic_results):
        key = result["text"]
        scores[key] = scores.get(key, 0) + semantic_w * (1 / (rrf_k + rank + 1))
        chunks[key] = result

    for rank, result in enumerate(keyword_results):
        key = result["text"]
        scores[key] = scores.get(key, 0) + keyword_w * (1 / (rrf_k + rank + 1))
        chunks[key] = result
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    return [
        {
            "text":     chunks[key]["text"],
            "score":    round(rrf_score, 4),
            "metadata": chunks[key]["metadata"],
        }
        for key, rrf_score in ranked[:top_k]
    ]