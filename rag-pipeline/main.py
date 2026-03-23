from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel
from vectorstore import search, init_db, hybrid_search, keyword_search, get_client
from config import SYSTEM_PROMPT
from ingest import ingest
from dotenv import load_dotenv
load_dotenv()

app = FastAPI(title="GitMind RAG Service")


class AskRequest(BaseModel):
    query:       str
    top_k:       int        = 5
    filter_type: str | None = None

class HybridSearchRequest(BaseModel):
    query:       str
    top_k:       int   = 5
    filter_type: str | None = None
    semantic_w:  float = 0.5    
    keyword_w:   float = 0.5  

class SearchRequest(BaseModel):
    query:       str
    top_k:       int = 5
    filter_type: str | None = None

class SearchResult(BaseModel):
    text:     str
    score:    float
    metadata: dict

class SearchResponse(BaseModel):
    results: list[SearchResult]
    query:   str

class IngestRequest(BaseModel):
    owner: str
    repo:  str
    clear: bool = False

class IngestResponse(BaseModel):
    status:        str
    repo:          str
    chunks_stored: int

@app.on_event("startup")
def startup():
    init_db()

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/search", response_model=SearchResponse)
def search_endpoint(req: SearchRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    try:
        results = search(
            query=req.query,
            top_k=req.top_k,
            filter_type=req.filter_type,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return SearchResponse(
        query=req.query,
        results=[
            SearchResult(
                text=r["text"],
                score=r["score"],
                metadata=r["metadata"],
            )
            for r in results
        ]
    )


@app.post("/search/keyword", response_model=SearchResponse)
def keyword_search_endpoint(req: SearchRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    try:
        results = keyword_search(query=req.query, top_k=req.top_k, filter_type=req.filter_type)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return SearchResponse(
        query=req.query,
        results=[SearchResult(text=r["text"], score=r["score"], metadata=r["metadata"]) for r in results]
    )
 
 
@app.post("/search/hybrid", response_model=SearchResponse)
def hybrid_search_endpoint(req: HybridSearchRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    try:
        results = hybrid_search(
            query=req.query,
            top_k=req.top_k,
            filter_type=req.filter_type,
            semantic_w=req.semantic_w,
            keyword_w=req.keyword_w,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return SearchResponse(
        query=req.query,
        results=[SearchResult(text=r["text"], score=r["score"], metadata=r["metadata"]) for r in results]
    )

@app.post("/ingest", response_model=IngestResponse)
def ingest_endpoint(req: IngestRequest, background_tasks: BackgroundTasks):
    background_tasks.add_task(ingest, req.owner, req.repo, req.clear)

    return IngestResponse(
        status="ingestion started",
        repo=f"{req.owner}/{req.repo}",
        chunks_stored=0,
    )


@app.post("/ingest/sync", response_model=IngestResponse)
def ingest_sync_endpoint(req: IngestRequest):
    try:
        result = ingest(req.owner, req.repo, req.clear)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return IngestResponse(
        status="done",
        repo=result["repo"],
        chunks_stored=result["chunks_stored"],
    )

@app.post("/ask")
def ask(req: AskRequest):
    chunks = hybrid_search(req.query, top_k=5)
    context = "\n\n---\n\n".join([
        f"Source: {c['metadata']['source']}\n{c['text']}"
        for c in chunks
    ])

    openai_client = get_client()
    response = openai_client.chat.completions.create(
        model="gpt-4o-mini",        # cheapest good model
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": f"Context:\n{context}\n\nQuestion: {req.query}"}
        ]
    )

    return {
        "answer": response.choices[0].message.content,
        "sources": [c["metadata"]["source"] for c in chunks]
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)