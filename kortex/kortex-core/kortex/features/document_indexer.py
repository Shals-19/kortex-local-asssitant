from pathlib import Path
from typing import List
import logging
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from ..storage.chroma import chroma_client
from ..storage.database import get_session
from ..storage import crud
import fitz  # pymupdf
from docx import Document as DocxDocument

logger = logging.getLogger(__name__)

class DocumentIndexer:
    """Index documents for RAG"""
    
    SUPPORTED_TYPES = {'.pdf', '.docx', '.txt', '.md'}
    
    async def index_document(self, project_id: str, file_path: str):
        """Parse and index a document"""
        path = Path(file_path)
        if path.suffix not in self.SUPPORTED_TYPES:
            return
            
        # Parse based on type
        if path.suffix == '.pdf':
            chunks = await self._parse_pdf(path)
        elif path.suffix == '.docx':
            chunks = await self._parse_docx(path)
        else:
            chunks = await self._parse_text(path)
            
        # Store in ChromaDB
        documents = []
        for i, chunk in enumerate(chunks):
            documents.append({
                "id": f"{path.name}_{i}",
                "content": chunk["text"],
                "metadata": {
                    "filename": path.name,
                    "section": chunk.get("section", f"Chunk {i+1}"),
                    "page": chunk.get("page")
                }
            })
            
        await chroma_client.upsert(project_id, documents)
        
        # Update database
        async with get_session() as session:
            await crud.upsert_document(
                session,
                project_id=project_id,
                filename=path.name,
                filepath=str(path),
                doc_type=path.suffix[1:],
                chunk_count=len(chunks)
            )
        
        logger.info(f"Indexed {path.name}: {len(chunks)} chunks")
    
    async def _parse_pdf(self, path: Path) -> List[dict]:
        """Parse PDF with PyMuPDF"""
        chunks = []
        with fitz.open(path) as doc:
            for page_num, page in enumerate(doc, 1):
                text = page.get_text()
                # Split into 512-token chunks with 50-token overlap
                for chunk in self._chunk_text(text):
                    chunks.append({
                        "text": chunk,
                        "page": page_num
                    })
        return chunks
    
    async def _parse_docx(self, path: Path) -> List[dict]:
        """Parse DOCX with python-docx"""
        doc = DocxDocument(path)
        text = "\n".join([para.text for para in doc.paragraphs])
        return [{"text": chunk} for chunk in self._chunk_text(text)]
    
    async def _parse_text(self, path: Path) -> List[dict]:
        """Parse plain text"""
        text = path.read_text(encoding='utf-8')
        return [{"text": chunk} for chunk in self._chunk_text(text)]
    
    def _chunk_text(self, text: str, chunk_size: int = 512, overlap: int = 50) -> List[str]:
        """Split text into overlapping chunks"""
        words = text.split()
        chunks = []
        for i in range(0, len(words), chunk_size - overlap):
            chunk = " ".join(words[i:i + chunk_size])
            if chunk:
                chunks.append(chunk)
        return chunks

document_indexer = DocumentIndexer()

class DocumentWatcher(FileSystemEventHandler):
    """Watch for new documents and auto-index"""
    
    def __init__(self, project_id: str, docs_dir: str):
        self.project_id = project_id
        self.docs_dir = docs_dir
        
    def on_created(self, event):
        if not event.is_directory:
            path = Path(event.src_path)
            if path.suffix in DocumentIndexer.SUPPORTED_TYPES:
                # Async call wrapped
                import asyncio
                asyncio.create_task(
                    document_indexer.index_document(self.project_id, str(path))
                )
