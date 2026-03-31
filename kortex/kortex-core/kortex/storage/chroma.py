"""
ChromaDB Client for KORTEX

Provides vector storage and retrieval for RAG:
- Per-project collections
- SentenceTransformer embeddings (all-MiniLM-L6-v2)
- Persistent storage
- Query and upsert operations
"""

import os
import logging
from typing import Optional, List, Dict, Any

logger = logging.getLogger(__name__)

# Default embedding model - lightweight and fast
DEFAULT_EMBEDDING_MODEL = 'all-MiniLM-L6-v2'
DEFAULT_PERSIST_DIR = "./data/chroma"


class ChromaClient:
    """
    Singleton ChromaDB client for KORTEX.
    
    Features:
    - Lazy initialization of ChromaDB and embedder
    - Per-project collections (project_{id})
    - Global collection for cross-project queries
    """
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._client = None
            cls._instance._embedder = None
            cls._instance._initialized = False
        return cls._instance
    
    def _get_client(self):
        """Lazy-load ChromaDB client."""
        if self._client is None:
            try:
                import chromadb
                from chromadb.config import Settings
                
                persist_dir = os.environ.get("CHROMA_PERSIST_DIR", DEFAULT_PERSIST_DIR)
                
                # Ensure directory exists
                os.makedirs(persist_dir, exist_ok=True)
                
                self._client = chromadb.PersistentClient(
                    path=persist_dir,
                    settings=Settings(
                        anonymized_telemetry=False,
                        allow_reset=True
                    )
                )
                logger.info(f"ChromaDB initialized at {persist_dir}")
            except ImportError:
                logger.warning(
                    "ChromaDB not installed. Install with: pip install chromadb"
                )
                raise
            except Exception as e:
                logger.error(f"Failed to initialize ChromaDB: {e}")
                raise
        return self._client
    
    def _get_embedder(self):
        """Lazy-load SentenceTransformer embedder."""
        if self._embedder is None:
            try:
                from sentence_transformers import SentenceTransformer
                
                model_name = os.environ.get(
                    "EMBEDDING_MODEL", 
                    DEFAULT_EMBEDDING_MODEL
                )
                
                logger.info(f"Loading embedding model: {model_name}")
                self._embedder = SentenceTransformer(model_name)
                logger.info("Embedding model loaded successfully")
            except ImportError:
                logger.warning(
                    "sentence-transformers not installed. "
                    "Install with: pip install sentence-transformers"
                )
                raise
            except Exception as e:
                logger.error(f"Failed to load embedding model: {e}")
                raise
        return self._embedder
    
    def _get_collection_name(self, project_id: Optional[str]) -> str:
        """Get collection name for a project."""
        if project_id:
            # Sanitize project_id for collection name
            safe_id = "".join(
                c if c.isalnum() or c in "_-" else "_" 
                for c in project_id
            )
            return f"project_{safe_id}"
        return "global"
    
    async def query(
        self,
        query: str,
        project_id: Optional[str] = None,
        n_results: int = 5,
        where: Optional[Dict[str, Any]] = None,
        where_document: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Query ChromaDB for relevant documents.
        
        Args:
            query: Search query text
            project_id: Optional project scope (uses project collection)
            n_results: Number of results to return
            where: Optional metadata filter
            where_document: Optional document content filter
            
        Returns:
            Dict with documents, metadatas, distances, ids
        """
        try:
            client = self._get_client()
            collection_name = self._get_collection_name(project_id)
            
            # Try to get collection (may not exist)
            try:
                collection = client.get_collection(collection_name)
            except Exception:
                logger.debug(f"Collection '{collection_name}' not found")
                return {"documents": [[]], "metadatas": [[]], "distances": [[]], "ids": [[]]}
            
            # Generate query embedding
            embedder = self._get_embedder()
            query_embedding = embedder.encode(query).tolist()
            
            # Build query params
            query_params = {
                "query_embeddings": [query_embedding],
                "n_results": min(n_results, collection.count()) if collection.count() > 0 else n_results
            }
            
            if where:
                query_params["where"] = where
            if where_document:
                query_params["where_document"] = where_document
            
            # Execute query
            results = collection.query(**query_params)
            
            logger.debug(
                f"Query '{query[:50]}...' returned {len(results.get('documents', [[]])[0])} results"
            )
            
            return results
            
        except ImportError as e:
            logger.warning(f"Missing dependency for ChromaDB: {e}")
            return {"documents": [[]], "metadatas": [[]], "distances": [[]], "ids": [[]]}
        except Exception as e:
            logger.error(f"ChromaDB query failed: {e}")
            return {"documents": [[]], "metadatas": [[]], "distances": [[]], "ids": [[]]}
    
    async def upsert(
        self,
        project_id: str,
        documents: List[Dict[str, Any]]
    ) -> int:
        """
        Add or update documents in ChromaDB.
        
        Args:
            project_id: Project ID for collection
            documents: List of dicts with:
                - id: Unique document ID
                - content: Document text content
                - metadata: Optional metadata dict
                
        Returns:
            Number of documents upserted
        """
        if not documents:
            return 0
            
        try:
            client = self._get_client()
            collection_name = self._get_collection_name(project_id)
            collection = client.get_or_create_collection(collection_name)
            
            embedder = self._get_embedder()
            
            ids = []
            contents = []
            metadatas = []
            embeddings = []
            
            for doc in documents:
                doc_id = doc.get("id")
                content = doc.get("content", "")
                metadata = doc.get("metadata", {})
                
                if not doc_id or not content:
                    continue
                
                ids.append(str(doc_id))
                contents.append(content)
                metadatas.append(metadata)
                embeddings.append(embedder.encode(content).tolist())
            
            if not ids:
                return 0
            
            # Upsert to collection
            collection.upsert(
                ids=ids,
                embeddings=embeddings,
                documents=contents,
                metadatas=metadatas
            )
            
            logger.info(f"Upserted {len(ids)} documents to collection '{collection_name}'")
            return len(ids)
            
        except Exception as e:
            logger.error(f"ChromaDB upsert failed: {e}")
            return 0
    
    async def delete(
        self,
        project_id: str,
        ids: Optional[List[str]] = None,
        where: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Delete documents from ChromaDB.
        
        Args:
            project_id: Project ID for collection
            ids: Optional list of document IDs to delete
            where: Optional metadata filter for deletion
            
        Returns:
            True if deletion succeeded
        """
        try:
            client = self._get_client()
            collection_name = self._get_collection_name(project_id)
            
            try:
                collection = client.get_collection(collection_name)
            except Exception:
                logger.debug(f"Collection '{collection_name}' not found for deletion")
                return True
            
            if ids:
                collection.delete(ids=ids)
                logger.info(f"Deleted {len(ids)} documents from '{collection_name}'")
            elif where:
                collection.delete(where=where)
                logger.info(f"Deleted documents matching filter from '{collection_name}'")
            
            return True
            
        except Exception as e:
            logger.error(f"ChromaDB delete failed: {e}")
            return False
    
    async def delete_collection(self, project_id: str) -> bool:
        """
        Delete entire collection for a project.
        
        Args:
            project_id: Project ID for collection
            
        Returns:
            True if deletion succeeded
        """
        try:
            client = self._get_client()
            collection_name = self._get_collection_name(project_id)
            
            client.delete_collection(collection_name)
            logger.info(f"Deleted collection '{collection_name}'")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete collection: {e}")
            return False
    
    async def get_stats(self, project_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Get statistics about a collection.
        
        Args:
            project_id: Optional project ID (None for global)
            
        Returns:
            Dict with count, collection_name
        """
        try:
            client = self._get_client()
            collection_name = self._get_collection_name(project_id)
            
            try:
                collection = client.get_collection(collection_name)
                return {
                    "collection_name": collection_name,
                    "count": collection.count(),
                    "exists": True
                }
            except Exception:
                return {
                    "collection_name": collection_name,
                    "count": 0,
                    "exists": False
                }
                
        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
            return {
                "collection_name": self._get_collection_name(project_id),
                "count": 0,
                "exists": False,
                "error": str(e)
            }


# Singleton instance
chroma_client = ChromaClient()
