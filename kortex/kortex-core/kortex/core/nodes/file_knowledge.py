"""
File & Knowledge Node

Unified node for files and documents:
- Fast file location via Everything SDK (Windows) or fallback
- Project file map maintenance
- Document parsing (PDF, DOCX)
- ChromaDB RAG queries
- 1 LLM inference pass for RAG answer synthesis only
"""

from typing import Dict, Any, Optional, List
import logging
import subprocess
import fnmatch
import os
from pathlib import Path

from ..state import KortexState
from ...llm.schemas import RAGAnswer

logger = logging.getLogger(__name__)

# Everything SDK CLI path (Windows)
EVERYTHING_CLI = "es.exe"  # From voidtools


# ============= LAZY IMPORTS =============
# These are imported lazily to avoid circular imports and startup overhead

_chroma_client = None
_lifecycle_manager = None
_db_session_factory = None


def _get_chroma_client():
    """Get or create ChromaDB client (lazy import)"""
    global _chroma_client
    if _chroma_client is None:
        from ...storage.chroma import chroma_client
        _chroma_client = chroma_client
    return _chroma_client


def _get_lifecycle_manager():
    """Get or create lifecycle manager (lazy import)"""
    global _lifecycle_manager
    if _lifecycle_manager is None:
        from ...llm.ollama_client import OllamaClient
        from ...llm.lifecycle import ModelLifecycleManager
        from ...llm.outlines_decoder import OllamaConstrainedDecoder
        
        client = OllamaClient()
        _lifecycle_manager = OllamaConstrainedDecoder(client)
    return _lifecycle_manager


# ============= FILE KNOWLEDGE NODE =============

async def file_knowledge_node(state: KortexState) -> Dict[str, Any]:
    """
    File & Knowledge Node
    - File search: Pure Python (no LLM)
    - RAG synthesis: 1 LLM pass
    
    Args:
        state: Current KortexState
        
    Returns:
        State updates with results
    """
    intent_type = state.get("intent_type", "")
    user_input = state.get("user_input", "")
    project_id = state.get("project_id")
    
    # Route based on intent
    if intent_type in ("question", "query", "explain"):
        return await _handle_rag_query(state, user_input, project_id)
    elif intent_type in ("file_search", "file_locate"):
        return await _handle_file_search(state, user_input, project_id)
    else:
        # General file context gathering for other nodes
        return await _gather_file_context(state, project_id)


async def _handle_rag_query(
    state: KortexState, 
    query: str, 
    project_id: Optional[str]
) -> Dict[str, Any]:
    """Handle RAG question with ChromaDB retrieval + LLM synthesis"""
    
    # Check LLM pass limit
    if state.get("llm_passes", 0) >= 2:
        return {
            "llm_passes": state.get("llm_passes", 0),
            "error": "LLM pass limit reached"
        }
    
    # Retrieve relevant chunks from ChromaDB
    try:
        chroma = _get_chroma_client()
        results = await chroma.query(
            query=query,
            project_id=project_id,
            n_results=5
        )
        
        if not results or not results.get("documents") or not results["documents"][0]:
            return {
                "llm_passes": state.get("llm_passes", 0),
                "rag_results": [],
                "response": "No relevant documents found for your query."
            }
        
        # Format context from retrieved chunks
        context_chunks = []
        sources = []
        documents = results["documents"][0]
        metadatas = results.get("metadatas", [[]])[0]
        
        for i, doc in enumerate(documents):
            context_chunks.append(f"[{i+1}] {doc}")
            if i < len(metadatas):
                meta = metadatas[i] or {}
                sources.append(
                    f"{meta.get('filename', 'Unknown')} - {meta.get('section', 'Unknown section')}"
                )
            else:
                sources.append("Unknown source")
        
        context = "\n\n".join(context_chunks)
        
        # Synthesize answer with LLM
        personality = state.get("personality_preset", "jarvis")
        lifecycle = _get_lifecycle_manager()
        
        answer = await lifecycle.generate_structured(
            prompt=f"""Based on the following context, answer the question.

Context:
{context}

Question: {query}

Provide a clear, accurate answer citing the source numbers [1], [2], etc.""",
            schema=RAGAnswer,
            system=_get_rag_system_prompt(personality)
        )
        
        # Format response with sources
        source_list = "\n".join(
            f"  [{i+1}] {s}" for i, s in enumerate(sources[:3])
        )
        
        return {
            "llm_passes": state.get("llm_passes", 0) + 1,
            "rag_results": results,
            "response": f"{answer.answer}\n\nSources:\n{source_list}"
        }
        
    except Exception as e:
        logger.error(f"RAG query failed: {e}")
        return {
            "llm_passes": state.get("llm_passes", 0),
            "error": f"RAG query failed: {e}"
        }


async def _handle_file_search(
    state: KortexState, 
    query: str, 
    project_id: Optional[str]
) -> Dict[str, Any]:
    """Handle file search using Everything SDK or fallback"""
    
    # Get project root
    project_root = None
    if project_id:
        try:
            from ...storage.database import get_session
            from ...storage import crud
            
            async with get_session() as session:
                project = await crud.ProjectCRUD.get(session, project_id)
                if project:
                    project_root = project.root_path
        except Exception as e:
            logger.warning(f"Could not fetch project root: {e}")
    
    # Try Everything SDK first (Windows)
    results = await _search_everything(query, project_root)
    
    if not results:
        # Fallback to os.walk
        results = await _search_fallback(query, project_root or ".")
    
    return {
        "llm_passes": state.get("llm_passes", 0),
        "file_search_results": results,
        "response": _format_file_results(results)
    }


async def _search_everything(query: str, scope: Optional[str] = None) -> List[dict]:
    """Search using Everything SDK (voidtools)"""
    try:
        cmd = [EVERYTHING_CLI, "-r", query]  # -r for regex
        if scope:
            cmd.extend(["-path", scope])
        
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True, 
            timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        if result.returncode == 0:
            files = result.stdout.strip().split("\n")
            return [
                {"path": f, "name": Path(f).name} 
                for f in files if f.strip()
            ]
    except FileNotFoundError:
        logger.debug("Everything SDK (es.exe) not found, using fallback")
    except subprocess.TimeoutExpired:
        logger.warning("Everything SDK search timed out")
    except Exception as e:
        logger.debug(f"Everything SDK error: {e}")
    return []


async def _search_fallback(pattern: str, root: str) -> List[dict]:
    """Fallback file search using os.walk"""
    results = []
    try:
        for dirpath, _, filenames in os.walk(root):
            for filename in filenames:
                if fnmatch.fnmatch(filename.lower(), f"*{pattern.lower()}*"):
                    full_path = os.path.join(dirpath, filename)
                    results.append({"path": full_path, "name": filename})
                    if len(results) >= 50:
                        return results
    except Exception as e:
        logger.error(f"Fallback search failed: {e}")
    return results


async def _gather_file_context(
    state: KortexState, 
    project_id: Optional[str]
) -> Dict[str, Any]:
    """Gather file context for project"""
    
    if not project_id:
        return {"llm_passes": state.get("llm_passes", 0)}
    
    try:
        from ...storage.database import get_session
        from ...storage import crud
        
        async with get_session() as session:
            # Get indexed documents
            docs = await crud.DocumentCRUD.get_by_project(session, project_id)
            
            file_context = {
                "indexed_documents": [
                    {
                        "name": d.filename, 
                        "type": d.doc_type, 
                        "chunks": d.chunk_count
                    }
                    for d in docs
                ]
            }
            
        return {
            "llm_passes": state.get("llm_passes", 0),
            "file_context": file_context
        }
    except Exception as e:
        logger.error(f"Failed to gather file context: {e}")
        return {"llm_passes": state.get("llm_passes", 0)}


def _format_file_results(results: List[dict]) -> str:
    """Format file search results for display"""
    if not results:
        return "No files found matching your search."
    
    lines = [f"Found {len(results)} file(s):"]
    for r in results[:10]:
        lines.append(f"  • {r['name']}")
        lines.append(f"    {r['path']}")
    
    if len(results) > 10:
        lines.append(f"  ... and {len(results) - 10} more")
    
    return "\n".join(lines)


def _get_rag_system_prompt(personality: str) -> str:
    """Get RAG system prompt based on personality"""
    prompts = {
        'jarvis': (
            "You are JARVIS. Synthesize information from documents with British "
            "precision. Cite sources."
        ),
        'friday': (
            "You are FRIDAY. Give a direct answer from the docs. Keep it concise, boss."
        ),
        'edith': (
            "You are EDITH. Provide tactical intelligence from documents. Cite all sources."
        ),
        'cortana': (
            "You are Cortana. Provide insightful analysis from the documents. Be warm "
            "and helpful while citing sources."
        ),
        'neutral': "Synthesize a clear answer from the provided documents. Cite sources."
    }
    return prompts.get(personality, prompts['neutral'])


# ============= SYNCHRONOUS WRAPPER =============
# For LangGraph compatibility (if needed)

def file_knowledge_node_sync(state: KortexState) -> Dict[str, Any]:
    """
    Synchronous wrapper for file_knowledge_node.
    
    Args:
        state: Current KortexState
        
    Returns:
        State updates with results
    """
    import asyncio
    
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(file_knowledge_node(state))
