"""Optional persistent Chroma memory with a SQLite-compatible fallback."""

import hashlib
import logging
import os
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger("auralytix.memory")
os.environ.setdefault("ANONYMIZED_TELEMETRY", "FALSE")

try:
    import httpx
except ImportError:
    httpx = None

_MEMORY_ERRORS = (OSError, ValueError, RuntimeError, ConnectionError)
if httpx is not None:
    _MEMORY_ERRORS = _MEMORY_ERRORS + (httpx.HTTPError,)


class ContextMemory:
    def __init__(self) -> None:
        self._collection = None
        if os.getenv("CHROMA_ENABLED", "true").strip().lower() == "false":
            return
        if (
            os.getenv("LLM_PROVIDER", "openrouter").strip().lower() != "ollama"
            and os.getenv("CHROMA_FORCE", "false").strip().lower() != "true"
        ):
            return
        try:
            import chromadb
            from chromadb.config import Settings
            from chromadb.utils.embedding_functions import OllamaEmbeddingFunction
            path = Path(os.getenv("CHROMA_PATH", "./data/chroma")).expanduser()
            path.mkdir(parents=True, exist_ok=True)
            client = chromadb.PersistentClient(
                path=str(path),
                settings=Settings(anonymized_telemetry=False),
            )
            embedding = OllamaEmbeddingFunction(
                url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
                model_name=os.getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text"),
            )
            self._collection = client.get_or_create_collection("auralytix_context", embedding_function=embedding)
        except (ImportError, OSError, ValueError, AttributeError) as exc:
            logger.info("Chroma memory unavailable; SQLite history remains active (%s)", type(exc).__name__)

    def retrieve(self, session_id: str, query: str, limit: int = 3) -> List[Dict[str, str]]:
        if self._collection is None:
            return []
        try:
            result = self._collection.query(
                query_texts=[query],
                n_results=limit,
                where={"session_id": session_id},
            )
            documents = (result.get("documents") or [[]])[0]
            return [{"role": "assistant", "content": value} for value in documents if value]
        except _MEMORY_ERRORS as exc:
            logger.warning("Context retrieval failed (%s)", type(exc).__name__)
            self._collection = None
            return []

    def add(self, session_id: str, query: str, summary: str) -> None:
        if self._collection is None:
            return
        try:
            digest = hashlib.sha256(f"{session_id}:{query}".encode()).hexdigest()
            self._collection.upsert(
                ids=[digest],
                documents=[f"Question: {query}\nSummary: {summary}"],
                metadatas=[{"session_id": session_id}],
            )
        except _MEMORY_ERRORS as exc:
            logger.warning("Context storage failed (%s)", type(exc).__name__)
            self._collection = None
