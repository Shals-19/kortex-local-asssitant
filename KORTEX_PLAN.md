# KORTEX System Architecture & Implementation Plan

## Overview
Kortex is a local-first, SLM-powered agentic operating layer for developers. This plan outlines a structured approach to building the system with:
- **CLI** + **Localhost Web UI** interfaces
- **Undo Stack** for safe operations
- **No Cascade Delete** policy
- **Docker-first** deployment
- **SQLite + brain.md** as core storage

## MCP Integrations
Using these MCP servers:
1. **Windows MCP** - https://github.com/CursorTouch/Windows-MCP (OS-level ops, process management)
2. **Filesystem MCP** - https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem (File operations)
3. **Git MCP** - https://github.com/modelcontextprotocol/servers/tree/main/src/git (Git operations)

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           KORTEX SYSTEM                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│  INTERFACE LAYER                                                            │
│  ┌─────────────┐  ┌─────────────────────┐                                  │
│  │   CLI       │  │  Localhost Web UI    │                                  │
│  │ (Click/Rich)│  │  (FastAPI + React)   │                                  │
│  └──────┬──────┘  └──────────┬───────────┘                                  │
│         └────────────┬───────┘                                              │
├──────────────────────┼──────────────────────────────────────────────────────┤
│  API LAYER           │                                                      │
│  ┌───────────────────▼───────────────────┐                                 │
│  │        FastAPI REST + WebSocket       │                                 │
│  │     (localhost:8420 - daemon mode)    │                                 │
│  └───────────────────┬───────────────────┘                                 │
├──────────────────────┼──────────────────────────────────────────────────────┤
│  CORE ENGINE         │                                                      │
│  ┌───────────────────▼───────────────────┐                                 │
│  │         Intent Classifier              │  (Python - no LLM)             │
│  │    Fast Path / Medium / Full Path      │                                │
│  └────┬──────────┬──────────┬────────────┘                                 │
│       │          │          │                                              │
│  ┌────▼────┐ ┌───▼────┐ ┌───▼──────┐                                       │
│  │ FAST    │ │ MEDIUM │ │  FULL    │                                       │
│  │ ~50ms   │ │ 1-3s   │ │  5-15s   │                                       │
│  └─────────┘ └────────┘ └──────────┘                                       │
├─────────────────────────────────────────────────────────────────────────────┤
│  LANGGRAPH NODES (5 Nodes - Max 2 LLM passes)                              │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │  [Planner] ←→ [Memory] ←→ [File&Knowledge] ←→ [Execution] ←→ [Learn]│  │
│  │     SLM         No LLM       SLM(RAG)          No LLM       Optional │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────────────┤
│  PERMISSION ENGINE (3-Tier)                                                │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐                              │
│  │  TIER 1    │ │  TIER 2    │ │  TIER 3    │                              │
│  │ Auto-exec  │ │ Session OK │ │ Always Ask │                              │
│  │ (reads)    │ │ (installs) │ │ (deletes)  │                              │
│  └────────────┘ └────────────┘ └────────────┘                              │
├─────────────────────────────────────────────────────────────────────────────┤
│  UNDO STACK (New Requirement)                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │  Operation Log → Snapshot Store → Rollback Engine                    │  │
│  │  - SQLite WAL for DB ops                                             │  │
│  │  - File backups before write                                         │  │
│  │  - Git stash for code changes                                        │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────────────┤
│  MCP GATEWAY                                                               │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐                        │
│  │ Windows MCP  │ │Filesystem MCP│ │   Git MCP    │                        │
│  │ (OS ops)     │ │ (file ops)   │ │ (version ctl)│                        │
│  └──────────────┘ └──────────────┘ └──────────────┘                        │
├─────────────────────────────────────────────────────────────────────────────┤
│  PERSISTENCE LAYER                                                         │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐                        │
│  │   SQLite     │ │  brain.md    │ │  ChromaDB    │                        │
│  │(Source Truth)│ │ (Async View) │ │ (Vector/RAG) │                        │
│  │   + WAL      │ │              │ │              │                        │
│  └──────────────┘ └──────────────┘ └──────────────┘                        │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │  AUDIT LOG (Append-only, Immutable)                                  │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Docker Architecture

```
┌────────────────────────────────────────────────────────────────┐
│                     docker-compose.yml                         │
├────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  kortex-core (Python FastAPI Daemon)                    │   │
│  │  - Core engine, LangGraph, Permission Engine            │   │
│  │  - Port: 8420                                           │   │
│  │  - Volumes: ./data:/app/data                            │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  kortex-ui (React/Vite)                                 │   │
│  │  - Localhost Web Dashboard                              │   │
│  │  - Port: 3420                                           │   │
│  │  - Connects to kortex-core via localhost:8420           │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  ollama (SLM Runtime)                                   │   │
│  │  - Model: qwen2.5:7b                                    │   │
│  │  - Port: 11434                                          │   │
│  │  - GPU passthrough for CUDA                             │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  mcp-servers (MCP Gateway Container)                    │   │
│  │  - Windows MCP, Filesystem MCP, Git MCP                 │   │
│  │  - Sandboxed execution                                  │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                │
│  Volumes:                                                      │
│  - kortex-data: SQLite DB, brain.md files                     │
│  - kortex-chroma: ChromaDB persistence                        │
│  - kortex-backups: Undo stack snapshots                       │
└────────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
kortex/
├── docker-compose.yml          # Orchestration
├── Dockerfile.core             # Core daemon
├── Dockerfile.ui               # Web UI
├── Dockerfile.mcp              # MCP servers
│
├── kortex-core/                # Python Backend
│   ├── pyproject.toml
│   ├── kortex/
│   │   ├── __init__.py
│   │   ├── main.py             # FastAPI app entry
│   │   ├── cli.py              # Click CLI entry
│   │   │
│   │   ├── core/               # Core Engine
│   │   │   ├── __init__.py
│   │   │   ├── intent_classifier.py
│   │   │   ├── router.py
│   │   │   └── state.py        # LangGraph state
│   │   │
│   │   ├── nodes/              # LangGraph 5 Nodes
│   │   │   ├── __init__.py
│   │   │   ├── planner.py
│   │   │   ├── memory.py
│   │   │   ├── file_knowledge.py
│   │   │   ├── execution.py
│   │   │   └── learning.py
│   │   │
│   │   ├── permissions/        # 3-Tier Permission Engine
│   │   │   ├── __init__.py
│   │   │   ├── engine.py
│   │   │   ├── tiers.py
│   │   │   └── session_cache.py
│   │   │
│   │   ├── undo/               # Undo Stack System
│   │   │   ├── __init__.py
│   │   │   ├── stack.py
│   │   │   ├── snapshots.py
│   │   │   └── rollback.py
│   │   │
│   │   ├── mcp/                # MCP Gateway
│   │   │   ├── __init__.py
│   │   │   ├── gateway.py
│   │   │   ├── windows_mcp.py
│   │   │   ├── filesystem_mcp.py
│   │   │   └── git_mcp.py
│   │   │
│   │   ├── storage/            # Persistence Layer
│   │   │   ├── __init__.py
│   │   │   ├── database.py     # SQLite + SQLAlchemy
│   │   │   ├── models.py       # ORM Models (NO CASCADE)
│   │   │   ├── brain_writer.py # Async brain.md generator
│   │   │   ├── chroma.py       # ChromaDB wrapper
│   │   │   └── audit.py        # Immutable audit log
│   │   │
│   │   ├── tools/              # Tool Registry
│   │   │   ├── __init__.py
│   │   │   ├── registry.py
│   │   │   ├── terminal.py
│   │   │   ├── file_ops.py
│   │   │   ├── git_ops.py
│   │   │   └── ...
│   │   │
│   │   ├── llm/                # SLM Integration
│   │   │   ├── __init__.py
│   │   │   ├── ollama_client.py
│   │   │   ├── outlines_decoder.py
│   │   │   └── lifecycle.py    # 60s unload timer
│   │   │
│   │   └── api/                # FastAPI Routes
│   │       ├── __init__.py
│   │       ├── routes.py
│   │       ├── websocket.py
│   │       └── schemas.py      # Pydantic models
│   │
│   └── tests/
│
├── kortex-ui/                  # React Frontend
│   ├── package.json
│   ├── vite.config.ts
│   ├── src/
│   │   ├── App.tsx
│   │   ├── components/
│   │   │   ├── Dashboard.tsx
│   │   │   ├── ProjectCard.tsx
│   │   │   ├── ProblemTracker.tsx
│   │   │   ├── WorkflowManager.tsx
│   │   │   ├── DecisionLog.tsx
│   │   │   ├── TaskBoard.tsx
│   │   │   ├── AuditViewer.tsx
│   │   │   └── UndoStack.tsx   # Undo UI
│   │   ├── hooks/
│   │   ├── api/
│   │   └── styles/
│   └── tests/
│
├── mcp-servers/                # MCP Server Configs
│   ├── windows/
│   ├── filesystem/
│   └── git/
│
└── data/                       # Runtime Data (Mounted)
    ├── kortex.db               # SQLite (WAL mode)
    ├── brain.md                # Global brain file
    ├── projects/               # Per-project brain.md files
    ├── chroma/                 # ChromaDB storage
    ├── backups/                # Daily + undo snapshots
    └── audit.log               # Immutable audit trail
```

---

## Database Schema (NO CASCADE DELETE)

```sql
-- All foreign keys use ON DELETE RESTRICT (no cascade)

CREATE TABLE projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    root_path TEXT UNIQUE NOT NULL,
    stack TEXT,
    status TEXT DEFAULT 'active',
    deadline DATE,
    last_active DATETIME,
    last_session_note TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE problems (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    priority TEXT DEFAULT 'P2',
    status TEXT DEFAULT 'open',
    stack_trace TEXT,
    linked_files TEXT,  -- JSON array
    attempt_history TEXT, -- JSON array
    blocking_id TEXT,  -- FK to another problem (RESTRICT)
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    resolved_at DATETIME,
    resolution TEXT,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT,
    FOREIGN KEY (blocking_id) REFERENCES problems(id) ON DELETE RESTRICT
);

CREATE TABLE workflows (
    id TEXT PRIMARY KEY,
    project_id TEXT,  -- NULL for global workflows
    name TEXT NOT NULL,
    steps TEXT NOT NULL,  -- JSON array
    run_count INTEGER DEFAULT 0,
    is_global BOOLEAN DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT
);

CREATE TABLE decisions (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    title TEXT NOT NULL,
    rationale TEXT,
    superseded_by TEXT,  -- FK to another decision
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT,
    FOREIGN KEY (superseded_by) REFERENCES decisions(id) ON DELETE RESTRICT
);

CREATE TABLE tasks (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    priority TEXT DEFAULT 'P2',
    status TEXT DEFAULT 'pending',
    deadline DATE,
    blocked_by TEXT,  -- FK to another task
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    completed_at DATETIME,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT,
    FOREIGN KEY (blocked_by) REFERENCES tasks(id) ON DELETE RESTRICT
);

CREATE TABLE documents (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    filepath TEXT NOT NULL,
    doc_type TEXT,
    indexed_at DATETIME,
    chunk_count INTEGER DEFAULT 0,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT
);

-- UNDO STACK TABLES
CREATE TABLE undo_operations (
    id TEXT PRIMARY KEY,
    operation_type TEXT NOT NULL,  -- 'create', 'update', 'delete', 'file_write', 'command'
    table_name TEXT,
    record_id TEXT,
    old_data TEXT,  -- JSON snapshot before change
    new_data TEXT,  -- JSON snapshot after change
    file_path TEXT,
    file_backup_path TEXT,
    undone BOOLEAN DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE undo_sessions (
    id TEXT PRIMARY KEY,
    started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    operations TEXT  -- JSON array of operation IDs
);

-- AUDIT LOG (Append-only)
CREATE TABLE audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    project_id TEXT,
    node TEXT,
    action_type TEXT NOT NULL,
    action_detail TEXT,
    permission_tier INTEGER,
    result TEXT,
    user_approved BOOLEAN
    -- NO UPDATE OR DELETE allowed via app layer
);

-- Indexes
CREATE INDEX idx_projects_status ON projects(status);
CREATE INDEX idx_projects_root_path ON projects(root_path);
CREATE INDEX idx_problems_project ON problems(project_id, status);
CREATE INDEX idx_tasks_project ON tasks(project_id, status);
CREATE INDEX idx_audit_project ON audit_log(project_id, timestamp);
CREATE INDEX idx_undo_operations ON undo_operations(created_at, undone);
```

---

## Key Design Decisions

### 1. Undo Stack Implementation
- **Database Operations**: Use SQLite WAL + transaction rollback points
- **File Operations**: Create backup in `data/backups/{timestamp}/` before any write
- **Git Operations**: Use git stash before modifications, can restore
- **Undo Depth**: Keep last 100 operations per session, expire after 24 hours
- **UI**: Show undo stack in sidebar, allow selective undo

### 2. No Cascade Delete Policy
- All foreign keys use `ON DELETE RESTRICT`
- Delete operations require explicit handling of dependencies
- User must resolve references before deletion (Tier 3 always confirms)
- Soft delete preferred: `status = 'archived'` instead of hard delete

### 3. brain.md Sync Strategy
- SQLite is source of truth (writes here first)
- Async worker generates brain.md after each SQLite write
- brain.md is human-readable project memory file
- On restore: parse brain.md → rebuild SQLite

### 4. MCP Integration Pattern
```python
# All MCP calls route through Permission Engine
async def mcp_call(server: str, method: str, params: dict):
    tier = get_mcp_tier(server, method)
    if not await permission_engine.approve(tier, method, params):
        raise PermissionDenied()
    
    # Record in undo stack
    undo_stack.record('mcp_call', server, method, params)
    
    # Execute via MCP Gateway
    return await mcp_gateway.call(server, method, params)
```

---

## Implementation Phases

### Phase 1: Foundation (TIER 0)
1. Project structure + Docker setup
2. SQLite schema + models (no cascade)
3. brain.md async writer
4. Permission engine (3-tier)
5. Tool registry scaffold
6. Undo stack core
7. FastAPI daemon skeleton
8. CLI skeleton (Click)

### Phase 2: Core Intelligence (TIER 1)
1. Ollama integration + lifecycle manager
2. LangGraph state machine
3. Intent classifier (Python, no LLM)
4. Planner node + Outlines constrained decoder
5. Memory node (write coordinator)
6. File & Knowledge node (Everything SDK + Watchdog)
7. Execution node (tool runner)
8. Learning node (pattern detector)
9. Context switcher
10. Problem tracker

### Phase 3: MCP Integration
1. MCP Gateway setup
2. Windows MCP integration
3. Filesystem MCP integration
4. Git MCP integration
5. Sandbox enforcement per MCP

### Phase 4: Intelligence Layer (TIER 2)
1. Workflow memory engine
2. ChromaDB + local RAG
3. Document parser (PDF, DOCX)
4. Decision log
5. API handoff logic
6. Cross-project intelligence

### Phase 5: UI Layer (TIER 5)
1. React UI scaffold (Vite)
2. Dashboard view
3. Project cards
4. Problem tracker UI
5. Workflow manager UI
6. Decision log UI
7. Undo stack UI
8. Audit log viewer

### Phase 6: Polish & Integration
1. E2E testing
2. Docker optimization
3. Documentation
4. Demo scenarios

---

## CLI Commands

```bash
# Project Management
kortex register --path <path>       # Register existing project
kortex create <stack> <name>        # Bootstrap new project
kortex switch <project>             # Switch context
kortex list                         # List projects
kortex status                       # Current project status

# Problems
kortex problem <title> [--priority P1|P2|P3]
kortex problems [--open|--all|--search <query>]
kortex resolve <problem-id> <resolution>

# Workflows
kortex run <workflow>               # Execute workflow
kortex workflows [--project|--global]
kortex workflows promote <name> --global

# Decisions
kortex decide <title>               # Log decision (prompts for rationale)
kortex decisions [--project]

# Tasks
kortex task <title> [--deadline DATE] [--priority]
kortex tasks [--pending|--blocked]

# RAG
kortex ask <question> [--global]

# Reports
kortex report [--project] [--format md|txt|json]
kortex brief                        # Morning brief

# Undo
kortex undo                         # Undo last operation
kortex undo list                    # Show undo stack
kortex undo <operation-id>          # Undo specific operation

# System
kortex daemon start                 # Start background daemon
kortex daemon stop
kortex settings                     # Open settings
kortex audit [--filter]             # View audit log
```

---

## API Endpoints

```
# REST API (localhost:8420)
GET     /api/projects
POST    /api/projects
GET     /api/projects/:id
PUT     /api/projects/:id
DELETE  /api/projects/:id            # Soft delete only

GET     /api/projects/:id/problems
POST    /api/projects/:id/problems
PATCH   /api/problems/:id/resolve

GET     /api/projects/:id/workflows
POST    /api/workflows/:id/run

GET     /api/projects/:id/decisions
POST    /api/projects/:id/decisions

GET     /api/projects/:id/tasks
POST    /api/projects/:id/tasks

POST    /api/ask                     # RAG query
GET     /api/audit

# Undo API
GET     /api/undo/stack
POST    /api/undo/:operation-id
POST    /api/undo/last

# WebSocket (real-time updates)
WS      /ws/events                   # Project updates, workflow progress
```

---

## Environment Variables

```env
# Core
KORTEX_ROOT=/app/data
KORTEX_PORT=8420
KORTEX_UI_PORT=3420

# SLM
OLLAMA_HOST=http://ollama:11434
OLLAMA_MODEL=qwen2.5:7b
MODEL_UNLOAD_TIMEOUT=60

# Database
DATABASE_URL=sqlite:///app/data/kortex.db
SQLITE_WAL_MODE=true

# ChromaDB
CHROMA_PERSIST_DIR=/app/data/chroma

# MCP
MCP_WINDOWS_ENABLED=true
MCP_FILESYSTEM_ENABLED=true
MCP_GIT_ENABLED=true

# Security
API_HANDOFF_ENABLED=false
API_PROVIDER=anthropic
```

---

## Success Criteria

1. **Cold project switch in <200ms** (no LLM invoked)
2. **Zero idle overhead** (model unloaded after 60s)
3. **Undo any operation** within 24 hours
4. **No data loss** from accidental deletes (no cascade)
5. **All MCP calls** pass through permission engine
6. **Offline-first** - works without internet
7. **Docker single command** startup: `docker compose up`
