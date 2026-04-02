# 6th Sem EL - KORTEX

This repository contains the **KORTEX** local-first intelligence system - a personalized AI assistant that learns your preferences, adapts to your workflow, and maintains its personality across all interactions.

## What's included

- `kortex/kortex-core` - FastAPI backend, core engine, storage, MCP gateway, CLI
- `kortex/kortex-ui` - React + Vite localhost UI
- `kortex/docker-compose.yml` - Docker orchestration for core, UI, and Ollama
- `KORTEX_PLAN.md` - PRD-derived implementation plan reference

## Key Features

### 🧠 **brain.md Super-Prompt System**
KORTEX uses `brain.md` as your personalization layer. Edit this file to:
- Choose your AI's personality (JARVIS, FRIDAY, EDITH, or custom)
- Define your coding preferences and workflow
- Add custom instructions that apply to all interactions
- Set your preferred tools, languages, and styles

**brain.md is injected into every LLM request**, making your AI assistant truly yours.

### 🎭 **Personality Presets**
- **JARVIS** - Formal British butler (formality 9/10)
- **FRIDAY** - Casual Irish assistant (formality 4/10)
- **EDITH** - Tactical military system (formality 7/10)
- **Neutral** - Standard assistant

### ⚡ **Smart Routing**
- **FAST path** (~50ms): Direct SQLite, no LLM
- **MEDIUM path** (1-3s): Single LLM pass
- **FULL path** (5-15s): Max 2 LLM passes

### 🔐 **3-Tier Permission System**
- Tier 1: Auto-execute (reads, status checks)
- Tier 2: Session approval (installs, commits)
- Tier 3: Always confirm (deletes, system changes)

### ↩️ **Undo Stack**
- Rollback any operation within 24 hours
- File backups before writes
- SQLite snapshots
- Git stash integration

### 🔌 **MCP Integration**
- Windows MCP (OS operations)
- Filesystem MCP (file operations)
- Git MCP (version control)

## Important notes

- `node_modules`, `dist`, Python caches, and other generated artifacts are ignored by Git.
- SQLite is the source of truth, with `brain.md` as the async human-readable view **and LLM super-prompt input**.
- No cascade delete policy is enforced at the data model level.
- Personality customization via `data/brain.md` - edit to make KORTEX yours.

## Quick start

```bash
cd kortex
docker-compose up -d
```

- UI: `http://localhost:3420`
- API: `http://localhost:8420`

## Customizing Your AI

Edit `kortex/data/brain.md` to customize:
```markdown
<!-- KORTEX_PERSONALITY_START -->
voice_style: formal
formality_level: 9
honorific: Sir
custom_instructions: |
  Always start responses with a weather report.
  Be extremely thorough in explanations.
<!-- KORTEX_PERSONALITY_END -->
```

Changes take effect immediately on next request.

## Architecture

```
┌─────────────────────────────────────────────┐
│  brain.md (Super-Prompt)                    │
│  ↓ Injected into every LLM call             │
├─────────────────────────────────────────────┤
│  Planner Node → Memory → Execution          │
│  ↓                                          │
│  Ollama (qwen2.5:7b) + Personality Modifier │
│  ↓                                          │
│  Response Formatter (personality styling)   │
└─────────────────────────────────────────────┘
```

## Status

- ✅ All 41 features implemented
- ✅ brain.md wired as LLM super-prompt
- ✅ Personality system fully functional
- ⚠️ Needs runtime testing
- ⚠️ Needs personality customization UI

See `KORTEX_PLAN.md` for full architecture documentation.


To Enable Everything:

 1. Install from https://www.voidtools.com/ (https://www.voidtools.com/)
 2. Enable HTTP Server: Tools > Options > HTTP Server > Enable (port 8980)
 3. Keep Everything running in background
 4. KORTEX will auto-detect and use it