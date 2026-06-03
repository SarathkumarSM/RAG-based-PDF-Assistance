# Production-Grade PDF RAG Starter

Architecture: Next.js + React + Tailwind frontend, FastAPI backend, OpenAI embeddings/LLM, Qdrant vector retrieval, PostgreSQL metadata, S3-ready storage, Docker deployment.

## Run locally

```bash
cd rag-production-starter
cp backend/.env.example backend/.env
# Add OPENAI_API_KEY in backend/.env
docker compose up --build
```

Open:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000/docs
- Qdrant: http://localhost:6333/dashboard

## Flow

1. Upload PDF
2. Backend extracts text
3. Text is chunked
4. Chunks are embedded
5. Vectors are stored in Qdrant
6. User asks a question
7. Top chunks are retrieved
8. LLM generates answer with sources

## Production upgrades

- Replace local file storage with S3 presigned uploads
- Add auth and org-level permissions
- Add PostgreSQL document/chunk metadata tables
- Add reranker model
- Add async workers for large PDF ingestion
- Add Kubernetes manifests and CI/CD
