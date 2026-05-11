from dataclasses import dataclass
from typing import Any
# pyrefly: ignore [missing-import]
import chromadb
from app.config import get_settings


@dataclass
class RetrievedChunk:
    text: str
    source: str
    score: float
    metadata: dict[str, Any]


class ChromaService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._client: Any | None = None

    def _connect(self) -> Any | None:
        if self._client is not None:
            return self._client
        try:
            # pyrefly: ignore [missing-import]
            import chromadb

            self._client = chromadb.HttpClient(host=self.settings.chroma_host, port=self.settings.chroma_port)
            return self._client
        except Exception:
            return None

    def collection_name(self, project_id: str) -> str:
        return f"project_{project_id.replace('-', '_')}"

    async def ensure_project_collection(self, project_id: str) -> None:
        client = self._connect()
        if client is None:
            return
        client.get_or_create_collection(
            self.collection_name(project_id),
            metadata={"hnsw:space": "cosine"},
        )

    async def upsert_chunks(self, project_id: str, file_id: str, filename: str, chunks: list[str], embeddings: list[list[float]]) -> None:
        client = self._connect()
        if client is None or not chunks:
            return
        collection = client.get_or_create_collection(
            self.collection_name(project_id),
            metadata={"hnsw:space": "cosine"},
        )
        ids = [f"{file_id}:{index}" for index in range(len(chunks))]
        metadata = [{"project_id": project_id, "file_id": file_id, "filename": filename, "chunk_index": index} for index in range(len(chunks))]
        collection.upsert(ids=ids, documents=chunks, metadatas=metadata, embeddings=embeddings or None)

    async def delete_file_chunks(self, project_id: str, file_id: str) -> None:
        """Delete all chunks belonging to a specific file from the collection."""
        client = self._connect()
        if client is None:
            return
        try:
            collection = client.get_or_create_collection(
                self.collection_name(project_id),
                metadata={"hnsw:space": "cosine"},
            )
            collection.delete(where={"file_id": {"$eq": file_id}})
        except Exception:
            pass

    async def query(self, project_id: str, query_text: str, query_embedding: list[float] | None, top_k: int = 16, threshold: float = 0.72) -> list[RetrievedChunk]:
        """
        Retrieve top-k chunks from ChromaDB and rerank.
        ChromaDB with hnsw:space=cosine returns distance (0–2), not similarity.
        Convert: similarity = 1 - (distance / 2), filter by threshold.
        """
        client = self._connect()
        if client is None:
            return []
        try:
            collection = client.get_or_create_collection(
                self.collection_name(project_id),
                metadata={"hnsw:space": "cosine"},
            )
            kwargs: dict[str, Any] = {
                "n_results": top_k,
                "include": ["documents", "metadatas", "distances"],
            }
            if query_embedding:
                kwargs["query_embeddings"] = [query_embedding]
            else:
                kwargs["query_texts"] = [query_text]
            result = collection.query(**kwargs)
            docs = result.get("documents", [[]])[0]
            metas = result.get("metadatas", [[]])[0]
            dists = result.get("distances", [[]])[0]

            chunks: list[RetrievedChunk] = []
            for doc, meta, dist in zip(docs, metas, dists, strict=False):
                # Convert cosine distance to similarity
                similarity = 1 - (dist / 2)
                if similarity >= threshold:
                    source = f"{meta.get('filename', 'unknown')} chunk {meta.get('chunk_index', '?')}"
                    chunks.append(RetrievedChunk(text=doc, source=source, score=similarity, metadata=meta))

            # Keyword reranking — lightweight, no PyTorch needed
            return self._keyword_rerank(chunks, query_text, top_k=8)
        except Exception:
            return []

    def _keyword_rerank(self, chunks: list[RetrievedChunk], query: str, top_k: int = 8) -> list[RetrievedChunk]:
        """Rerank by combining cosine similarity (70%) with keyword overlap (30%)."""
        query_words = set(query.lower().split())
        for chunk in chunks:
            word_overlap = len(query_words & set(chunk.text.lower().split()))
            chunk.score = chunk.score * 0.7 + (word_overlap / max(len(query_words), 1)) * 0.3
        return sorted(chunks, key=lambda c: -c.score)[:top_k]


chroma_service = ChromaService()
