# add project root to PYTHONPATH so src modules are visible
import os
import sys
import time
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from llama_index.llms.ollama import Ollama
from starlette.middleware.cors import CORSMiddleware

from app.services.embeddings import EMBED_MODEL, build_embed_model
from app.services.reranker import RERANK_MODEL, build_reranker
from app.services.storage_service import MinioStorageService

sys.path.append(str(Path(__file__).resolve().parent))

from app.dependencies import DatabasePool
from app.routers import auth, query, upload, documents


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("rag.startup")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # STARTUP
    logger.info("initializing database, MinIO storage and models")
    app.state.db_pool = DatabasePool()
    app.state.storage_service = MinioStorageService()
    app.state.embed_model = build_embed_model()
    # RERANK_ENABLED=0 turns the reranker off (plain vector search, less memory)
    rerank = os.environ.get("RERANK_ENABLED", "1").strip().lower() not in ("0", "false", "no")
    app.state.reranker = build_reranker() if rerank else None
    logger.info("reranker: %s", RERANK_MODEL if rerank else "off")
    app.state.llm_client = Ollama(model="qwen3.5:9b", base_url="http://localhost:11434", request_timeout=120.0, thinking=False)
    # Same model without "thinking": used only to rewrite follow-up questions, which is fast this way
    app.state.condense_llm = Ollama(model="qwen3.5:9b", base_url="http://localhost:11434", request_timeout=120.0, thinking=False)

    logger.info("warming up the embedding model and the LLM...")
    start_time = time.perf_counter()
    try:
        _ = app.state.embed_model.get_query_embedding("warmup probe")
        _ = app.state.llm_client.complete("Hi", max_tokens=1)
        duration = time.perf_counter() - start_time
        logger.info(f"Embedding model '{EMBED_MODEL}' and LLM model 'qwen3.5:9b' warmed up and ready in {duration:.2f}s.")
    except Exception as e:
        logger.warning(f"Warmup warning: {e}. Ollama may still load the LLM lazily on first query.")

    logger.info("All dependencies initialized successfully! API is ready to serve requests.")

    yield

    # SHUTDOWN
    logger.info("Shutting down: closing database connection pool...")
    app.state.db_pool.close_all()
    logger.info("All connections closed.")

app = FastAPI(
    title="RAG Backend API",
    description="FastAPI Interface for local RAG pipeline with pgvector and Ollama",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(query.router)
app.include_router(upload.router)
app.include_router(documents.router)


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok", "app": "RAG Backend API"}

@app.get("/")
def root():
    return {
        "message": "The API is running",
        "docs": "http://127.0.0.1:8000/docs"
    }