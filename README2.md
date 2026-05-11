# KORTEX

**Local-First AI Developer Cognition Platform** — v4.0

KORTEX is a local-first AI orchestration assistant that combines project management, semantic retrieval (RAG), AI-powered workflow generation, contextual reasoning, and persistent per-project memory into a unified platform running entirely via Docker.

## Quick Start

```bash
cp .env.example .env
docker compose up --build

# Monitor model downloads (qwen2.5:7b is ~4.7 GB)
docker compose logs -f model-init
```

Open:

- **Frontend:** http://localhost:5173
- **Backend API docs:** http://localhost:8000/docs
- **Voice service:** http://localhost:8002/docs (internal)

## Architecture

| Service | Port | Role |
|---------|------|------|
| `backend` | 8000 | FastAPI — chat, RAG, workflows, cognition |
| `frontend` | 5173 | React + TypeScript workspace UI |
| `ollama` | 11434 | Local LLM (qwen2.5:7b + nomic-embed-text) |
| `chromadb` | 8001 | Vector storage (per-project collections) |
| `kortex-voice` | 8002 | STT/TTS microservice (Whisper + Kokoro stubs) |
| `model-init` | — | Pulls Ollama models on first start |

## Features

- **Project-scoped isolation** — each project has its own chat, memory, embeddings, and personality
- **RAG pipeline** — upload files, auto-index into ChromaDB, ask grounded questions
- **Workflow generation** — natural language → validated JSON command sequences
- **Cognition engine** — on-demand project analysis with structured reports
- **3 default personalities** — JARVIS, FRIDAY, EDITH (all editable + custom creation)
- **Voice-ready** — STT/TTS endpoints wired (swap stubs for Whisper/Kokoro)
- **Offline fallback** — works without Ollama using built-in stub responses
- **Audit logging** — all Tier 2/3 actions recorded

## Notes

- The voice service is a lightweight stub. Replace `voice/voice_main.py` with Whisper/Kokoro implementations when model weights and hardware are available.
- GPU passthrough is configured in `docker-compose.yml` for Ollama. On CPU-only machines, Docker ignores the GPU block automatically.
- The system runs on CPU-only hardware. Expect 2–4 tokens/sec without a GPU.
