import os
import uuid
import requests
from pathlib import Path
from typing import List

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pydantic_settings import BaseSettings
from pypdf import PdfReader
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, PointStruct, VectorParams


class Settings(BaseSettings):
    ollama_base_url: str = "http://localhost:11434"
    ollama_embedding_model: str = "mistral"
    ollama_chat_model: str = "mistral"
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "pdf_rag_chunks"
    upload_dir: str = "./uploads"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
app = FastAPI(title="PDF RAG API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

qdrant = QdrantClient(url=settings.qdrant_url)
VECTOR_SIZE = 4096  # Mistral embedding dimension


class QueryRequest(BaseModel):
    query: str
    top_k: int = 5


class Source(BaseModel):
    document_id: str
    filename: str
    page: int
    score: float
    text: str


class QueryResponse(BaseModel):
    answer: str
    sources: List[Source]


def ensure_collection() -> None:
    try:
        collections = [c.name for c in qdrant.get_collections().collections]
        if settings.qdrant_collection not in collections:
            qdrant.create_collection(
                collection_name=settings.qdrant_collection,
                vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
            )
    except Exception as e:
        print(f"Warning: Could not connect to Qdrant: {e}")


def extract_pdf_pages(path: Path) -> List[dict]:
    reader = PdfReader(str(path))
    pages = []
    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if text.strip():
            pages.append({"page": index, "text": text})
    return pages


def chunk_text(text: str, max_chars: int = 1200, overlap: int = 180) -> List[str]:
    cleaned = " ".join(text.split())
    chunks = []
    start = 0
    while start < len(cleaned):
        end = min(start + max_chars, len(cleaned))
        chunks.append(cleaned[start:end])
        start = end - overlap
        if start < 0 or end == len(cleaned):
            break
    return chunks


def embed(texts: List[str]) -> List[List[float]]:
    """Generate embeddings using Ollama"""
    embeddings = []
    for text in texts:
        response = requests.post(
            f"{settings.ollama_base_url}/api/embeddings",
            json={"model": settings.ollama_embedding_model, "prompt": text}
        )
        if response.status_code != 200:
            raise HTTPException(status_code=500, detail=f"Ollama embedding failed: {response.text}")
        embeddings.append(response.json()["embedding"])
    return embeddings


@app.on_event("startup")
def startup() -> None:
    ensure_collection()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/documents/upload")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported in this starter.")

    document_id = str(uuid.uuid4())
    safe_name = file.filename.replace("/", "_").replace("\\", "_")
    path = Path(settings.upload_dir) / f"{document_id}-{safe_name}"

    path.write_bytes(await file.read())
    pages = extract_pdf_pages(path)
    if not pages:
        raise HTTPException(status_code=400, detail="No extractable text found in PDF.")

    points = []
    total_chunks = 0
    for page in pages:
        chunks = chunk_text(page["text"])
        vectors = embed(chunks)
        for chunk, vector in zip(chunks, vectors):
            point_id = str(uuid.uuid4())
            points.append(
                PointStruct(
                    id=point_id,
                    vector=vector,
                    payload={
                        "document_id": document_id,
                        "filename": safe_name,
                        "page": page["page"],
                        "text": chunk,
                    },
                )
            )
        total_chunks += len(chunks)

    qdrant.upsert(collection_name=settings.qdrant_collection, points=points)
    return {"document_id": document_id, "filename": safe_name, "chunks_indexed": total_chunks}


@app.post("/rag/query", response_model=QueryResponse)
def rag_query(request: QueryRequest):
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query is required.")

    query_vector = embed([request.query])[0]
    results = qdrant.search(
        collection_name=settings.qdrant_collection,
        query_vector=query_vector,
        limit=request.top_k,
        with_payload=True,
    )

    sources = [
        Source(
            document_id=r.payload["document_id"],
            filename=r.payload["filename"],
            page=r.payload["page"],
            score=float(r.score),
            text=r.payload["text"],
        )
        for r in results
    ]

    context = "\n\n".join(
        f"Source {i+1}: {s.filename}, page {s.page}\n{s.text}" for i, s in enumerate(sources)
    )

    prompt = f"""You are a RAG assistant. Answer only from the supplied PDF context. Include source filenames and page numbers. If context is insufficient, say so.

PDF context:
{context}

Question: {request.query}

Answer:"""

    response = requests.post(
        f"{settings.ollama_base_url}/api/generate",
        json={
            "model": settings.ollama_chat_model,
            "prompt": prompt,
            "stream": False
        }
    )
    
    if response.status_code != 200:
        raise HTTPException(status_code=500, detail=f"Ollama generation failed: {response.text}")
    
    answer = response.json()["response"].strip()
    return QueryResponse(answer=answer, sources=sources)
