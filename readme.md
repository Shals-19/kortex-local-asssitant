# 6th Sem EL - KORTEX

This repository contains the **KORTEX** local-first intelligence system.

## What's included

- `kortex/kortex-core` - FastAPI backend, core engine, storage, MCP gateway, CLI
- `kortex/kortex-ui` - React + Vite localhost UI
- `kortex/docker-compose.yml` - Docker orchestration for core, UI, and Ollama
- `KORTEX_PLAN.md` - PRD-derived implementation plan reference

## Important notes

- `node_modules`, `dist`, Python caches, and other generated artifacts are ignored by Git.
- SQLite is the source of truth, with `brain.md` as the async human-readable view.
- No cascade delete policy is enforced at the data model level.

## Quick start

```bash
cd kortex
docker-compose up -d
```

- UI: `http://localhost:3420`
- API: `http://localhost:8420`
