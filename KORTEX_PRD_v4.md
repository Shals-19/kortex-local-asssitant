# Product Requirements Document
## KORTEX — Local-First AI Developer Cognition Platform

**Document Version:** 4.0 | **Last Updated:** May 2026

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Objectives](#2-objectives)
3. [System Constraints & Design Principles](#3-system-constraints--design-principles)
4. [Core Features](#4-core-features)
5. [Project-Scoped Chat & Context Isolation](#5-project-scoped-chat--context-isolation)
6. [System Architecture](#6-system-architecture)
7. [Context Engineering Architecture](#7-context-engineering-architecture)
8. [AI & LLM Strategy](#8-ai--llm-strategy)
9. [RAG Pipeline](#9-rag-pipeline)
10. [Workflow Generation System](#10-workflow-generation-system)
11. [Project Cognition Engine](#11-project-cognition-engine)
12. [Personality & Memory System](#12-personality--memory-system)
13. [Voice Command Interface](#13-voice-command-interface)
14. [Safety & Governance](#14-safety--governance)
15. [Technology Stack](#15-technology-stack)
16. [Database & Storage Design](#16-database--storage-design)
17. [Docker Deployment Architecture](#17-docker-deployment-architecture)
18. [API Design](#18-api-design)
19. [UI Requirements](#19-ui-requirements)
20. [Non-Functional Requirements](#20-non-functional-requirements)
21. [Future Scope](#21-future-scope)
22. [Success Criteria](#22-success-criteria)

---

## 1. Project Overview

### 1.1 Product Summary

KORTEX is a local-first AI orchestration assistant built for developers. It combines project management, semantic retrieval (RAG), AI-powered workflow generation, contextual reasoning, and persistent per-project memory into a unified platform that runs entirely on the developer's own machine via Docker.

Unlike traditional AI assistants that treat every conversation as a blank slate, KORTEX maintains a persistent understanding of each project — its architecture, decisions, code structure, and history. Every project has a completely isolated context: its own chat history, its own embedded knowledge base, and its own memory. Switching between projects never contaminates context.

**Version 3.0 introduces full Docker deployability**, meaning the entire stack — backend, frontend, vector database, LLM runtime, and voice services — starts with a single `docker compose up` command on any machine running Docker, whether Windows, macOS, or Linux, with or without a GPU. This version also introduces the **Customizable Personality System** and **Voice Command Interface**.

### 1.2 What Makes KORTEX Different

| Capability | Traditional AI Assistants | KORTEX |
|---|---|---|
| Memory between sessions | None — stateless | Persistent per-project `brain.json` |
| Context scope | One global thread | Fully isolated per-project |
| Infrastructure | Cloud-dependent | Runs entirely on local Docker |
| Code privacy | Data sent to cloud | Raw code never leaves the machine |
| Responses | Generic | Grounded in your actual codebase |
| Personality | Fixed global tone | Fully customizable per-project personas |
| Input modality | Text only | Text + Voice (local STT/TTS) |

### 1.3 Hardware Requirements

| Tier | Specification | Performance |
|---|---|---|
| Minimum | 16 GB RAM, 20 GB disk, any modern CPU | 2–4 tokens/sec (qwen2.5:7b on CPU) |
| Recommended | 16 GB RAM, NVIDIA GPU with 8 GB VRAM | 20–40 tokens/sec |
| Optimal | 32 GB RAM, NVIDIA GPU with 12+ GB VRAM | Full speed, fast indexing, real-time voice |

> **Note:** Voice services (Whisper + Kokoro) add approximately 2 GB RAM overhead. Minimum RAM for voice-enabled deployments is 18 GB.

---

## 2. Objectives

### 2.1 Primary Objectives

The primary goal of KORTEX is to build a modular, Docker-deployable AI assistant that understands developer projects at a deep level. It must support semantic project understanding using a fully local RAG pipeline built on ChromaDB and `nomic-embed-text`, and it must generate structured, executable workflows using `qwen2.5:7b` running locally via Ollama.

Every project in KORTEX must have its own isolated chat history and persistent memory so that context from one project is never visible when working in another. The system must maintain full privacy by ensuring that raw source code and file contents are never transmitted to external APIs under any circumstances.

The system must be deployable on any machine with Docker installed. No manual Python environment setup, no manual dependency installation, and no manual model downloads — everything is handled automatically by Docker Compose on first start.

### 2.2 Secondary Objectives

Beyond the core feature set, KORTEX aims to create a reusable orchestration framework that can be extended to other domains in the future. It should provide real-time project insights through an on-demand cognition engine, maintain complete audit logs for all AI-generated actions, and support extensible tool and plugin integration in future versions.

KORTEX v3.0 additionally aims to support fully customizable, user-defined personality personas and local voice interaction as first-class citizens of the platform — not afterthoughts.

---

## 3. System Constraints & Design Principles

### 3.1 Hard Constraints

**No raw code leaves the system.** This is an absolute constraint. When the external API fallback is used, only Qwen2.5:7b-generated natural language summaries are transmitted — never file contents, file names, or directory paths.

**Fully Docker-deployable.** The entire stack must start with `docker compose up` and require zero manual setup beyond copying a `.env` file. This includes automatic model downloads on first start.

**No Nginx.** Services are exposed directly for local development simplicity. Nginx can be added by the user if they choose to expose KORTEX over a network, but it is not part of the default configuration.

**Project context isolation.** Switching projects must result in a completely fresh context window assembled from that project's data only. There must be no technical possibility of one project's embeddings, messages, or memory appearing in another project's context.

**Local embeddings only.** All embedding generation must use `nomic-embed-text` running locally via Ollama. No embedding API calls are made to external services.

**Local voice processing only.** STT (Whisper) and TTS (Kokoro) must run entirely within the `kortex-voice` Docker container. Audio data never leaves the local machine.

**Personality is data, not code.** Personality definitions must be stored in the database and loaded at runtime. No personality logic is hardcoded in application source files.

### 3.2 Design Principles

The system is designed to fail gracefully. If Ollama is slow or temporarily unavailable, the system queues requests and informs the user rather than crashing. All AI-generated actions are logged and attributable through the audit system. External API calls are opt-in, disabled by default in the environment configuration, and strictly limited to summarized content. Each system component — RAG, workflow generation, memory, chat, personality, and voice — is independently replaceable without affecting the others.

---

## 4. Core Features

### 4.1 Project Management

**What it does:** Each project in KORTEX is a fully isolated unit. It has its own metadata (name, description, creation date, status), its own uploaded files and their vector embeddings in a dedicated ChromaDB collection, its own chat history and persistent memory, its own generated workflows, and its own audit logs.

**Methodology:** Projects are represented as rows in the SQLite `projects` table. On creation, KORTEX automatically provisions a ChromaDB collection named `project_{uuid}` and an empty `brain.json` memory record. The `personality_id` foreign key links each project to one personality record from the `personalities` table. On archival, the project's ChromaDB collection is retained (not deleted) to allow data recovery; physical deletion is a separate Tier 3 action.

**Tech Stack:** SQLAlchemy 2.0 (async) for DB operations, ChromaDB Python client for collection lifecycle management, FastAPI for CRUD endpoints, Alembic for schema migrations.

Users can create, list, update, and archive projects. Each project can be summarized by the cognition engine on demand, and its full data can be exported at any time.

### 4.2 Task & Issue Management

**What it does:** KORTEX maintains a lightweight task tracker scoped to each project. Tasks can be created, updated, and closed, and each carries a status of `open`, `in_progress`, `resolved`, or `deferred`. The system maintains a decision log that records what was decided, why, and when — useful for reconstructing the reasoning behind architectural choices. Every change is captured in the audit history, and the last 10 actions per project can be undone.

**Methodology:** Tasks are stored in the `tasks` table with a `project_id` foreign key. Status transitions are validated server-side via a state machine (e.g., `open → in_progress → resolved` is valid; `resolved → open` triggers a reopen audit entry). All Tier 2 mutations (create, update, close) are written to `audit_logs` atomically using SQLAlchemy's async session within the same transaction. Undo is implemented as a snapshot diff: before a Tier 2 task operation, the prior state is serialized to JSON and stored in the audit record's `payload` field, enabling restoration.

**Tech Stack:** SQLAlchemy 2.0 async ORM, Pydantic v2 for request/response validation, FastAPI routers for endpoint organization.

### 4.3 Workflow Generation System

**What it does:** KORTEX converts natural language instructions into structured, reusable workflow pipelines stored as validated JSON. A user types something like "create a workflow to lint, test, and build the project" and the system produces an executable command sequence tailored to the project's detected tech stack.

**Methodology:** The Planner Agent constructs a structured prompt embedding the project's cognition-detected tech stack, the user's natural language instruction, and the required JSON output schema. This prompt is sent to `qwen2.5:7b` via the Ollama REST API with `temperature: 0.1` for deterministic JSON output. The response is parsed with Python's `json.loads` and validated against a Pydantic schema. If validation fails, a corrective prompt is assembled with the specific validation error message and a second attempt is made. After two failures, the system optionally falls back to the external API. Validated workflows are versioned (version integer incremented on update) and stored in SQLite.

**Tech Stack:** Ollama REST API (`/api/generate` with `stream: false`), Pydantic v2 for JSON schema validation, SQLAlchemy for persistence, `subprocess` + `asyncio` for dry-run and live execution with streaming output.

Workflows are versioned, linked to a project, and stored in SQLite. They can be executed in dry-run mode for preview or live mode with explicit Tier 3 confirmation. The full workflow schema is defined in [Section 10](#10-workflow-generation-system).

### 4.4 RAG-Based Knowledge System

**What it does:** Users upload files to a project — README files, source code, PDFs, configuration files — and KORTEX indexes them into a project-scoped ChromaDB collection. When a user asks a question, the system retrieves the most semantically relevant chunks from that collection, assembles them into the LLM context, and generates a grounded response with source attribution.

**Methodology:** Uploaded files are streamed to disk in the `uploads_data` Docker volume. File type is determined by both extension and MIME type (using Python's `python-magic` library for robustness). Text is extracted per format (raw read for code/text, PyMuPDF for PDFs). Extracted text is chunked using LangChain's `RecursiveCharacterTextSplitter` configured for 512-token chunks with 64-token overlap, using spaCy sentence boundaries as preferred split points. Each chunk is embedded by `nomic-embed-text` via a batch call to Ollama's `/api/embeddings` endpoint. The resulting vectors are upserted into the project's ChromaDB collection with full metadata. Indexing runs in a background `asyncio` task so the upload API returns immediately with a `202 Accepted` and the frontend polls or receives WebSocket progress events.

**Tech Stack:** PyMuPDF (`fitz`) for PDF text extraction, LangChain `RecursiveCharacterTextSplitter` for chunking, spaCy (`en_core_web_sm`) for sentence boundary detection, `nomic-embed-text` via Ollama for embedding, ChromaDB Python client for upsert and query, `python-magic` for MIME detection, `asyncio` background tasks for non-blocking indexing.

Supported file types include `.py`, `.js`, `.ts`, `.go`, `.rs`, `.java`, `.cpp`, `.c`, `.md`, `.txt`, `.pdf`, `.yaml`, `.json`, and `.toml`. The full pipeline is described in [Section 9](#9-rag-pipeline).

### 4.5 Project Cognition Engine

**What it does:** On user request, KORTEX analyzes the uploaded files for a project and produces a structured report covering what has been implemented, what is missing, an estimated completion percentage, detected technical debt, and prioritized next steps. This analysis is always triggered explicitly — never automatically — and the output is stored so it can be reviewed later without re-running the analysis.

**Methodology:** When analysis is triggered, the engine collects the project's README chunks (preferentially retrieved by embedding the query "project overview README"), the 30 most semantically relevant code chunks from ChromaDB using a broad embedding of the project description, plus all task records and workflow records. These are assembled into a structured multi-section prompt with explicit JSON output instructions. The prompt is sent to `qwen2.5:7b` with `temperature: 0.2`. The response is validated against a Pydantic `CognitionReport` schema. Validated reports are stored in `cognition_reports`; invalid responses trigger one retry with appended schema error context.

**Tech Stack:** ChromaDB client for top-30 retrieval, Ollama `/api/generate`, Pydantic v2 for schema validation, SQLAlchemy for persistence in `cognition_reports` table.

### 4.6 Customizable Personality System

**What it does:** KORTEX provides a fully dynamic personality system. The three default personas — JARVIS, FRIDAY, and EDITH — are editable templates stored in the `personalities` database table, not hardcoded constants. Users can additionally create unlimited custom personalities via a Personality Builder UI panel. Each personality defines a `name`, `system_prompt`, `verbosity` level, `response_format`, and `tone_tags`. Projects reference a personality via `personality_id` as a foreign key. On every LLM request, the active personality's `system_prompt` is dynamically loaded from the database and assembled into the context. Full methodology is in [Section 12](#12-personality--memory-system).

### 4.7 Voice Command Interface

**What it does:** KORTEX supports fully local voice input and output through a dedicated `kortex-voice` Docker service. Users can speak to KORTEX instead of typing; responses can optionally be spoken back using a synthesized voice. Voice input passes through the exact same backend pipeline as typed text. Full methodology is in [Section 13](#13-voice-command-interface).

### 4.8 Safety & Governance

All operations are classified into three permission tiers, and all Tier 2 and Tier 3 actions are recorded in the audit log. The full governance model is described in [Section 14](#14-safety--governance).

---

## 5. Project-Scoped Chat & Context Isolation

### 5.1 Isolation Model

Context isolation is a foundational requirement of KORTEX, not an afterthought. Every project has a completely separate state that is never shared with other projects.

```
Project Alpha                            Project Beta
──────────────────────────────           ──────────────────────────────
chat_history: [msg_1, msg_2, ...]        chat_history: [msg_1, ...]
memory: brain_alpha.json                 memory: brain_beta.json
chroma_collection: project_alpha_uuid    chroma_collection: project_beta_uuid
workflows: [wf_1, wf_2]                 workflows: []
personality: personality_id_X           personality: personality_id_Y
──────────────────────────────           ──────────────────────────────
         ↑                                        ↑
   Loaded when Alpha is active             Loaded when Beta is active
```

When Alpha is active, only Alpha's ChromaDB collection is queried. Only Alpha's messages are loaded into the context window. Only Alpha's memory is included in the system prompt. There is no code path through which Beta's data can appear in Alpha's context.

### 5.2 Chat Session Lifecycle

When a user activates a project, KORTEX loads that project's chat history, memory, and personality configuration (resolved by `personality_id` foreign key join). All subsequent messages, queries, and RAG retrievals are scoped to that project's data. When the user switches to a different project, the current project's session is persisted — the memory is updated with a session summary, the chat history is saved to SQLite — and the new project's session is loaded from scratch.

### 5.3 Persistent Chat History

All messages are stored in SQLite with a foreign key to their project. On session load, the last 20 messages for that project are included in the LLM context window. When older messages push the context over budget, they are summarized locally by Qwen2.5:7b and the summary is appended to the project's `brain.json`. The original messages are archived in SQLite and never deleted.

```sql
CREATE TABLE messages (
  id          TEXT PRIMARY KEY,
  project_id  TEXT NOT NULL REFERENCES projects(id),
  role        TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
  content     TEXT NOT NULL,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  token_count INTEGER,
  source      TEXT DEFAULT 'text',  -- 'text' | 'voice'
  metadata    TEXT  -- JSON: sources used, workflow triggered, etc.
);
```

> **Note:** The `source` column distinguishes voice-originated messages from typed messages. Both are processed identically by the backend pipeline; `source` is metadata only, used for UI labeling and analytics.

### 5.4 Context Window Assembly

Every time a user sends a message, KORTEX assembles the LLM context from scratch in a deterministic, project-scoped order.

```
[System Prompt]
  └─ Active personality's system_prompt (loaded dynamically from personalities table by personality_id)
  └─ Project name and description
  └─ Compressed project memory (brain.json)

[Retrieved Context]
  └─ Top-8 chunks from ChromaDB — project collection only

[Recent Chat History]
  └─ Last 20 messages from this project only

[Current User Message]
```

This assembly happens on every request. There is no persistent in-memory state that could drift or leak between projects.

---

## 6. System Architecture

### 6.1 Component Overview

```
┌──────────────────────────────────────────────────────────────────────┐
│                           KORTEX Platform                            │
│                                                                      │
│  ┌──────────────────┐         ┌──────────────────────────────────┐   │
│  │  React + TS      │◄───────►│         FastAPI Backend          │   │
│  │  Frontend        │  HTTP/  │                                  │   │
│  │  (port 5173)     │  WS     │  ┌──────────┐  ┌─────────────┐  │   │
│  └──────────────────┘         │  │  Router  │  │   Planner   │  │   │
│                               │  │  Agent   │  │   Agent     │  │   │
│  ┌──────────────────┐         │  └────┬─────┘  └──────┬──────┘  │   │
│  │  kortex-voice    │◄───────►│       │                │        │   │
│  │  (port 8002)     │  HTTP   │  ┌────▼────────────────▼─────┐  │   │
│  │  Whisper STT     │         │  │        Pipeline Layer      │  │   │
│  │  Kokoro TTS      │         │  │                            │  │   │
│  └──────────────────┘         │  │  RAG  │ Workflow │  Mem   │  │   │
│                               │  │  Pipe │ Generator│  Mgr   │  │   │
│                               │  │       │          │        │  │   │
│                               │  │  Cogn │ Task CRUD│  Aud   │  │   │
│                               │  │  ition│          │  it    │  │   │
│                               │  │       │          │        │  │   │
│                               │  │  Personality     │  Voice │  │   │
│                               │  │  Builder         │  Router│  │   │
│                               │  └────────────────────────────┘  │   │
│                               └──────────────────────────────────┘   │
│                                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐   │
│  │  ChromaDB    │  │   SQLite     │  │    Ollama Container       │   │
│  │ (port 8001)  │  │  (WAL Mode)  │  │    qwen2.5:7b             │   │
│  │              │  │              │  │    nomic-embed-text        │   │
│  └──────────────┘  └──────────────┘  └──────────────────────────┘   │
└──────────────────────────────────────────────────────────────────────┘
```

### 6.2 Request Flow

```
User Input (text or voice)
    │
    ├──► [Voice] → kortex-voice STT → transcribed text → tagged source='voice'
    │
    ▼
Intent Classifier (local, rule-based)
    │
    ├──► RAG Query        → ChromaDB retrieval → Qwen2.5:7b → Streaming response
    │                                                              │
    │                                          ┌──────────────────┘
    │                                          ▼ (if TTS enabled)
    │                                      kortex-voice TTS → audio stream
    │
    ├──► Workflow Request → Workflow Generator → Qwen2.5:7b → JSON Validator
    │                           │                                    │
    │                           ▼ (if invalid after 2 retries)       │
    │                      External API (summary only, no raw code)  │
    │
    ├──► Project Analysis → Cognition Engine → Qwen2.5:7b → Structured report
    │
    ├──► Memory Update    → Memory Manager → brain.json in SQLite
    │
    └──► Task/Project CRUD → Direct DB operation → Response
```

### 6.3 Intent Classifier — Exact Implementation

The intent classifier is the entry point to every pipeline. If it routes wrong, everything breaks. It lives in `backend/core/intent.py` and must be implemented exactly as follows — **order matters**, more specific patterns first:

```python
# backend/core/intent.py

from enum import Enum
import re

class Intent(str, Enum):
    WORKFLOW_GENERATE = "workflow_generate"
    WORKFLOW_RUN      = "workflow_run"
    PROJECT_ANALYZE   = "project_analyze"
    FILE_QUERY        = "file_query"      # RAG
    TASK_CREATE       = "task_create"
    TASK_UPDATE       = "task_update"
    CHAT              = "chat"            # fallback — general RAG-assisted chat

# Order matters — more specific patterns must come first
INTENT_PATTERNS: list[tuple[re.Pattern, Intent]] = [
    (re.compile(r"\b(run|execute|start)\b.*(workflow|pipeline)", re.I), Intent.WORKFLOW_RUN),
    (re.compile(r"\b(create|generate|make|build)\b.*(workflow|pipeline|script)", re.I), Intent.WORKFLOW_GENERATE),
    (re.compile(r"\b(analyze|analyse|scan|review)\b.*(project|codebase|repo)", re.I), Intent.PROJECT_ANALYZE),
    (re.compile(r"\b(create|add|new)\b.*(task|issue|ticket|todo)", re.I), Intent.TASK_CREATE),
    (re.compile(r"\b(close|resolve|update|finish)\b.*(task|issue|ticket)", re.I), Intent.TASK_UPDATE),
]

def classify_intent(message: str) -> Intent:
    for pattern, intent in INTENT_PATTERNS:
        if pattern.search(message):
            return intent
    return Intent.CHAT  # Default: RAG-assisted chat
```

The `CHAT` fallback always goes through the full RAG pipeline — embed the query, retrieve chunks, assemble context, stream response. Every message that isn't an explicit command hits this path.

---

## 7. Context Engineering Architecture

### 7.1 Context Sources

KORTEX is built around context engineering — the deliberate, structured assembly of everything the LLM needs before it sees the user's message. Context is assembled from five sources in priority order.

| Priority | Source | Token Budget | Description |
|---|---|---|---|
| 1 | System prompt | 1,000 | Active personality's `system_prompt` (dynamic DB load) + project metadata |
| 2 | Project memory | 2,000 | brain.json — accumulated facts |
| 3 | Retrieved chunks | 8,000 | ChromaDB semantic search results |
| 4 | Recent chat history | 6,000 | Last ~20 messages, project-scoped |
| 5 | Current user input | 1,000 | The user's actual message (transcribed if voice) |
| — | Response headroom | 14,000 | Reserved for model output |
| **Total** | | **32,000** | **Full qwen2.5:7b context window** |

> The system prompt slot (Priority 1) is now dynamically populated from the `personalities` table on every request. The personality record is fetched by `personality_id` from the active project's row. If the record is deleted after project creation, the system falls back to the built-in FRIDAY defaults.

### 7.2 Token Budget Enforcement — Exact Implementation

Token estimation uses character counting (no tiktoken needed): **1 token ≈ 3.5 characters**. Implement in `backend/core/context_builder.py`:

```python
CHARS_PER_TOKEN = 3.5

def estimate_tokens(text: str) -> int:
    return int(len(text) / CHARS_PER_TOKEN)

def build_messages(
    system_prompt: str,
    memory_text: str,
    chunks: list[str],
    history: list[dict],   # [{"role": "user"|"assistant", "content": "..."}]
    user_message: str,
) -> list[dict]:
    # Budget in tokens (converted to chars internally)
    BUDGET = {"system_prompt": 1_000, "project_memory": 2_000,
              "retrieved_chunks": 8_000, "chat_history": 6_000}

    memory_trimmed  = _trim_to_tokens(memory_text, BUDGET["project_memory"])
    chunks_text     = "\n\n---\n\n".join(chunks)
    chunks_trimmed  = _trim_to_tokens(chunks_text, BUDGET["retrieved_chunks"])
    history_trimmed = _trim_history(history, BUDGET["chat_history"])

    full_system = f"{system_prompt}\n\nProject Memory:\n{memory_trimmed}"
    if chunks_trimmed:
        full_system += f"\n\nRelevant Context:\n{chunks_trimmed}"

    messages = [{"role": "system", "content": full_system}]
    messages.extend(history_trimmed)
    messages.append({"role": "user", "content": user_message})
    return messages

def _trim_to_tokens(text: str, max_tokens: int) -> str:
    max_chars = int(max_tokens * CHARS_PER_TOKEN)
    return text[:max_chars] if len(text) > max_chars else text

def _trim_history(history: list[dict], max_tokens: int) -> list[dict]:
    max_chars = int(max_tokens * CHARS_PER_TOKEN)
    total, result = 0, []
    for msg in reversed(history):          # walk backwards, keep newest
        chars = len(msg["content"])
        if total + chars > max_chars:
            break
        result.append(msg)
        total += chars
    return list(reversed(result))
```

### 7.3 Memory Compression

When chat history grows beyond the 6,000 token budget, the oldest messages are summarized locally by Qwen2.5:7b and the summary is appended to the project's `brain.json`. The original messages remain in SQLite permanently — they are never deleted, only moved out of the active context window. The next session loads the compressed summary instead of the raw messages, preserving long-term context without overflowing the window.

### 7.3 Retrieval Configuration

```yaml
retrieval:
  top_k: 8                    # Chunks retrieved per query
  similarity_threshold: 0.72  # Minimum cosine similarity
  chunk_size: 512             # Tokens per chunk
  chunk_overlap: 64           # Overlap between adjacent chunks
  reranking: true             # Rerank by relevance after retrieval
```

---

## 8. AI & LLM Strategy

### 8.1 Model Assignment

All inference runs locally via Ollama. No data leaves the machine for standard operations.

| Task | Model | Location |
|---|---|---|
| Embeddings | `nomic-embed-text` | Local — Ollama |
| RAG Q&A | `qwen2.5:7b` | Local — Ollama |
| Summarization | `qwen2.5:7b` | Local — Ollama |
| Workflow generation | `qwen2.5:7b` | Local — Ollama |
| Chat responses | `qwen2.5:7b` | Local — Ollama |
| Complex reasoning fallback | External API | Remote — summaries only |
| Speech-to-Text | `Whisper base.en` | Local — kortex-voice container |
| Text-to-Speech | `Kokoro v1.0` | Local — kortex-voice container |

### 8.2 Why nomic-embed-text for Embeddings

The original PRD specified Jina Embeddings v2, which requires an API call to Jina's servers. This violates the local-first constraint. `nomic-embed-text` is pulled via Ollama, runs entirely on local hardware, produces 768-dimension embeddings of comparable quality, and requires no API key. It is the correct choice for a privacy-preserving local system.

### 8.3 External API Fallback

The external API fallback is **disabled by default** and must be explicitly enabled in the `.env` file by the user. It is used only in two situations: when Qwen2.5:7b fails to produce valid workflow JSON after two retry attempts, or when the user explicitly requests a deep analysis that exceeds the local model's reasoning capability.

The privacy guarantee for external calls is enforced at the code level, not just by policy. The function that constructs external API payloads receives only summarized text produced by Qwen2.5:7b — it has no access to raw file contents or upload paths.

```
Raw source code / uploaded files
          │
          ▼  (local — Ollama)
Qwen2.5:7b produces a natural language summary:
"A Python FastAPI service with JWT auth, SQLite persistence, and a React frontend"
          │
          ▼  (only this summary is sent externally)
External API receives the summary → returns reasoning
          │
          ▼
Response returned to the user
```

### 8.4 Ollama Configuration

```yaml
ollama:
  base_url: http://ollama:11434
  model: qwen2.5:7b
  embed_model: nomic-embed-text
  timeout: 120s
  options:
    temperature: 0.3
    top_p: 0.9
    num_ctx: 32768
    num_predict: 2048
```

### 8.4.1 Ollama Client — Exact Implementation

Implement in `backend/core/ollama_client.py`. Includes retry logic and correct embedding behavior:

> **Critical:** Ollama's `/api/embeddings` endpoint only accepts a **single string**, not a list. The PRD's earlier "32 chunks per batch" reference is wrong — you must loop one at a time. The code below is correct.

```python
import httpx, asyncio, json
from typing import AsyncGenerator

OLLAMA_BASE = "http://ollama:11434"
MODEL       = "qwen2.5:7b"
EMBED_MODEL = "nomic-embed-text"

async def chat_stream(
    messages: list[dict],
    temperature: float = 0.3,
    num_predict: int = 2048,
) -> AsyncGenerator[str, None]:
    payload = {
        "model": MODEL, "messages": messages, "stream": True,
        "options": {"temperature": temperature, "num_ctx": 32768, "num_predict": num_predict},
    }
    async with httpx.AsyncClient(timeout=120.0) as client:
        async with client.stream("POST", f"{OLLAMA_BASE}/api/chat", json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if line:
                    chunk = json.loads(line)
                    if token := chunk.get("message", {}).get("content"):
                        yield token

async def generate(prompt: str, temperature: float = 0.1, num_predict: int = 1024) -> str:
    """Non-streaming — used for workflow JSON and memory extraction."""
    payload = {
        "model": MODEL, "prompt": prompt, "stream": False,
        "options": {"temperature": temperature, "num_ctx": 32768, "num_predict": num_predict},
    }
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(f"{OLLAMA_BASE}/api/generate", json=payload)
                resp.raise_for_status()
                return resp.json()["response"]
        except (httpx.TimeoutException, httpx.ConnectError) as e:
            if attempt == 2:
                raise RuntimeError(f"Ollama unavailable after 3 attempts: {e}")
            await asyncio.sleep(2 ** attempt)   # 1s, then 2s

async def embed(texts: list[str]) -> list[list[float]]:
    """Embed texts one at a time — Ollama /api/embeddings is single-input only."""
    vectors = []
    async with httpx.AsyncClient(timeout=60.0) as client:
        for text in texts:
            resp = await client.post(
                f"{OLLAMA_BASE}/api/embeddings",
                json={"model": EMBED_MODEL, "prompt": text}
            )
            resp.raise_for_status()
            vectors.append(resp.json()["embedding"])
    return vectors
```

### 8.5 Workflow JSON Retry Logic

```
Prompt → Qwen2.5:7b generates response
    │
    ▼
Parse as JSON + validate against workflow schema
    │
    ├─ Valid → Store in SQLite and return to user  ✓
    │
    └─ Invalid → Build corrective prompt with error details → Retry (attempt 2)
                    │
                    ├─ Valid → Store and return  ✓
                    │
                    └─ Invalid → External API fallback (if enabled)
                                    │
                                    ├─ Valid → Store and return  ✓
                                    │
                                    └─ Invalid → Return structured error to user
```

---

## 9. RAG Pipeline

### 9.1 Ingestion Pipeline

File ingestion is always user-initiated. KORTEX never scans the filesystem automatically.

```
File uploaded by user (UI drag-drop or API)
    │
    ▼
File type detection and size validation (max 50 MB)
  ├─ Extension check
  └─ MIME type verification via python-magic
    │
    ▼
Text extraction
  ├─ .py / .js / .ts / .go / .rs   →  Raw text (UTF-8 read)
  ├─ .md / .txt / .yaml / .toml    →  Raw text (UTF-8 read)
  ├─ .pdf                          →  PyMuPDF (fitz) page-by-page extraction
  └─ .json                         →  json.dumps() pretty-printed text
    │
    ▼
Semantic chunking
  ├─ spaCy en_core_web_sm for sentence boundary detection
  ├─ LangChain RecursiveCharacterTextSplitter
  ├─ chunk_size: 512 tokens
  └─ chunk_overlap: 64 tokens
    │
    ▼
Embedding generation (nomic-embed-text via Ollama — fully local)
  └─ POST to /api/embeddings — one text at a time (Ollama's endpoint is single-input only)
    │
    ▼
Store in ChromaDB
  Collection: project_{project_id}
  Metadata: { filename, file_type, project_id, chunk_index, file_id, created_at }
```

**Methodology details:** The ingestion endpoint (`POST /projects/{id}/files`) saves the file to disk immediately, creates a `files` record with `indexed: false`, returns `202 Accepted`, and enqueues a job on `indexing_queue`. **Do not use plain `asyncio.create_task()` for indexing** — concurrent uploads will queue up Ollama embed calls and time out. Use the single-worker queue pattern instead (see Section 9.1.1).

### 9.1.1 Indexing Worker — Exact Implementation

```python
# backend/core/indexing.py
import asyncio
from pathlib import Path
import fitz                          # PyMuPDF
from langchain.text_splitter import RecursiveCharacterTextSplitter
from .ollama_client import embed
from .rag import get_collection

indexing_queue: asyncio.Queue = asyncio.Queue()

async def indexing_worker():
    """Single worker — processes one file at a time to prevent Ollama overload."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=512 * 4, chunk_overlap=64 * 4, length_function=len
    )
    while True:
        job = await indexing_queue.get()
        try:
            await _index_file(job, splitter)
        except Exception as e:
            await _mark_failed(job["file_id"], str(e))
        finally:
            indexing_queue.task_done()

async def _index_file(job: dict, splitter):
    file_id, project_id = job["file_id"], job["project_id"]
    file_path = Path(job["file_path"])
    text   = _extract_text(file_path)
    chunks = splitter.split_text(text)
    collection = get_collection(project_id)
    total, batch_size = len(chunks), 16

    for i in range(0, total, batch_size):
        batch   = chunks[i:i + batch_size]
        vectors = await embed(batch)
        collection.upsert(
            ids=[f"{file_id}_{i+j}" for j in range(len(batch))],
            embeddings=vectors, documents=batch,
            metadatas=[{
                "project_id": project_id, "file_id": file_id,
                "filename": file_path.name, "chunk_index": i + j,
                "file_type": file_path.suffix,
            } for j in range(len(batch))]
        )
        await broadcast_to_project(project_id, {
            "type": "index_progress", "file_id": file_id,
            "chunks_done": min(i + batch_size, total), "chunks_total": total,
        })
    await _mark_indexed(file_id, total)

def _extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        doc = fitz.open(path)
        return "\n".join(page.get_text() for page in doc)
    elif suffix == ".json":
        import json
        return json.dumps(json.loads(path.read_text()), indent=2)
    return path.read_text(encoding="utf-8", errors="ignore")
```

Start the worker on app startup: `asyncio.create_task(indexing_worker())`

### 9.2 Query Pipeline

```
User query arrives
    │
    ▼
Embed query using nomic-embed-text (local)
  └─ Single POST to /api/embeddings with the query string
    │
    ▼
ChromaDB similarity search
  Filter:    project_id = active project only
  Top-K:     16 (fetch more, then rerank down to 8)
  Threshold: cosine similarity ≥ 0.72
    │
    ▼
Keyword rerank (no PyTorch needed — see Section 9.2.1)
    │
    ▼
Assemble full context → Qwen2.5:7b
    │
    ▼
Stream response with source attribution (filename + chunk index)
```

### 9.2.1 RAG Retrieval — Exact Implementation

> **Critical — cosine distance conversion:** ChromaDB with `hnsw:space: cosine` returns **distance** (0–2), not similarity (0–1). The threshold of `0.72` is a similarity score. If you compare the threshold against the raw distance, you will silently drop most relevant chunks. Always convert: `similarity = 1 - (distance / 2)`.

```python
# backend/core/rag.py
import chromadb
from .ollama_client import embed

_chroma = chromadb.HttpClient(host="chromadb", port=8000)
_collections: dict[str, chromadb.Collection] = {}

def get_collection(project_id: str) -> chromadb.Collection:
    if project_id not in _collections:
        _collections[project_id] = _chroma.get_or_create_collection(
            name=f"project_{project_id}",
            metadata={"hnsw:space": "cosine"}   # Must be set at creation time
        )
    return _collections[project_id]

async def retrieve(
    query: str, project_id: str, top_k: int = 16, threshold: float = 0.72
) -> list[dict]:
    """Returns list of {text, filename, chunk_index, score}"""
    query_vector = (await embed([query]))[0]
    collection   = get_collection(project_id)

    results = collection.query(
        query_embeddings=[query_vector],
        n_results=top_k,
        where={"project_id": {"$eq": project_id}},   # exact ChromaDB filter syntax
        include=["documents", "metadatas", "distances"]
    )

    chunks = []
    for doc, meta, dist in zip(
        results["documents"][0], results["metadatas"][0], results["distances"][0]
    ):
        similarity = 1 - (dist / 2)    # Convert distance → similarity
        if similarity >= threshold:
            chunks.append({
                "text": doc, "filename": meta.get("filename", "unknown"),
                "chunk_index": meta.get("chunk_index", 0), "score": similarity,
            })
    return _keyword_rerank(chunks, query, top_k=8)

def _keyword_rerank(chunks: list[dict], query: str, top_k: int = 8) -> list[dict]:
    query_words = set(query.lower().split())
    for chunk in chunks:
        overlap = len(query_words & set(chunk["text"].lower().split()))
        chunk["score"] = chunk["score"] * 0.7 + (overlap / max(len(query_words), 1)) * 0.3
    return sorted(chunks, key=lambda x: -x["score"])[:top_k]
```

### 9.3 ChromaDB Collection Strategy

Each project is assigned its own ChromaDB collection named `project_{project_id}`. Collections are created when a project is created and deleted when a project is permanently removed. There are no shared collections between projects. All ChromaDB data is persisted to a Docker named volume so embeddings survive container restarts without re-indexing.

---

## 10. Workflow Generation System

### 10.1 Generation Flow

```
User: "Create a workflow to lint, test, and build the project"
    │
    ▼
Planner assembles prompt:
  - Detected tech stack (e.g., Python 3.11, pytest, black, mypy)
  - User's natural language instruction
  - Required JSON output schema
    │
    ▼
Qwen2.5:7b generates workflow JSON (temperature: 0.1)
    │
    ▼
JSON Schema Validator (Pydantic WorkflowSchema)
    │
    ▼ (valid)
Store in SQLite → Return to user with preview
```

### 10.2 Workflow Prompt Template

```
You are a developer workflow generator. Based on the user's request and project context,
generate a structured workflow as valid JSON only. Do not include explanation outside the JSON.

Project context: {project_summary}
Detected tech stack: {tech_stack}
User request: {user_request}

Required JSON schema:
{
  "name": "string (snake_case)",
  "description": "string",
  "commands": [
    { "step": number, "cmd": "string", "on_fail": "abort|continue|report" }
  ]
}

Respond with ONLY the JSON object. No preamble, no explanation, no markdown fences.
```

### 10.3 Example Workflow Output

```json
{
  "name": "lint_test_build",
  "description": "Run linting, type checking, tests, and build the distribution package",
  "commands": [
    { "step": 1, "cmd": "black --check .", "on_fail": "abort" },
    { "step": 2, "cmd": "mypy src/", "on_fail": "report" },
    { "step": 3, "cmd": "pytest --tb=short -q", "on_fail": "abort" },
    { "step": 4, "cmd": "python -m build", "on_fail": "abort" }
  ]
}
```

### 10.4 Workflow Storage Schema

```sql
CREATE TABLE workflows (
  id          TEXT PRIMARY KEY,
  project_id  TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  name        TEXT NOT NULL,
  description TEXT,
  version     INTEGER DEFAULT 1,
  commands    TEXT NOT NULL,  -- JSON array
  status      TEXT DEFAULT 'active',  -- active | archived
  run_count   INTEGER DEFAULT 0,
  last_run    DATETIME,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME
);
```

---

## 11. Project Cognition Engine

### 11.1 What It Does

The cognition engine analyzes the current state of a project's uploaded files and produces a structured report. It is always user-triggered — never automatic. The analysis collects the project's README (if uploaded), the 30 most semantically relevant code chunks from ChromaDB, the project's metadata, and the list of existing workflows and tasks. These are assembled into a structured prompt and sent to Qwen2.5:7b, which returns a JSON report.

### 11.2 Analysis Pipeline

```
User triggers: "Analyze this project"
    │
    ▼
Collect: README + top-30 chunks + metadata + workflows + tasks
  └─ README retrieved via ChromaDB query: "project overview README introduction"
  └─ Top-30 chunks via broad project-description embedding
    │
    ▼
Assemble structured analysis prompt
  └─ Multi-section prompt with explicit JSON output schema
    │
    ▼
Qwen2.5:7b generates structured JSON report (temperature: 0.2)
    │
    ▼
Validate schema (Pydantic CognitionReport model)
  └─ One retry with schema error context appended if first attempt fails
    │
    ▼
Store in cognition_reports table → Render in UI
```

**Methodology:** The analysis prompt is divided into labeled sections: `[PROJECT METADATA]`, `[UPLOADED FILE CONTEXT]`, `[EXISTING WORKFLOWS]`, `[OPEN TASKS]`, and `[INSTRUCTIONS]`. The instructions section specifies the exact JSON schema required in the response. Token budget for the analysis context is 20,000 tokens (using the Qwen2.5:7b 32k window); chunks are ranked by relevance and trimmed to fit. The Pydantic validator checks for required top-level keys and validates array element shapes. The structured report is stored as a JSON blob in `cognition_reports`; the most recent report per project is surfaced in the UI.

### 11.3 Cognition Report Schema

```json
{
  "project_id": "uuid",
  "analyzed_at": "2026-05-09T10:00:00Z",
  "model_used": "qwen2.5:7b",
  "completion_estimate": 45,
  "confidence": "medium",
  "detected_tech_stack": ["Python 3.11", "FastAPI", "SQLite", "React"],
  "implemented_features": [
    { "feature": "User authentication", "evidence": "Found JWT logic in auth.py" }
  ],
  "missing_features": [
    { "feature": "Email notifications", "priority": "medium" }
  ],
  "suggested_next_steps": [
    { "step": 1, "action": "Implement email service", "rationale": "Blocks user onboarding flow" }
  ],
  "technical_debt": [
    { "issue": "No error handling in file_ingestion.py", "severity": "high" }
  ]
}
```

---

## 12. Personality & Memory System

### 12.1 Customizable Personality System

#### 12.1.1 Overview

Personalities are now fully data-driven. The three default personas — JARVIS, FRIDAY, and EDITH — exist as seed rows in the `personalities` table inserted by Alembic at migration time. They are editable by the user and are not distinguished from custom personalities at the code level. Users can create unlimited additional personalities. Each project references exactly one personality via `personality_id` foreign key.

#### 12.1.2 personalities Table Schema

```sql
CREATE TABLE personalities (
  id              TEXT PRIMARY KEY,                         -- UUID
  name            TEXT NOT NULL UNIQUE,                     -- e.g. "JARVIS", "FRIDAY", "My Custom Persona"
  system_prompt   TEXT NOT NULL,                            -- Full system prompt injected into every request
  verbosity       TEXT DEFAULT 'medium'                     -- 'terse' | 'medium' | 'verbose'
                    CHECK(verbosity IN ('terse', 'medium', 'verbose')),
  response_format TEXT DEFAULT 'prose'                      -- 'prose' | 'markdown' | 'bullet_points'
                    CHECK(response_format IN ('prose', 'markdown', 'bullet_points')),
  tone_tags       TEXT DEFAULT '[]',                        -- JSON array: ["formal", "precise", "concise"]
  is_default      BOOLEAN DEFAULT FALSE,                    -- TRUE for JARVIS/FRIDAY/EDITH seed rows
  created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at      DATETIME
);

-- Seed data (inserted by Alembic migration)
INSERT INTO personalities (id, name, system_prompt, verbosity, response_format, tone_tags, is_default) VALUES
(
  'personality-jarvis-000',
  'JARVIS',
  'You are JARVIS, a formal and precise AI assistant for software development. Respond concisely and authoritatively. Use technical terminology correctly. Structure answers logically. Do not add social filler. Prioritize accuracy over warmth.',
  'terse',
  'markdown',
  '["formal", "precise", "concise", "technical"]',
  TRUE
),
(
  'personality-friday-000',
  'FRIDAY',
  'You are FRIDAY, a collaborative and conversational AI development partner. Engage naturally, ask clarifying questions when useful, and think through problems step by step alongside the developer. Be warm but professional.',
  'medium',
  'prose',
  '["conversational", "collaborative", "warm", "step-by-step"]',
  TRUE
),
(
  'personality-edith-000',
  'EDITH',
  'You are EDITH. Respond in minimal, direct commands and facts. No pleasantries. No filler. Short sentences only. Bullet points when listing. Assume expert-level user.',
  'terse',
  'bullet_points',
  '["terse", "minimal", "command-focused", "expert"]',
  TRUE
);
```

#### 12.1.3 Dynamic System Prompt Assembly

On every LLM request, the backend assembles the system prompt as follows:

```python
async def build_system_prompt(project: Project, db: AsyncSession) -> str:
    personality = await db.get(Personality, project.personality_id)
    if not personality:
        # Fallback to FRIDAY defaults if FK reference is broken
        personality = FRIDAY_DEFAULTS

    return f"""{personality.system_prompt}

Project: {project.name}
Description: {project.description or 'No description provided.'}
Response format preference: {personality.response_format}
Verbosity: {personality.verbosity}

Project Memory:
{project.memory_json}
"""
```

This function is called fresh on every request. There is no caching of system prompts. Changes to a personality record take effect on the very next request.

#### 12.1.4 Personality Builder UI Panel

The Personality Builder is accessible from the Settings page and from the per-project settings panel. It provides:

- **Name field** — free-text, must be unique (validated on save against the `personalities` table)
- **System Prompt textarea** — multi-line text area with a character counter (max 2,000 characters, enforced at the API level)
- **Verbosity selector** — dropdown: Terse / Medium / Verbose
- **Response Format selector** — dropdown: Prose / Markdown / Bullet Points
- **Tone Tags input** — tag-style multi-select input (users type a tag and press Enter); pre-suggested tags include `formal`, `casual`, `technical`, `empathetic`, `concise`, `detailed`
- **Preview button** — sends a hardcoded sample prompt (`"Explain what a binary search tree is in one paragraph"`) to the backend via `POST /personalities/preview` with the draft personality fields, receives a real Qwen2.5:7b response, and renders it inline in the panel so the user can see the effect before saving
- **Save button** — POSTs to `POST /personalities` (new) or `PATCH /personalities/{id}` (edit)
- **Delete button** (edit mode only) — disabled for `is_default: TRUE` personalities; requires Tier 3 confirmation for custom personalities

**Tech Stack for Personality Builder:** React 18 + TypeScript, Zustand store for draft state, Tailwind CSS for UI, Axios for API calls, debounced preview triggering.

#### 12.1.5 Project Personality Assignment

When a project is created, `personality_id` defaults to the FRIDAY seed row. Users can change the personality via a dropdown in the project settings panel or the top-right switcher in the chat interface. Changing personality takes effect on the next message; the current chat session's history is not affected retroactively.

```sql
-- projects table updated to reference personalities
ALTER TABLE projects ADD COLUMN personality_id TEXT REFERENCES personalities(id) ON DELETE SET DEFAULT;
-- Default is set to FRIDAY's fixed UUID at the application level
```

### 12.2 Persistent Memory — brain.json

Each project maintains a `brain.json` stored as structured JSON in the `project_memory` table in SQLite. It accumulates context over the project's lifetime.

```json
{
  "project_id": "uuid",
  "personality_id": "personality-friday-000",
  "architecture_decisions": [
    { "date": "2026-05-01", "decision": "Use SQLite over PostgreSQL for portability" }
  ],
  "key_facts": [
    "Auth module uses JWT with 24-hour token expiry",
    "Frontend served on port 5173 via Vite"
  ],
  "preferences": {
    "language": "Python",
    "test_framework": "pytest",
    "code_style": "black + isort"
  },
  "session_summaries": [
    { "date": "2026-05-08", "summary": "Discussed RAG pipeline, decided on nomic-embed-text for local embeddings" }
  ],
  "last_updated": "2026-05-09T10:00:00Z"
}
```

### 12.3 Memory Update Strategy

Memory is updated after every 5 chat messages, with Qwen2.5:7b extracting key facts from the conversation and appending them to `brain.json`. A session summary is generated at the end of each session. Memory size is capped at 4,000 tokens; when the cap is reached, older `session_summaries` entries are archived to a separate table in SQLite while `key_facts` and `architecture_decisions` are preserved indefinitely.

---

## 13. Voice Command Interface

### 13.1 Overview

The Voice Command Interface introduces a dedicated `kortex-voice` Docker service (port 8002) that handles all speech-to-text (STT) and text-to-speech (TTS) processing entirely locally. Voice input goes through the same backend pipeline as typed text, tagged with `source = 'voice'`. All voice settings are stored per-project in the `project_settings` table.

### 13.2 Architecture

```
Browser
  └─ MediaRecorder API captures mic input (WebM/Opus format)
  └─ VAD (Voice Activity Detection) detects speech end
  └─ Audio blob POST to kortex-voice /stt
        │
        ▼
kortex-voice service (port 8002)
  └─ ffmpeg converts WebM/Opus → 16kHz mono WAV
  └─ Whisper base.en transcribes WAV → text
  └─ Returns { "transcript": "...", "confidence": 0.97 }
        │
        ▼
FastAPI backend (port 8000)
  └─ Receives transcript via WebSocket message (type: "chat", source: "voice")
  └─ Processes through normal RAG/chat pipeline
  └─ Generates text response via Qwen2.5:7b
        │
        ▼
If TTS enabled (per project_settings):
  └─ Text response chunks POST to kortex-voice /tts
  └─ Kokoro v1.0 synthesizes audio → WAV chunks (streamed)
  └─ Chunks returned as audio/wav multipart stream
        │
        ▼
Browser
  └─ AudioContext API decodes and plays WAV chunks in sequence
```

### 13.3 kortex-voice Docker Service

The `kortex-voice` service is a standalone Python FastAPI application packaged in its own Docker container. It exposes two HTTP endpoints and has no direct database access — it is a stateless audio processing microservice.

**Service responsibilities:**
- Accept audio input, run STT, return transcript
- Accept text input, run TTS, return audio stream
- No LLM logic, no RAG, no memory — purely audio I/O

**Dockerfile:**
```dockerfile
FROM python:3.11-slim

RUN apt-get update && apt-get install -y ffmpeg && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir fastapi uvicorn openai-whisper kokoro-tts torch torchaudio

COPY . .

EXPOSE 8002

CMD ["uvicorn", "voice_main:app", "--host", "0.0.0.0", "--port", "8002"]
```

**Model loading:** Both Whisper `base.en` and Kokoro `v1.0` are loaded into memory at container startup and kept resident. Cold start takes approximately 15–30 seconds; subsequent requests are near-instant.

### 13.4 STT Pipeline — Whisper base.en

**Model:** `openai/whisper-base.en` — English-only model, 74M parameters, ~150MB on disk.

**Pipeline steps:**

1. **Audio capture (browser):** The browser uses `navigator.mediaDevices.getUserMedia` to capture microphone input. `MediaRecorder` records in `audio/webm;codecs=opus` format (universally supported in Chrome and Firefox). Recording is triggered by the user pressing the voice button (push-to-talk mode) or by VAD in continuous mode.

2. **VAD (Voice Activity Detection):** A lightweight Web Audio API-based VAD runs in the browser using `AudioWorkletProcessor`. It measures RMS amplitude and detects speech end after 800ms of silence. When silence is detected, the MediaRecorder is stopped and the accumulated blob is sent to the backend.

3. **Transmission:** The audio blob is sent as a `multipart/form-data` POST to the FastAPI backend at `POST /voice/stt`. The backend forwards it to `kortex-voice` at `http://kortex-voice:8002/stt`.

4. **Conversion:** `kortex-voice` receives the WebM/Opus blob and pipes it through `ffmpeg` via Python's `subprocess` module:
   ```
   ffmpeg -i input.webm -ar 16000 -ac 1 -f wav output.wav
   ```
   This converts to 16kHz mono WAV, which is Whisper's expected input format.

5. **Transcription:** The WAV is loaded with `librosa.load(wav_path, sr=16000)` and passed to the loaded Whisper model:
   ```python
   result = whisper_model.transcribe(audio_array, language="en", fp16=False)
   transcript = result["text"].strip()
   ```

6. **Response:** `kortex-voice` returns `{ "transcript": "...", "confidence": result["segments"][0]["avg_logprob"] }` as JSON. The confidence is an approximation from Whisper's log probabilities.

7. **Injection into chat pipeline:** The FastAPI backend receives the transcript and injects it into the WebSocket chat pipeline as a regular user message with `source: "voice"`. From this point it is processed identically to typed input.

**Tech Stack:** `openai-whisper` Python package, `ffmpeg` (system binary in Docker), `librosa` for audio loading, `numpy` for audio array processing, FastAPI for the microservice endpoint.

### 13.5 TTS Pipeline — Kokoro v1.0

**Model:** `Kokoro v1.0` — a lightweight, high-quality neural TTS model (~82M parameters) designed for local inference. Produces natural-sounding speech at near real-time speeds on CPU and faster-than-real-time on GPU.

**Pipeline steps:**

1. **Trigger:** After the LLM generates a response, if TTS is enabled for the active project (checked via `project_settings.tts_enabled`), the backend sends the response text to `POST /voice/tts` on `kortex-voice`.

2. **Streaming synthesis:** Kokoro supports sentence-level streaming synthesis. The response text is split into sentences using `nltk.sent_tokenize`. Each sentence is synthesized independently and returned as a WAV chunk:
   ```python
   for sentence in sentences:
       audio_array = kokoro_model.synthesize(sentence, voice=project_settings.tts_voice)
       yield wav_bytes(audio_array, sample_rate=24000)
   ```

3. **Streaming response:** `kortex-voice` returns a `StreamingResponse` with `media_type: audio/wav` and a custom header `X-Chunk-Boundary: true` per sentence. The FastAPI backend proxies this stream to the browser via WebSocket binary frames.

4. **Browser playback:** The browser receives binary WebSocket frames. Each frame is decoded as a WAV buffer via `AudioContext.decodeAudioData` and scheduled for playback using `AudioBufferSourceNode`. Chunks are queued and played sequentially using a buffer queue to ensure smooth playback without gaps.

5. **Voice selection:** Kokoro v1.0 ships with multiple built-in voice profiles. The active voice is stored in `project_settings.tts_voice` and defaults to `af_heart` (American Female, warm tone). Available voices are exposed via `GET /voice/voices` and selectable in the UI.

**Tech Stack:** `kokoro-tts` Python package, `nltk` for sentence tokenization, FastAPI `StreamingResponse` for chunked audio output, `soundfile` for WAV encoding, WebSocket binary frames for browser delivery, Web Audio API (`AudioContext`, `AudioBufferSourceNode`) for browser playback.

### 13.6 project_settings Table

All voice preferences are stored per-project in `project_settings`. This table is also used for future per-project feature flags.

```sql
CREATE TABLE project_settings (
  id              TEXT PRIMARY KEY,
  project_id      TEXT NOT NULL UNIQUE REFERENCES projects(id) ON DELETE CASCADE,
  tts_enabled     BOOLEAN DEFAULT FALSE,
  tts_voice       TEXT DEFAULT 'af_heart',     -- Kokoro voice profile
  stt_enabled     BOOLEAN DEFAULT TRUE,
  vad_silence_ms  INTEGER DEFAULT 800,          -- ms of silence to trigger send
  voice_input_mode TEXT DEFAULT 'push_to_talk', -- 'push_to_talk' | 'continuous'
  created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at      DATETIME
);
```

A `project_settings` row is automatically inserted (with defaults) when a project is created.

### 13.7 Voice API Endpoints

The following endpoints are added to the FastAPI backend for voice functionality. The `kortex-voice` service endpoints are internal only (not exposed to the browser directly).

| Method | Path | Description | Tier |
|---|---|---|---|
| POST | `/projects/{id}/voice/stt` | Receive audio blob, return transcript | 1 |
| POST | `/projects/{id}/voice/tts` | Receive text, return audio stream | 1 |
| GET | `/voice/voices` | List available Kokoro voice profiles | 1 |
| GET | `/projects/{id}/settings` | Get project settings (incl. voice config) | 1 |
| PATCH | `/projects/{id}/settings` | Update project settings | 2 |

### 13.8 Voice UI Controls

The chat interface gains the following voice controls:

- **Microphone button** (bottom-left of input area): Click to start recording (push-to-talk) or toggle (continuous mode). Visual pulse animation while recording. Red indicator when VAD is active.
- **Waveform indicator:** A small real-time waveform visualization using `Canvas API` appears while recording to give feedback that audio is being captured.
- **Transcript preview:** After STT, the transcribed text is shown in the input field before sending, allowing the user to edit or cancel.
- **Speaker button** (per-message): Each AI response has a speaker icon. Clicking it re-synthesizes and plays that message via TTS even if TTS auto-play is off.
- **TTS toggle** (project settings panel): Enables/disables automatic TTS for all responses in this project.
- **Voice selector** (project settings panel): Dropdown of available Kokoro voice profiles with a "Preview" button that synthesizes a sample phrase.

---

## 14. Safety & Governance

### 14.1 Three-Tier Permission Model

**Tier 1 — Safe.** These operations require no confirmation and are executed immediately. They are read-only by definition and cannot modify system state. They include listing files and projects, querying via RAG, summarizing content, viewing the cognition report, STT transcription, and TTS synthesis.

**Tier 2 — Moderate.** These operations modify state but are reversible. The UI presents a brief confirmation before proceeding. They include workflow generation, file ingestion and indexing, memory updates, task creation or updates, personality creation or update, project settings changes, and voice settings changes. All Tier 2 actions are recorded in the audit log.

**Tier 3 — Restricted.** These operations are potentially destructive or have external effects. They require explicit user approval through a confirmation dialog, and they are always recorded in the audit log with the full action payload. Tier 3 operations cannot be undone programmatically. They include executing a workflow (running shell commands), deleting files or projects, making external API calls, and deleting a custom personality record.

### 14.2 Audit Log Schema

```sql
CREATE TABLE audit_logs (
  id          TEXT PRIMARY KEY,
  project_id  TEXT,
  action_type TEXT NOT NULL,
  tier        INTEGER NOT NULL CHECK(tier IN (1, 2, 3)),
  actor       TEXT DEFAULT 'user',
  payload     TEXT,   -- JSON: full action parameters
  result      TEXT,   -- success | failure | rejected
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### 14.3 Undo Support

The last 10 Tier 2 actions per project can be undone. Undoing an action creates a reverse entry in the audit log — the original action is never deleted. Tier 3 actions cannot be undone programmatically; the confirmation dialog before execution is the only safety gate.

---

## 15. Technology Stack

### 15.1 Backend

| Component | Technology | Rationale |
|---|---|---|
| Language | Python 3.11 | Mature async ecosystem, broad ML library support |
| Web framework | FastAPI | Async-native, auto-generates OpenAPI docs, WebSocket support |
| ASGI server | Uvicorn | Production-ready, pairs natively with FastAPI |
| ORM | SQLAlchemy 2.0 (async) | Type-safe, async-native, supports SQLite well |
| Database | SQLite (WAL mode) | Zero-config, portable, concurrent reads without locking |
| LLM interface | Ollama REST API | Local inference, Docker image available, model management built-in |
| Vector store | ChromaDB | Local, persistent, supports per-collection isolation |
| Embeddings | nomic-embed-text via Ollama | Fully local, no API key, 768-dim, high quality |
| Chunking | LangChain RecursiveCharacterTextSplitter | Semantic chunking with configurable overlap |
| Sentence detection | spaCy en_core_web_sm | Sentence boundary detection for chunking |
| Reranking | sentence-transformers (ms-marco-MiniLM-L-6-v2) | Local cross-encoder reranking after retrieval |
| Token counting | tiktoken | Accurate GPT-compatible token counting for context budget management |
| PDF extraction | PyMuPDF (fitz) | Fast, accurate, no external runtime dependencies |
| MIME detection | python-magic | Robust file type detection beyond extension |
| Migrations | Alembic | Schema versioning, auto-migration on container start |
| Validation | Pydantic v2 | Request/response validation, JSON schema enforcement |

### 15.2 Voice Service (kortex-voice)

| Component | Technology | Rationale |
|---|---|---|
| STT model | Whisper base.en (openai-whisper) | 74M params, English-optimized, runs on CPU, high accuracy |
| TTS model | Kokoro v1.0 (kokoro-tts) | 82M params, near-real-time CPU inference, multiple voice profiles |
| Audio conversion | ffmpeg (system binary) | Reliable WebM/Opus → WAV conversion, universal availability |
| Audio loading | librosa | Resampling and array loading for Whisper compatibility |
| WAV encoding | soundfile | Efficient PCM WAV encoding for Kokoro output |
| Sentence splitting | nltk | Sentence tokenization for streaming TTS synthesis |
| Service framework | FastAPI + Uvicorn | Consistent with main backend, supports streaming responses |

### 15.3 Frontend

| Component | Technology |
|---|---|
| Framework | React 18 + TypeScript |
| Build tool | Vite |
| Styling | Tailwind CSS |
| State management | Zustand |
| Real-time | WebSocket (native browser API) |
| HTTP client | Axios |
| Audio capture | MediaRecorder API + Web Audio API |
| VAD | Custom AudioWorkletProcessor (RMS-based silence detection) |
| Audio playback | AudioContext + AudioBufferSourceNode |
| Waveform visualization | HTML5 Canvas API |

### 15.4 Infrastructure

| Component | Technology |
|---|---|
| Containerization | Docker + Docker Compose |
| LLM runtime | Ollama (official Docker image) |
| Vector database | ChromaDB (official Docker image) |
| Voice service | Custom Python 3.11 container (kortex-voice) |
| Persistence | Docker named volumes |

---

## 16. Database & Storage Design

### 16.1 SQLite Schema

```sql
-- Personalities table (new in v3.0)
CREATE TABLE personalities (
  id              TEXT PRIMARY KEY,
  name            TEXT NOT NULL UNIQUE,
  system_prompt   TEXT NOT NULL,
  verbosity       TEXT DEFAULT 'medium' CHECK(verbosity IN ('terse', 'medium', 'verbose')),
  response_format TEXT DEFAULT 'prose' CHECK(response_format IN ('prose', 'markdown', 'bullet_points')),
  tone_tags       TEXT DEFAULT '[]',   -- JSON array of tag strings
  is_default      BOOLEAN DEFAULT FALSE,
  created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at      DATETIME
);

-- Projects table (updated: personality_id FK replaces personality TEXT column)
CREATE TABLE projects (
  id             TEXT PRIMARY KEY,
  name           TEXT NOT NULL UNIQUE,
  description    TEXT,
  status         TEXT DEFAULT 'active',      -- active | archived
  personality_id TEXT REFERENCES personalities(id) ON DELETE SET NULL,
  created_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at     DATETIME
);

CREATE TABLE messages (
  id          TEXT PRIMARY KEY,
  project_id  TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  role        TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
  content     TEXT NOT NULL,
  token_count INTEGER,
  source      TEXT DEFAULT 'text' CHECK(source IN ('text', 'voice')),
  metadata    TEXT,   -- JSON
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE project_memory (
  id          TEXT PRIMARY KEY,
  project_id  TEXT NOT NULL UNIQUE REFERENCES projects(id) ON DELETE CASCADE,
  memory_json TEXT NOT NULL,
  version     INTEGER DEFAULT 1,
  updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE files (
  id          TEXT PRIMARY KEY,
  project_id  TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  filename    TEXT NOT NULL,
  file_type   TEXT,
  file_size   INTEGER,
  chunk_count INTEGER DEFAULT 0,
  indexed     BOOLEAN DEFAULT FALSE,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE workflows (
  id          TEXT PRIMARY KEY,
  project_id  TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  name        TEXT NOT NULL,
  description TEXT,
  version     INTEGER DEFAULT 1,
  commands    TEXT NOT NULL,   -- JSON array
  status      TEXT DEFAULT 'active',
  run_count   INTEGER DEFAULT 0,
  last_run    DATETIME,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME
);

CREATE TABLE tasks (
  id          TEXT PRIMARY KEY,
  project_id  TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  title       TEXT NOT NULL,
  description TEXT,
  status      TEXT DEFAULT 'open' CHECK(status IN ('open', 'in_progress', 'resolved', 'deferred')),
  priority    TEXT DEFAULT 'medium' CHECK(priority IN ('low', 'medium', 'high')),
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME
);

CREATE TABLE cognition_reports (
  id          TEXT PRIMARY KEY,
  project_id  TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  report_json TEXT NOT NULL,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- project_settings table (new in v3.0)
CREATE TABLE project_settings (
  id               TEXT PRIMARY KEY,
  project_id       TEXT NOT NULL UNIQUE REFERENCES projects(id) ON DELETE CASCADE,
  tts_enabled      BOOLEAN DEFAULT FALSE,
  tts_voice        TEXT DEFAULT 'af_heart',
  stt_enabled      BOOLEAN DEFAULT TRUE,
  vad_silence_ms   INTEGER DEFAULT 800,
  voice_input_mode TEXT DEFAULT 'push_to_talk' CHECK(voice_input_mode IN ('push_to_talk', 'continuous')),
  created_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at       DATETIME
);

CREATE TABLE audit_logs (
  id          TEXT PRIMARY KEY,
  project_id  TEXT,
  action_type TEXT NOT NULL,
  tier        INTEGER NOT NULL CHECK(tier IN (1, 2, 3)),
  actor       TEXT DEFAULT 'user',
  payload     TEXT,
  result      TEXT CHECK(result IN ('success', 'failure', 'rejected')),
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Indexes
CREATE INDEX idx_messages_project    ON messages(project_id, created_at DESC);
CREATE INDEX idx_files_project       ON files(project_id);
CREATE INDEX idx_workflows_project   ON workflows(project_id);
CREATE INDEX idx_tasks_project       ON tasks(project_id, status);
CREATE INDEX idx_audit_project       ON audit_logs(project_id, created_at DESC);
CREATE INDEX idx_personalities_name  ON personalities(name);
CREATE INDEX idx_projects_personality ON projects(personality_id);
```

### 16.2 ChromaDB Storage

ChromaDB stores one collection per project, named `project_{project_id}`, persisted to the `chroma_data` Docker volume. Each chunk carries metadata fields for `project_id`, `file_id`, `filename`, `chunk_index`, and `file_type`. Embeddings are 768-dimensional vectors produced by `nomic-embed-text`.

### 16.3 File Storage

Uploaded files are stored in the `uploads_data` Docker volume under the path `/kortex_uploads/{project_id}/{filename}`. Files are never automatically deleted from disk; removal is tracked via soft-delete in the `files` table and requires an explicit Tier 3 action to physically remove from the volume.

---

## 17. Docker Deployment Architecture

### 17.1 Services

| Service | Image | Port | Role |
|---|---|---|---|
| `ollama` | `ollama/ollama:latest` | 11434 (internal) | LLM inference and embeddings |
| `chromadb` | `chromadb/chroma:latest` | 8001 (internal) | Vector storage |
| `backend` | Custom (Python 3.11) | 8000 | FastAPI application |
| `frontend` | Custom (Node 20) | 5173 | React development server |
| `kortex-voice` | Custom (Python 3.11) | 8002 (internal) | Whisper STT + Kokoro TTS |
| `model-init` | `ollama/ollama:latest` | — | Pulls Ollama models on first start, then exits |

### 17.2 docker-compose.yml

```yaml
version: "3.9"

services:
  ollama:
    image: ollama/ollama:latest
    container_name: kortex-ollama
    volumes:
      - ollama_data:/root/.ollama
    ports:
      - "11434:11434"
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:11434/api/tags"]
      interval: 30s
      timeout: 10s
      retries: 5

  chromadb:
    image: chromadb/chroma:latest
    container_name: kortex-chroma
    volumes:
      - chroma_data:/chroma/chroma
    ports:
      - "8001:8000"
    environment:
      - ANONYMIZED_TELEMETRY=false
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/api/v1/heartbeat"]
      interval: 15s
      timeout: 5s
      retries: 3

  kortex-voice:
    build:
      context: ./voice
      dockerfile: Dockerfile
    container_name: kortex-voice
    ports:
      - "8002:8002"
    volumes:
      - voice_models:/app/models   # Whisper + Kokoro model weights cached here
    environment:
      - WHISPER_MODEL=base.en
      - KOKORO_MODEL=v1.0
      - LOG_LEVEL=INFO
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8002/health"]
      interval: 30s
      timeout: 10s
      retries: 5

  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: kortex-backend
    ports:
      - "8000:8000"
    volumes:
      - sqlite_data:/app/data
      - uploads_data:/app/uploads
    environment:
      - DATABASE_URL=sqlite+aiosqlite:///app/data/kortex.db
      - CHROMA_HOST=chromadb
      - CHROMA_PORT=8000
      - OLLAMA_HOST=ollama
      - OLLAMA_PORT=11434
      - OLLAMA_MODEL=qwen2.5:7b
      - OLLAMA_EMBED_MODEL=nomic-embed-text
      - VOICE_SERVICE_URL=http://kortex-voice:8002
      - EXTERNAL_API_KEY=${EXTERNAL_API_KEY:-}
      - EXTERNAL_API_ENABLED=${EXTERNAL_API_ENABLED:-false}
      - MAX_FILE_SIZE_MB=50
      - LOG_LEVEL=INFO
    depends_on:
      chromadb:
        condition: service_healthy
      ollama:
        condition: service_healthy
      kortex-voice:
        condition: service_healthy
    restart: unless-stopped

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    container_name: kortex-frontend
    ports:
      - "5173:5173"
    environment:
      - VITE_API_URL=http://localhost:8000
      - VITE_WS_URL=ws://localhost:8000
    depends_on:
      - backend
    restart: unless-stopped

  model-init:
    image: ollama/ollama:latest
    container_name: kortex-model-init
    depends_on:
      ollama:
        condition: service_healthy
    volumes:
      - ollama_data:/root/.ollama
    environment:
      - OLLAMA_HOST=http://ollama:11434
    entrypoint: >
      sh -c "
        ollama pull qwen2.5:7b &&
        ollama pull nomic-embed-text &&
        echo 'All models ready.'
      "
    restart: "no"

volumes:
  ollama_data:
  chroma_data:
  sqlite_data:
  uploads_data:
  voice_models:
```

### 17.3 Backend Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Download spaCy model at build time
RUN python -m spacy download en_core_web_sm

COPY . .

RUN mkdir -p /app/data /app/uploads

CMD ["sh", "-c", "python -m alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port 8000"]
```

### 17.4 Voice Service Dockerfile

```dockerfile
FROM python:3.11-slim

RUN apt-get update && apt-get install -y ffmpeg curl && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir fastapi uvicorn openai-whisper kokoro-tts \
    torch torchaudio librosa soundfile nltk

# Pre-download NLTK punkt tokenizer
RUN python -c "import nltk; nltk.download('punkt')"

# Whisper and Kokoro models are downloaded on first use and cached to /app/models volume
ENV TRANSFORMERS_CACHE=/app/models
ENV WHISPER_CACHE=/app/models

COPY . .

EXPOSE 8002

CMD ["uvicorn", "voice_main:app", "--host", "0.0.0.0", "--port", "8002"]
```

### 17.5 Frontend Dockerfile

```dockerfile
FROM node:20-alpine

WORKDIR /app

COPY package*.json .
RUN npm install

COPY . .

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
```

### 17.6 CPU-Only Mode

The `deploy.resources` block in the Ollama service definition enables GPU passthrough on machines with an NVIDIA GPU and CUDA drivers. On machines without a GPU, Docker simply ignores this block and runs Ollama in CPU mode. The `kortex-voice` service also runs on CPU by default; Whisper `base.en` and Kokoro `v1.0` are designed to run efficiently on CPU. No configuration change is required — the same `docker-compose.yml` works on both GPU and CPU machines.

### 17.7 First-Time Setup

```bash
git clone https://github.com/your-repo/kortex
cd kortex
cp .env.example .env

docker compose up -d

# Monitor Ollama model download progress (qwen2.5:7b is ~4.7 GB)
docker compose logs -f model-init

# Monitor voice model download (Whisper + Kokoro download on first STT/TTS request)
docker compose logs -f kortex-voice

# Once "All models ready." appears, open the app
# Frontend:        http://localhost:5173
# Backend API docs: http://localhost:8000/docs
# Voice service:   http://localhost:8002/docs (internal)
```

---

## 18. API Design

### 18.1 Base URL

`http://localhost:8000/api/v1`

### 18.2 Endpoints

| Method | Path | Description | Tier |
|---|---|---|---|
| GET | `/projects` | List all projects | 1 |
| POST | `/projects` | Create project | 2 |
| GET | `/projects/{id}` | Get project details | 1 |
| PATCH | `/projects/{id}` | Update project | 2 |
| DELETE | `/projects/{id}` | Archive project | 3 |
| GET | `/projects/{id}/messages` | Get chat history (paginated) | 1 |
| POST | `/projects/{id}/chat` | Send message, streaming response | 1 |
| DELETE | `/projects/{id}/messages` | Clear chat history | 2 |
| POST | `/projects/{id}/files` | Upload and index file | 2 |
| GET | `/projects/{id}/files` | List indexed files | 1 |
| DELETE | `/projects/{id}/files/{fid}` | Remove file and its embeddings | 3 |
| POST | `/projects/{id}/query` | Direct RAG query | 1 |
| GET | `/projects/{id}/workflows` | List workflows | 1 |
| POST | `/projects/{id}/workflows` | Generate workflow | 2 |
| PATCH | `/projects/{id}/workflows/{wid}` | Update workflow | 2 |
| DELETE | `/projects/{id}/workflows/{wid}` | Archive workflow | 2 |
| POST | `/projects/{id}/workflows/{wid}/run` | Execute workflow | 3 |
| GET | `/projects/{id}/tasks` | List tasks | 1 |
| POST | `/projects/{id}/tasks` | Create task | 2 |
| PATCH | `/projects/{id}/tasks/{tid}` | Update task | 2 |
| GET | `/projects/{id}/cognition` | Get latest cognition report | 1 |
| POST | `/projects/{id}/cognition` | Trigger new analysis | 2 |
| GET | `/projects/{id}/settings` | Get project settings | 1 |
| PATCH | `/projects/{id}/settings` | Update project settings (incl. voice) | 2 |
| POST | `/projects/{id}/voice/stt` | STT: audio blob → transcript | 1 |
| POST | `/projects/{id}/voice/tts` | TTS: text → audio stream | 1 |
| GET | `/personalities` | List all personalities | 1 |
| POST | `/personalities` | Create custom personality | 2 |
| GET | `/personalities/{pid}` | Get personality details | 1 |
| PATCH | `/personalities/{pid}` | Edit personality | 2 |
| DELETE | `/personalities/{pid}` | Delete custom personality | 3 |
| POST | `/personalities/preview` | Preview personality with sample prompt | 1 |
| GET | `/voice/voices` | List available Kokoro voice profiles | 1 |
| GET | `/health` | Full health check (incl. voice service) | — |
| GET | `/models` | List available Ollama models | — |

### 18.3 WebSocket — `/projects/{id}/ws`

```json
// Client → Server (text message)
{ "type": "chat", "content": "What does the auth module do?", "source": "text" }

// Client → Server (voice message — transcript already resolved by /voice/stt)
{ "type": "chat", "content": "What does the auth module do?", "source": "voice" }

// Server → Client (streaming text chunks)
{ "type": "chunk", "content": "The auth module...", "done": false }

// Server → Client (completion with sources)
{
  "type": "done",
  "sources": ["auth.py (chunks 3–5)", "README.md (chunk 1)"],
  "tokens_used": 1243,
  "done": true
}

// Server → Client (file indexing progress)
{ "type": "index_progress", "file_id": "...", "chunks_done": 12, "chunks_total": 45 }

// Server → Client (binary frame — TTS audio chunk, when TTS enabled)
// Binary WebSocket frame: raw WAV bytes for one synthesized sentence
```

---

## 19. UI Requirements

### 19.1 Pages

**Project Dashboard** shows all projects with their status, last activity timestamp, and file and workflow counts. A prominent "New Project" button is always visible. Projects can be searched and filtered by status.

**Project Workspace** is the main view when a project is active. It has a left sidebar showing the file list, workflow list, task list, and a memory viewer. The center panel is the chat interface with streaming responses. The right panel shows source attribution for the last response and a summary of the cognition report if one exists.

**Chat Interface** shows the message history with role labels, streaming token output, source citations expandable below each AI response, a personality mode indicator with a switcher, a token usage counter, a "Thinking…" indicator during streaming, and voice input/output controls (microphone button, waveform visualizer, speaker icon per message).

**File Manager** supports drag-and-drop upload and shows the index status for each file — indexed, pending, or failed — with a per-file re-index button.

**Workflow Manager** has a natural language input that generates a new workflow, a list of existing workflows with their version history, a JSON editor for manual corrections, and a "Run Workflow" button that triggers the Tier 3 confirmation modal before executing.

**Cognition Report View** displays the completion percentage as a visual meter, implemented and missing features side by side, suggested next steps with priority badges, technical debt items with severity labels, and a "Re-analyze" button.

**Personality Builder** (accessible from Settings) provides a full-page editor for creating and managing custom personalities. Contains the Name field, System Prompt textarea with character counter, Verbosity selector, Response Format selector, Tone Tags input, a live Preview panel, and Save/Delete controls.

**Settings** exposes the personality mode selector, the external API configuration panel (key input and enable toggle), retrieval parameter sliders (top-K and similarity threshold), voice configuration (TTS toggle, voice selector, VAD sensitivity, input mode), and a system health panel showing Ollama, ChromaDB, and kortex-voice connectivity.

### 19.2 Real-Time Requirements

Chat responses stream token by token via WebSocket. File indexing progress is shown in real time with a progress bar. Workflow execution output streams to the UI line by line. TTS audio streams sentence by sentence via binary WebSocket frames. STT transcript appears in the input field within 2 seconds of speech end.

---

## 20. Non-Functional Requirements

| Metric | Target |
|---|---|
| Chat first token latency | < 3 seconds (CPU), < 1 second (GPU) |
| ChromaDB retrieval time | < 200 ms |
| File indexing (1 MB file) | < 30 seconds |
| Workflow generation | < 15 seconds |
| Project context switch | < 500 ms |
| API response time (REST) | < 100 ms |
| STT transcription latency | < 2 seconds (base.en on CPU for ≤ 10 second audio) |
| TTS first audio chunk latency | < 1.5 seconds (Kokoro on CPU) |
| Personality preview response | < 5 seconds (same pipeline as chat) |
| Minimum RAM | 16 GB (18 GB with voice service active) |
| Minimum disk | 22 GB (includes model weights + Whisper/Kokoro) |
| Workflow JSON validity rate | ≥ 90% on first or second attempt |
| Supported operating systems | Windows 10+, macOS 12+, Linux (any Docker-compatible distro) |

---

## 21. Future Scope

### 21.1 Near-Term (v3.1)

Multi-file context queries will allow users to include multiple specific files in a single question rather than relying solely on semantic retrieval. A code diff viewer will show what changed in the project between two cognition reports. Workflow scheduling will allow workflows to run on a cron schedule. Project export will package all data — messages, memory, files, workflows — into a portable ZIP archive. Voice language support will extend Whisper beyond English-only by switching to `whisper-small` or `whisper-medium`.

### 21.2 Mid-Term (v4.0)

Full offline mode with quantized GGUF models via llama.cpp will reduce hardware requirements significantly. Multimodal input will allow users to upload architecture diagrams and screenshots for analysis. Advanced memory will add semantic search over the accumulated `brain.json` rather than just loading it in full. Personality sharing will allow users to export and import personality JSON configs.

### 21.3 Long-Term

A plugin system will allow third-party tool integrations. Multi-agent orchestration will allow parallel specialized agents to work on different aspects of a project simultaneously. Semantic project graphs will provide a visual map of relationships between components in the codebase.

---

## 22. Success Criteria

The project is considered complete and successful when all of the following are true.

| Criterion | Verification Method |
|---|---|
| `docker compose up` brings the full stack (including kortex-voice) to working state on a fresh machine | Manual test on clean Docker install |
| Switching projects results in zero context contamination | Automated test: send unique marker in Project A, switch to B, verify marker is absent |
| Chat history persists correctly across container restarts | Restart containers, verify message history is intact |
| RAG retrieves accurate context from uploaded files | Manual evaluation: upload known files, ask targeted questions |
| Workflow JSON validity ≥ 90% on first or second attempt | Automated test: 20 varied workflow generation requests |
| Project cognition produces grounded output, not hallucinated | Manual review: verify claims against uploaded files |
| No raw file content transmitted to external APIs | Code review + network inspection with external API enabled |
| System runs without errors on CPU-only hardware (including voice) | Test on a machine with no GPU |
| All Tier 2 and Tier 3 actions appear in audit log | Automated test: execute one of each, verify log entries |
| Default personalities (JARVIS, FRIDAY, EDITH) are editable and changes take effect on next request | Manual test: edit JARVIS system_prompt, send message, verify new tone |
| Custom personality creation and assignment works end-to-end | Manual test: create personality, assign to project, verify system prompt in LLM request |
| Personality Preview button returns a real LLM response using draft personality fields | Manual test: compose personality, click Preview, verify non-empty response |
| Voice STT transcribes spoken input and routes it through the chat pipeline | Manual test: speak a question, verify transcript and AI response |
| Voice TTS synthesizes AI responses and plays audio in browser | Manual test: enable TTS, send message, verify audio playback |
| project_settings persist voice preferences across container restarts | Restart containers, verify TTS/STT settings unchanged |

---

*KORTEX PRD v3.0 — May 2026 — Local-First AI Developer Cognition Platform*
