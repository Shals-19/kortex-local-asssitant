# KORTEX

**Local Intelligence. Zero Overhead.**

Kortex is a local-first, SLM-powered agentic operating layer for developers. It manages projects, memory, workflows, problems, and decisions—entirely offline, with zero cloud dependency or recurring API costs.

## 🚀 Features

- **⚡ Sub-200ms Context Switching** - Instant project awareness with zero latency
- **🧠 Persistent Memory** - Never solve the same problem twice
- **🤖 AI Personalities** - JARVIS, FRIDAY, EDITH, Cortana, GLaDOS presets with distinct personalities
- **🎭 Personality Editor** - Full customization via brain.md super-prompt system
- **🔒 3-Tier Permission System** - Always in control (Ask/Approve/Auto modes)
- **↩️ Undo Stack** - Rollback any operation within 24 hours
- **🔌 MCP Integration** - Windows, Filesystem, Git MCPs built-in
- **📊 Workflow Memory** - Auto-detects and captures repeated command patterns
- **🔍 Local RAG** - Query your documents offline with ChromaDB
- **📝 brain.md Super-Prompt** - Personalized AI behavior that adapts to you
- **📂 Full File Index** - System-wide file memory across all drives
- **🎯 5-Node LangGraph** - Efficient routing with max 2 LLM passes

## 📋 Table of Contents

- [Quick Start](#quick-start)
- [Architecture](#architecture)
- [Features in Detail](#features-in-detail)
- [AI Personalities](#ai-personalities)
- [File Index System](#file-index-system)
- [CLI Usage](#cli-usage)
- [API Documentation](#api-documentation)
- [Development](#development)
- [Performance](#performance)
- [License](#license)

## 🏃 Quick Start

### Prerequisites

- **Python 3.11+**
- **uv** (package manager) - `pip install uv`
- **Docker + Docker Compose**
- **Ollama** (for local SLM)
- **8GB+ RAM** (16GB recommended for optimal performance)
- **NVIDIA GPU** (optional, for accelerated inference)

### Installation

#### 1. Clone the repository

```bash
git clone <repo-url>
cd kortex
```

#### 2. Install and pull the model

```bash
# Install Ollama if not already installed
curl -fsSL https://ollama.com/install.sh | sh

# Pull the default model (Qwen2.5 7B)
ollama pull qwen2.5:7b
```

#### 3. Start with Docker Compose

```bash
# Production mode (optimized)
docker-compose up -d

# Development mode (hot reload)
docker-compose -f docker-compose.dev.yml up
```

#### 4. Access the interfaces

- **Web UI**: http://localhost:3420
- **API**: http://localhost:8420
- **API Docs**: http://localhost:8420/docs
- **Ollama**: http://localhost:11434

### Verify Installation

```bash
# Check services are running
docker-compose ps

# Test API health
curl http://localhost:8420/health

# Test Ollama
curl http://localhost:11434/api/tags
```

## 🏗️ Architecture

### System Overview

```
┌─────────────────────────────────────────────────────────────┐
│                      KORTEX Architecture                     │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐             │
│  │   CLI    │───▶│ FastAPI  │───▶│ LangGraph│             │
│  │ Interface│    │   Core   │    │  5-Node  │             │
│  └──────────┘    └──────────┘    └──────────┘             │
│                         │                │                  │
│                         ▼                ▼                  │
│         ┌────────────────────────────────────┐             │
│         │    Storage Layer (SQLite + WAL)    │             │
│         ├────────────────────────────────────┤             │
│         │  • Projects  • Problems  • Memory  │             │
│         │  • Workflows • Decisions • Undo    │             │
│         └────────────────────────────────────┘             │
│                         │                                   │
│         ┌───────────────┴───────────────┐                  │
│         ▼                               ▼                  │
│  ┌────────────┐                  ┌────────────┐           │
│  │  ChromaDB  │                  │ brain.md   │           │
│  │  (Vectors) │                  │  (Human)   │           │
│  └────────────┘                  └────────────┘           │
│         │                                                   │
│         ▼                                                   │
│  ┌────────────────────────────────────────────┐           │
│  │     Ollama (Local SLM - Qwen2.5:7b)        │           │
│  └────────────────────────────────────────────┘           │
└─────────────────────────────────────────────────────────────┘
```

### 5-Node LangGraph System

Kortex uses an efficient 5-node graph with smart routing to minimize LLM calls:

1. **Planner** - Task decomposition (1 LLM pass)
2. **Memory** - Single writer for all storage operations
3. **File & Knowledge** - RAG + file operations
4. **Execution** - Sandboxed tool execution with MCP
5. **Learning** - Async pattern detection and workflow capture

### Routing Paths

- **FAST** (~50ms) - Direct SQLite lookup, no LLM
- **MEDIUM** (1-3s) - Single LLM pass
- **FULL** (5-15s) - Max 2 LLM passes (enforced limit)

### Storage Architecture

- **SQLite (WAL mode)** - Source of truth for all structured data
- **brain.md** - Async human-readable project knowledge
- **ChromaDB** - Vector embeddings for RAG queries
- **Undo Stack** - 24-hour operation history for rollback

## 🎨 Features in Detail

### Project Context Switching

Kortex detects project changes instantly:

```bash
cd /path/to/project  # Auto-detects and displays project card
```

**Project Card Output:**
```
╭────────────────────────────────────────╮
│ Project: kortex-core                   │
│ Stack: Python (FastAPI + SQLite)       │
│ Status: 3 active problems, 2 workflows │
│ Last: 2 hours ago                      │
╰────────────────────────────────────────╯
```

### Workflow Capture

Kortex automatically detects repeated command patterns:

```bash
# After running this sequence 3+ times:
git add .
git commit -m "feat: add feature"
git push origin main

# Kortex suggests:
💡 Detected workflow pattern "safe-push" (3 occurrences)
   Save as workflow? [y/n]
```

### Persistent Memory

Never lose context:

```bash
# Log a problem
kortex problem "JWT tokens expire silently" --priority P1

# Later, ask about it
kortex ask "what problems do we have with auth?"
# Returns: "You logged a P1 problem about JWT tokens expiring..."
```

### RAG Query System

Query your documentation locally:

```bash
# Index project documents
kortex index

# Ask questions
kortex ask "what are the rate limiting requirements?"
# Returns answer with source citations
```

### Undo Stack

Rollback any operation:

```bash
kortex undo                  # Undo last operation
kortex undo --list           # View undo history
kortex undo --id abc123      # Undo specific operation
```

## 💻 CLI Usage

### Project Management

```bash
# Register a project
kortex register --path /path/to/project --stack python

# List projects
kortex projects

# Switch context (auto-detects on cd)
cd /path/to/project

# Remove project
kortex unregister /path/to/project
```

### Problem Tracking

```bash
# Log a problem
kortex problem "JWT tokens expire silently" --priority P1

# List problems
kortex problems

# Close a problem
kortex problem close <id>
```

### Workflow Management

```bash
# List workflows
kortex workflows

# Run a workflow
kortex run safe-push

# Create custom workflow
kortex workflow create "deploy" "npm run build && npm run deploy"
```

### Memory & RAG

```bash
# Ask a question
kortex ask "what are the rate limiting requirements?"

# Search memory
kortex search "authentication"

# Index documents
kortex index
```

### Undo Operations

```bash
# Undo last operation
kortex undo

# List undo history
kortex undo --list

# Undo specific operation
kortex undo --id abc123
```

## 🔌 API Documentation

### Core Endpoints

#### Projects

```bash
# List all projects
GET /api/projects

# Get project details
GET /api/projects/{id}

# Register new project
POST /api/projects
{
  "name": "my-project",
  "root_path": "/path/to/project",
  "stack": "python"
}

# Update project
PATCH /api/projects/{id}

# Delete project
DELETE /api/projects/{id}
```

#### Problems

```bash
# List problems for project
GET /api/projects/{id}/problems

# Create problem
POST /api/projects/{id}/problems
{
  "title": "JWT tokens expire silently",
  "priority": "P1",
  "description": "Users are logged out without warning"
}

# Close problem
PATCH /api/projects/{id}/problems/{problem_id}
{
  "status": "closed"
}
```

#### Workflows

```bash
# List workflows
GET /api/projects/{id}/workflows

# Execute workflow
POST /api/workflows/{id}/execute
```

#### RAG Queries

```bash
# Ask a question
POST /api/projects/{id}/ask
{
  "question": "What are the rate limiting requirements?"
}

# Response includes sources
{
  "answer": "The API has rate limiting of 100 requests per minute...",
  "sources": [
    {"name": "api_docs.md", "relevance": 0.95}
  ]
}
```

Full API docs available at: http://localhost:8420/docs

## 🤖 AI Personalities

Kortex supports multiple AI personalities that affect response tone and style:

### JARVIS (Default)
**Formal British butler persona**

```bash
kortex personality set jarvis
```

Example responses:
- "At your service, Sir."
- "I've completed the task as requested."
- "May I suggest an alternative approach?"

### FRIDAY
**Casual Irish assistant**

```bash
kortex personality set friday
```

Example responses:
- "On it, boss!"
- "Done and dusted!"
- "Here's what I found..."

### EDITH
**Tactical mission-focused AI**

```bash
kortex personality set edith
```

Example responses:
- "[SYSTEM ONLINE]"
- "Executing tactical scan..."
- "Mission parameters updated."

### Custom Personalities

Create your own:

```bash
kortex personality create mycustom \
  --system-prompt "You are a helpful coding assistant..." \
  --tone "friendly and concise"
```

### brain.md Super-Prompt System

KORTEX uses a powerful **brain.md** file as a super-prompt system. This file:
- Defines your AI's personality traits and communication style
- Stores your preferences (name, working hours, timezone)
- Contains custom instructions that persist across sessions
- Gets injected into every LLM call for consistent personalization

**Location**: `data/brain.md`

**Structure**:
```markdown
# KORTEX Brain File

## User Profile
<!-- KORTEX_USER_PREFS_START -->
Name: Your Name
Nickname: Boss
Timezone: America/New_York
Working Hours: 9:00 AM - 6:00 PM
<!-- KORTEX_USER_PREFS_END -->

## Personality Configuration
<!-- KORTEX_PERSONALITY_START -->
Personality: JARVIS
Tone: Formal, witty, occasionally sarcastic
Formality Level: 9/10
Humor Level: 6/10
<!-- KORTEX_PERSONALITY_END -->

## Custom Instructions
<!-- KORTEX_CUSTOM_START -->
- Always explain code changes before making them
- Prefer TypeScript over JavaScript
- Use async/await instead of callbacks
<!-- KORTEX_CUSTOM_END -->
```

**Edit via Web UI**: Navigate to `/personality` in the dashboard to use the visual editor.

## 📂 File Index System

KORTEX includes a powerful system-wide file index for "full file memory" across all drives.

### Features

- **Multi-drive scanning** - Index files across all connected drives (C:, D:, E:, etc.)
- **Category classification** - Automatic categorization (code, documents, images, video, audio, archives, data)
- **Fast search** - SQLite-powered instant search by name, extension, category, or date
- **Duplicate detection** - SHA-256 content hashing for finding duplicate files
- **Real-time updates** - Watchdog-based file watcher keeps index current

### API Endpoints

```bash
# Start scanning all drives
POST /api/files/scan/all

# Scan specific directory
POST /api/files/scan
{ "path": "C:\\Users\\you\\Documents" }

# Search files
GET /api/files/search?query=report&extension=.pdf&category=document

# Get file statistics
GET /api/files/stats

# Find recent files
GET /api/files/recent?days=7

# Find large files
GET /api/files/large?min_size_mb=100
```

### Web UI

Access the file browser at `/files` in the dashboard to:
- Search across all indexed files
- Filter by drive, category, extension, and date
- View storage statistics
- Start file scans
- Find duplicate files



### Setup Development Environment

```bash
cd kortex-core

# Install dependencies with uv
uv sync

# Or with pip
pip install -e ".[dev]"
```

### Run Tests

```bash
# All tests
uv run pytest

# E2E tests only
uv run pytest tests/e2e/

# With coverage
uv run pytest --cov=kortex --cov-report=html
```

### Run Development Server

```bash
# Backend (with hot reload)
cd kortex-core
uv run uvicorn kortex.main:app --reload

# Frontend (with hot reload)
cd kortex-ui
npm run dev
```

### Project Structure

```
kortex/
├── kortex-core/          # Python FastAPI backend
│   ├── kortex/
│   │   ├── api/         # API routes
│   │   ├── core/        # Core business logic
│   │   ├── graph/       # LangGraph nodes
│   │   ├── models/      # Data models
│   │   ├── services/    # Service layer
│   │   └── main.py      # FastAPI app
│   ├── tests/
│   │   ├── e2e/         # End-to-end tests
│   │   └── unit/        # Unit tests
│   └── pyproject.toml
├── kortex-ui/           # React/Vite frontend
│   ├── src/
│   │   ├── components/  # React components
│   │   ├── pages/       # Page components
│   │   └── api/         # API client
│   └── package.json
├── docker-compose.yml   # Production compose
└── README.md
```

### Architecture Decisions

See `docs/ADR/` for architectural decision records documenting key design choices.

## ⚡ Performance

### Benchmarks

| Operation | Target | Typical |
|-----------|--------|---------|
| Project switch | <200ms | ~150ms |
| FAST path query | <50ms | ~30ms |
| MEDIUM path (1 LLM) | <3s | ~1.5s |
| FULL path (2 LLM) | <15s | ~8s |
| RAG query | <2s | ~1.2s |

### Optimization Tips

1. **Use SSD for data directory** - SQLite WAL mode benefits from fast I/O
2. **Enable GPU passthrough** - 3-5x faster inference with NVIDIA GPU
3. **Increase worker count** - Edit `docker-compose.yml` workers for high load
4. **Use smaller models** - Try `qwen2.5:3b` for faster responses

### Resource Usage

| Component | Memory | CPU | Storage |
|-----------|--------|-----|---------|
| Kortex Core | ~500MB | ~10% | ~100MB |
| ChromaDB | ~300MB | ~5% | ~500MB |
| Ollama (7B) | ~4GB | ~20% | ~4GB |
| **Total** | **~5GB** | **~35%** | **~5GB** |

## 🔐 Security

- **Local-first** - No data leaves your machine
- **No telemetry** - Zero tracking or analytics
- **Sandboxed execution** - MCP tools run in isolated context
- **Permission system** - Granular control over operations
- **No API keys** - No external API dependencies

## 📄 License

[Add your license here]

## 🤝 Contributing

Contributions welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## 📞 Support

- **Documentation**: [docs/](docs/)
- **Issues**: GitHub Issues
- **Discussions**: GitHub Discussions

---

Built with ❤️ for developers who value privacy, performance, and local-first workflows.
