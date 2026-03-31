# KORTEX
## Local Intelligence. Zero Overhead.
### Abstract

Developers lose 20–40 minutes per project switch rebuilding mental context, repeating workflows
manually, and avoiding cloud AI due to privacy risks. Kortex solves this with a local-first, Small
Language Model (SLM)-powered agentic operating layer that manages projects, memory, workflows,
problems, and decisions—entirely offline, with zero cloud dependency or recurring API costs.

Kortex eliminates context-switching overhead, automates repetitive tasks via learned patterns, provides
persistent cross-project memory, and enables team visibility without interrupting development. It
delivers ambient intelligence on local hardware, ensuring full data privacy and sovereignty.

The system uses a Lang Graph-based 5-node architecture (Planner, Memory, File & Knowledge,
Execution, Learning) with constrained decoding via Outlines for schema-valid outputs. SQLite acts as
the single source of truth, augmented by async brain.md files and Chroma DB embeddings. A 3-tier
permission engine enforces safety:
> Tier 1 auto-executes reads;
> Tier 2 requires session approval for installs/commits;
> Tier 3 confirms system changes. SLMs load dynamically, unloading after 60s inactivity for zero
overhead.

Unique innovations include workflow memory that detects and suggests named patterns from repeated
commands; the MCP (Model Context Protocol) gateway for sandboxed extensibility; sub-200ms context
switching; and immutable audit logs—all offline. Kortex boosts productivity as a persistent intelligence
layer for developers, leads, managers, and analysts, democratizing AI-assisted development with
complete privacy and no costs. It redefines developer tools as an adaptive operating substrate.

**Keywords:** Local-first AI, Agentic Systems, Workflow Automation, Developer Productivity,
Privacy-Preserving Intelligence, Small Language Models, Context Management

```
Kortex is a local-first, SLM-powered agentic operating layer for developers and their teams. It
manages projects, memory, workflows, problems, documents, and decisions — with no cloud
dependency, no data leaving your machine, and no API bill for routine intelligence. Built on
LangGraph state machines, constrained decoding, and a SQLite-primary storage model for
production-grade reliability.
```

### SECTION 1 — VISION & POSITIONING

### What Kortex Is

Kortex is not a chatbot. It is a programmable, agentic operating substrate that sits between a developer
and their entire toolchain — terminals, IDEs, git, Docker, MCP servers — orchestrating them through a
set of specialised language model nodes, with persistent memory, learned workflows, and a hardened
permission model. Everything runs locally. Nothing phones home.

### The Core Problem

- Developers lose 20–40 minutes per project switch reconstructing mental context
- Repeated workflows are never automated — the same 5 commands every single deploy
- Problems are solved, forgotten, then solved again 3 months later
- Sensitive project code cannot safely go to cloud AI providers
- PMs and tech leads have no project visibility without interrupting developers
- Every tool — Notion, Jira, Slack, git — is siloed, nothing shares context

### Who Kortex Is For

```
User Primary Value
```
```
Developer (Primary) Project context on demand, automated workflows, bootstrap agent,
persistent problem memory
```
```
Tech Lead / Architect Decision log, cross-project intelligence, onboarding agent,
architectural memory
```
```
Project Manager Plain language project queries, status reports, deadline intelligence
— no dev interruption
```
```
Business Analyst Local document RAG on specs and contracts, task dependency
tracking, decision history
```
### Non-Negotiable Principles

- Local-first — everything runs on your machine by default
- SQLite is the single source of truth — brain files and vector DB are derived views
- SLM for content, Python for control — LLMs never decide routing logic
- Constrained decoding — SLM output is schema-validated at token generation level
- Human always in control — 3-tier permission model, nothing executes silently
- Zero idle overhead — model unloaded from RAM after 60 seconds of inactivity
- Open standard — MCP compatible, extensible via Skills system

```
The defining moment: You switch to a project untouched for 3 weeks. Within 5 seconds
Kortex surfaces exactly what was in progress, the open P1 problem, the deadline, and the
suggested next step. Zero mental overhead. That is the product.
```

### SECTION 2 — HARDENED SYSTEM ARCHITECTURE

### Architectural Layers

```
Layer Components Responsibility
```
```
Interface Layer Terminal prefix, TUI Dashboard,
Electron UI
```
```
All user-facing interaction points
```
```
Routing Layer Intent Classifier (Python), Fast Path
Router, LangGraph State Machine
```
```
Deterministic routing — no LLM
involved in flow control
```
```
Intelligence Layer Planner Node (SLM), Constrained
Decoder (Outlines), API Gateway
```
```
Content generation only — task plans,
summaries, RAG answers
```
```
Execution Layer Tool Registry, Permission Engine,
Sandbox Executor, MCP Gateway
```
```
Safe action execution with tier
enforcement
```
```
Persistence Layer SQLite (source of truth), ChromaDB
(async view), brain.md (async view),
Audit Log
```
```
SQLite primary — all other stores
rebuilt from it on demand
```
### Core Execution Flow — Tiered Routing

Every interaction enters the Intent Classifier first. Python determines the route. The SLM is only invoked
when genuinely needed.

```
User Input (Terminal / TUI / Voice)
|
Intent Classifier [PYTHON — no LLM]
| | |
| | |
FAST PATH MEDIUM PATH FULL PATH
~50ms 1-3 seconds 5-15 seconds
Known commands Single-agent tasks multi-step agentic
ldil run X RAG query Project bootstrap
ldil problems Status report Autonomous debug loop
ldil switch X Decision log Workflow composition
| | |
| Planner Node [SLM] |
| Constrained JSON output |
+----------------+--------------------+
|
LangGraph State Machine [PYTHON edges]
Hardcoded routing — no LLM decides next step
|
Specialist Nodes (see Section 3)
|
Permission Engine [always]
|
Sandboxed Tool Execution
|
Learning Node [async, post-execution]
|
SQLite Write → async brain.md + ChromaDB update
|
Audit Log
```

### API Handoff Decision Logic

```
Route To Conditions
```
```
Local SLM (Ollama) Confidence score >= 0.70 on task plan output. Context loading,
workflow planning, terminal command generation, problem
summarisation, routine coordination.
```
```
External API Confidence < 0.70. Complex code generation, cross-domain
architecture questions, ambiguous intent SLM cannot parse. Data
sent: sanitised task description only — never raw project code.
```
```
Hybrid SLM drafts, API refines. Used for code review, RFC generation,
technical decision support. Configurable per task category.
```
```
Privacy rule: No project code, file contents, or database records are ever sent to an external
API unless the user has explicitly enabled API mode for that project. API calls receive only
the sanitised task description. This is enforced at the API Gateway layer, not by convention.
```
### Resource Management — Dynamic Model Lifecycle

##### SLM LIFECYCLE:

```
Idle state → model NOT loaded in RAM/VRAM (zero GPU cost)
Request arrives → load model (2-4 second cold start, shown to user)
Inference done → start 60-second countdown
New request <60s → reset countdown, model stays hot
60s silence → unload model from RAM/VRAM immediately
```
```
ChromaDB LIFECYCLE:
Initialises only when RAG query or document index request arrives
Connection pool released after query completes
Never held open during active development sessions
```
```
Everything SDK: Always running (reads NTFS MFT directly — ~2MB RAM, negligible
CPU)
Watchdog: Always running (event-driven — ~5MB RAM, zero polling CPU)
SQLite: Always open (file-based, OS handles memory, ~1MB RAM)
```
```
NET RESULT: During active coding with no Kortex interaction,
system overhead = ~8MB RAM, 0% CPU, 0 VRAM.
Docker, IDE, compilers get full system resources.
```

### SECTION 3 — LANGGRAPH NODE ROSTER (5 NODES)

Kortex uses 5 specialised nodes orchestrated by a LangGraph state machine. Python hardcodes all
routing edges — the LLM is strictly limited to generating JSON content payloads within each node.
Maximum 2 LLM inference passes per task.

```
Collapse rationale: Context Agent merged into Planner Node (same data access pattern).
Memory Agent kept separate (owns all writes). File Agent + RAG Agent merged into File &
Knowledge Node (same domain). Reflection Agent + Workflow Memory Agent merged into
Learning Node (both are post-execution observers). Result: 5 nodes, max 2 LLM passes, no
routing latency.
```
### Node 1 — Planner Node

```
Property Definition
```
```
Role Central coordinator. Absorbs context from SQLite (no separate
context agent), understands user intent, decomposes into structured
task list. The only node that generates a multi-step plan.
```
```
LLM Usage Yes — 1 inference pass. Outputs constrained JSON TaskPlan via
Outlines schema enforcement.
```
```
Tools Access sqlite_query, brain_file_reader (read-only — all via SQLite)
```
```
Input Parsed intent + active project SQLite record + available node list
```
```
Output TaskPlan: { intent, tasks[], requires_api, confidence, routing_flags }
```
```
Failure Mode If confidence < 0.40, returns clarification request to user before any
execution
```
### Node 2 — Memory Node

```
Property Definition
```
```
Role Owns all writes to persistent storage. Writes to SQLite
synchronously, then triggers async worker to update brain.md and
ChromaDB. Single writer — no concurrent write conflicts possible.
```
```
LLM Usage No — purely deterministic write operations
```
```
Tools Access sqlite_writer, async_brain_writer, async_chromadb_upsert,
backup_manager
```
```
Input Structured write payload from any other node
```
```
Output Write confirmation + updated record IDs
```
```
Failure Mode SQLite write failure → retries 3x with backoff → escalates to user.
Async failures queued and retried silently.
```

### Node 3 — File & Knowledge Node

```
Property Definition
```
```
Role Unified node for everything file and document related. Fast file
location via Everything SDK, project file map maintenance,
document parsing, and ChromaDB RAG queries. File and knowledge
are the same domain.
```
```
LLM Usage Yes — 1 inference pass for RAG answer synthesis only. File search
and indexing are pure Python.
```
```
Tools Access everything_search, watchdog_listener, file_reader, document_parser,
chromadb_retrieval, path_resolver
```
```
Input File query or RAG question + project scope
```
```
Output File locations / content / RAG answer with source references
```
```
Failure Mode Everything SDK unavailable → falls back to os.walk(). ChromaDB
miss → returns raw source references without synthesised answer.
```
### Node 4 — Execution Node

```
Property Definition
```
```
Role The only node that touches the live system. All terminal commands,
git operations, IDE control, process management, and MCP calls
pass exclusively through this node. Never acts without permission
engine clearance.
```
```
LLM Usage No — executes the pre-validated tool calls from TaskPlan. No
reasoning at execution time.
```
```
Tools Access terminal_runner, git_tool, vscode_control, file_writer,
process_manager, mcp_caller, skill_runner
```
```
Input Validated Task object from Planner + permission tier clearance
```
```
Output Execution result: stdout, stderr, exit code, file change confirmation
```
```
Failure Mode Captures error, passes to Learning Node, does NOT auto-retry. User
shown error with suggested next step.
```

### Node 5 — Learning Node

```
Property Definition
```
```
Role Post-execution observer. Runs asynchronously after every task.
Evaluates result quality, detects workflow patterns in terminal history,
suggests named workflows after N repetitions, logs learnings to
Memory Node.
```
```
LLM Usage Optional — 1 inference pass for complex reflection summaries only.
Pattern detection is pure Python heuristics.
```
```
Tools Access result_evaluator, terminal_history_reader, pattern_detector,
problem_linker
```
```
Input Original intent + execution result + terminal history window
```
```
Output Reflection summary for Memory Node + workflow suggestion if
pattern detected
```
```
Pattern Detection Exact sequence matching within project context. Filters: min 2
commands, max 15min between steps, excludes single-word
commands and commands with unique arguments (timestamps,
UUIDs). After 3 matches → suggest. Non-blocking suggestion —
dismissed once, never shown again for that pattern.
```
```
Failure Mode Learning failures are silent — never block the user. Logged to audit
only.
```

### SECTION 4 — 3-TIER PERMISSION ENGINE

Every tool call from the Execution Node passes through the Permission Engine before execution. This
cannot be bypassed by any node or any skill.

### TIER 1 SAFE^ —^ Auto^ Execute.^ Read^ operations,^ in-project^ file^ writes,^ run^ tests,^

```
git status/log/diff, file searches, SQLite reads, ChromaDB queries,
brain.md reads. Executes immediately, logged to audit.
```
### TIER 2 PROJECT-LEVEL^ —^ Session^ Approval.^ Dependency^ installs,^ git^

```
commit/push, build commands, new files outside project root, IDE control,
MCP read calls. User approves once per session — subsequent identical
actions auto-approved for that session.
```
### TIER 3 SYSTEM-LEVEL^ —^ Always^ Confirm.^ Global^ installs,^ any^ deletion,^ system^

```
config changes, external network calls, MCP write operations,
cross-project writes. Confirmed every single time — no session caching
ever.
```
### Safety Controls

- Dry-run mode — any Tier 2 or 3 action previewed before execution on request
- Rollback snapshots — taken before Tier 2 actions, retained 24 hours
- Command pattern sanitisation — known injection patterns rejected at input layer
- Disallowed pattern list — user-configurable blocklist, never executed regardless of tier
- Prompt injection isolation — retrieved memory content cannot trigger execution
- Outlines schema validation — all tool call arguments validated before reaching executor
- Immutable audit log — append-only, timestamped, every action recorded


### SECTION 5 — FEATURES, TIER BY TIER

Five tiers. Each tier is independently demonstrable. Every feature serves the core demo moment or
directly extends it to a wider audience.

## TIER 0 — FOUNDATION

```
The infrastructure everything else runs on. No user-facing intelligence yet — but every
feature in every subsequent tier depends on this being solid and correct.
```
#### Project Registry + SQLite Primary Store

- Central SQLite database at {KORTEX_ROOT}/kortex.db — WAL mode enabled from day one
- Projects table as defined in Section 5.1 — every project has an ID, root path, stack, status
- Auto-register: kortex register --path C:/Projects/myapp
- List, archive, search projects by name, stack, status, deadline
- brain.md async worker: triggers on every SQLite write, regenerates markdown view

#### 3-Tier Permission Engine

- Implemented as Section 4 defines — the first code written after the DB schema
- Every tool call passes through it — no exceptions in the codebase
- Session approval cache: in-memory dict cleared on process restart

#### Tool Registry

- Python dict of tool_id → function reference + metadata (description, tier, parameter schema)
- Outlines schema registered per tool — all arguments validated before execution
- Nodes see tool names and descriptions only — full schema fetched on demand

#### Ollama Integration + LangGraph Scaffold

- Ollama Python client connected, model health check on startup
- LangGraph graph defined: nodes wired, Python edges hardcoded, state schema defined
- Outlines constrained decoder wrapper around every LLM call
- 60-second model unload timer implemented from day one — not retrofitted later
- Intent Classifier: Python regex + keyword matching for fast path detection


## TIER 1 — DEVELOPER CORE

```
The features a developer uses every day. Fully demonstrable at Tier 1 boundary — a
working, reliable developer assistant.
```
#### Project Bootstrap Agent (Skill)

- Trigger: 'kortex create fastapi project called X' or 'kortex new react app Y'
- Detects stack from natural language intent
- Execution: create dir → setup tooling (venv/poetry/npm/cargo) → scaffold structure → gitignore
    → git init → SQLite record → brain.md generated → VS Code opened → venv activated in
    terminal
- Learns preferences: preferred IDE per language, preferred dep manager — stored in SQLite
- Tier 2 permission — session approval requested once

#### Context Switcher

- Monitors cwd changes via terminal integration (pywinpty)
- On directory change: SQLite lookup for matching project root_path
- Displays project card: status, open problems count, last session note, deadline, suggested next
    step
- Pre-loads project record into LangGraph state — first query after switch is instant
- Manual: kortex switch user-api

#### Problem Tracker

- Create: kortex problem 'JWT tokens expire silently' --priority P
- Auto-capture: stack trace detected in terminal output → Kortex offers to log it
- Each entry in SQLite: title, priority, description, stack trace, linked files, attempt history, blocking
    relationships
- Query: kortex problems --open or kortex problems --project user-api
- Cross-project search: kortex problems --search 'token expiry' — searches all projects
- Resolve: kortex resolve prob-003 'Fixed by adding explicit DB commit after token update'

#### File & Knowledge Node — File Agent Mode

- Everything SDK queried for fast file location across full Windows filesystem
- Project file map built on first load: file types, sizes, last modified — stored in SQLite
- Watchdog watches project root — file changes trigger incremental SQLite map update
- Reads package files: requirements.txt, package.json, Cargo.toml, pom.xml — stack info written
    to SQLite


## TIER 2 — INTELLIGENCE LAYER

```
Where Kortex becomes genuinely agentic — learning, adapting, and proactively surfacing
intelligence.
```
#### Workflow Memory Engine

- Learning Node monitors terminal command sequences per project
- Pattern detector: exact sequence matching, min 2 commands, max 15min gap, excludes
    unique-arg commands
- After 3 matches → non-blocking suggestion: 'You have run test→lint→push 3 times. Save as a
    workflow?'
- Dismissed once → never shown again for that pattern
- User names it → stored in SQLite workflows table as JSON step array
- Execution: kortex run safe-push → steps execute in order, Tier 2 actions request session
    approval
- Global workflows: kortex workflows promote safe-push --global

#### Local Document RAG

- Supported: PDF, DOCX, TXT, Markdown, CSV — parsed by File & Knowledge Node
- Drop docs into {project}/docs/ → Watchdog detects → auto-indexed into ChromaDB (async)
- Query: kortex ask 'what are the rate limiting requirements?' — answers from your own docs
- Response includes source: filename + section/page reference
- Global RAG: kortex ask --global 'which projects use PostgreSQL?' — queries all brain.md views
- ChromaDB initialises only on first RAG query — zero overhead otherwise

#### Decision Log

- Log: kortex decide 'Use PostgreSQL over MongoDB'→agent prompts for rationale.
- Stored in SQLite decisions table — projected to brain.md asynchronously
- Query: kortex decisions --project user-api or natural language 'why PostgreSQL?'
- Decisions versioned: mark as superseded when reversed
- RAG-indexed: queryable via 'kortex ask' alongside project documents

#### API Handoff Logic

- Confidence scorer reads float from Outlines-constrained TaskPlan output
- Threshold configurable per task category in settings (default 0.70)
- API mode toggle per project — off by default
- Data sanitiser: strips file paths, code content, credentials before any API call
- Cost tracker: every API call logged with token count in SQLite audit_log

#### Cross-Project Intelligence

- 'Has this error appeared in other projects?' — full-text search on problems table across all
    projects
- 'Which projects are due this week?' — deadline query across projects table
- 'Which projects haven't been touched in a month?' — last_active filter
- 'What stack do most of my projects use?' — aggregate SQLite query


## TIER 3 — BUSINESS & TEAM LAYER

```
Extends Kortex value beyond the solo developer to everyone in a dev team's orbit.
```
#### Plain Language Project Query

- 'What is the current state of user-api?' → summary from SQLite + brain.md
- 'What is blocking payments-service?' → problems with blocking flags from SQLite
- 'Why did we choose PostgreSQL?' → decision log lookup via RAG
- 'What was last worked on in auth-service?' → last_session_note + git log
- Powered by Planner Node loading project SQLite record + File & Knowledge Node RAG

#### Status Report Generator

- kortex report --project user-api --format markdown
- Reads: SQLite project record, recent problems (resolved this week), workflow run log, decision
    log entries, tasks completed
- Generates: what was done, in progress, blocked, next actions
- Scope: single project or all active projects
- Output formats: markdown, plain text, JSON

#### Task & Deadline Intelligence

- kortex task 'Implement rate limiting' --deadline 2025-11-15 --priority P
- Blocked_by relationships: Learning Node evaluates dependency chains
- Proactive flag: 'Task X is blocked by Task Y — Y deadline in 3 days'
- Cross-project deadline view: kortex deadlines --next 14
- Surfaces in morning brief automatically when deadline within 7 days

#### Onboarding Agent

- Export: kortex export user-api → portable snapshot (SQLite subset + brain.md + decisions)
- Import: kortex onboard user-api-snapshot.zip → imports to SQLite, indexes docs, ready to query
- Walkthrough: answers 'what is this project, what is its current state, what decisions were made
    and why'
- Interactive Q&A via RAG on imported decision log and documents


## TIER 4 — PLATFORM LAYER

```
MCP Gateway and Skills System — Kortex becomes a platform, not just a tool.
```
#### MCP Gateway

- Install: kortex mcp add {manifest-url} → inspect capabilities → user reviews → sandbox
    assigned → tier set
- All MCP calls route through Permission Engine — no MCP server bypasses it
- Each MCP sandboxed: cannot access other MCP data or Kortex internals
- Data scope per MCP: project-level or global, configurable on install

#### Bundled MCP Servers

```
MCP Capability Unlocked
```
```
GitHub MCP PR status, issue creation, repo queries, commit history in plain
language
```
```
Docker MCP Container management, log streaming, start/stop/restart from natural
language
```
```
Windows MCP OS-level file operations, process management, system information
```
```
Filesystem MCP Extended file operations (Anthropic published, production-ready)
```
```
Database MCP Query any local database in plain language with schema-awareness
```
```
Browser MCP Web automation, page scraping, form filling for workflow automation
```
#### Skills System

- Skill = YAML definition + prompt template + optional Python hooks
- Skills declare required tools, permission tier, trigger phrases, input parameters
- Install: kortex skill add {skill-id} — from local path or future registry
- Natural language trigger matched to installed skill → executed via Planner Node

```
Built-in Skill What It Does
```
```
fastapi-scaffolder Full FastAPI project bootstrap — poetry, Docker, structure, git
```
```
code-reviewer PR diff + style guide → structured review findings by severity
```
```
sql-query-builder Plain language → SQL against your actual project database schema
```
```
rfc-writer Bullet points → full technical RFC in your team format
```
```
dependency-auditor requirements.txt / package.json → known vulnerability report
```
```
sprint-planner Problem tracker + tasks → prioritised sprint plan
```
```
changelog-generator Git log + resolved problems → Keep a Changelog format output
```
```
incident-responder Service fails → follows user-defined runbook automatically
```

#### Cloud Sync Abstraction

- No custom sync code — configure KORTEX_ROOT to point at a Dropbox/Drive/OneDrive
    synced folder
- Only brain.md files sync — SQLite and ChromaDB are local-only (rebuilt from brain.md on new
    machine)
- Credentials excluded from sync via .kortexignore
- On new machine: kortex restore → reads brain.md files, rebuilds SQLite and ChromaDB
    indexes

## TIER 5 — POLISH & PRESENTATION

```
UI, audit viewer, demo hardening, pitch alignment. Turns a working system into a winning
submission.
```
#### Desktop UI

- Views: Project dashboard, Problem tracker, Workflow manager, Decision log, Task board, Audit
    log viewer
- Technology: Textual (Python TUI — faster to build, excellent terminal demo) or Electron + React
    (better for business-user judges). Decide at Tier 0 kickoff — do not switch
- Kortex daemon runs in background, UI connects via localhost IPC socket
- Dark mode default. Not a chat interface — structured views with action buttons

#### Audit Log Viewer

- Filter by project, node, action type, permission tier, result
- Exportable as CSV or markdown
- Append-only — entries cannot be edited or deleted from UI

#### Settings

- KORTEX_ROOT path, default SLM model, API provider (key in OS keychain only), confidence
    thresholds, sync folder, morning brief preferences, per-project overrides


### SECTION 6 — TOOL REGISTRY

**Tool ID Description Default Tier**

**terminal_runner** Execute shell commands. Returns stdout,
stderr, exit code.

```
1–3 by command
```
**file_reader** Read file contents with encoding detection. Tier 1

**file_writer** Write file. In-project = Tier 1, outside project
root = Tier 2.

```
Tier 1/
```
**directory_creator** Create directories. Tier 1/

**file_mover** Move or rename files. Tier 2

**file_deleter** Delete files or directories. Always Tier 3. Tier 3

**git_tool** Git: status, log, diff, add, commit, push, pull,
branch.

```
Tier 1 read / Tier 2 write
```
**vscode_control** Open project/file, split terminal, launch
browser preview.

```
Tier 2
```
**everything_search** Fast file search via Everything SDK (NTFS
MFT).

```
Tier 1
```
**watchdog_listener** Monitor filesystem paths for changes.
Event-driven.

```
Tier 1
```
**process_manager** Start, stop, list processes. Kill = Tier 3. Tier 2/

**sqlite_query** Read-only queries to Kortex SQLite
database.

```
Tier 1
```
**sqlite_writer** Write to Kortex SQLite. Triggers async
brain.md + ChromaDB update.

```
Tier 2
```
**chromadb_retrieval** Semantic vector search in ChromaDB. Tier 1

**async_chromadb_upsert** Background embedding update. Never
blocks main flow.

```
Tier 1
```
**document_parser** Extract text from PDF, DOCX, XLSX, CSV,
TXT, Markdown.

```
Tier 1
```
**brain_file_reader** Read brain.md (async view — use
sqlite_query for current data).

```
Tier 1
```
**async_brain_writer** Regenerate brain.md from SQLite.
Background only.

```
Tier 1
```
**pattern_detector** Analyse terminal history for repeated
command sequences.

```
Tier 1
```
**result_evaluator** Compare task intent to execution result.
Returns quality score.

```
Tier 1
```
**mcp_caller** Route call to registered MCP server. Tier set
per MCP registration.

```
Per MCP
```

```
skill_runner Execute registered skill by ID with provided
inputs.
```
```
Per skill
```
```
http_client External HTTP requests. Always Tier 3. Tier 3
```
```
os_keychain Read/write credentials via Windows
Credential Manager.
```
```
Tier 2/
```
```
backup_manager Snapshot SQLite to backup file. Scheduled
or on-demand.
```
```
Tier 1
```
### SECTION 7 — KEY WORKFLOWS END TO END

### Workflow A — Cold Project Switch (The Demo Moment)

```
User: cd C:/Projects/user-api
```
1. Terminal integration detects cwd change
2. Intent Classifier [Python]: FAST PATH — project switch
3. SQLite lookup: SELECT * FROM projects WHERE root_path LIKE '%user-api%'
4. Project found → load record into LangGraph state
5. Kortex displays project card:
┌──────────────────────────────────────────────────────┐
│ KORTEX · user-api │
│ Last active: 21 days ago Deadline: 4 days │
│ Stack: FastAPI · PostgreSQL · Docker │
│ Open: 2 problems (1× P1 — JWT refresh bug) │
│ Last session: auth_router.py:47 — JWT decode logic │
│ → Suggested: resume from auth_router.py line 47 │
└──────────────────────────────────────────────────────┘
6. Memory Node: UPDATE projects SET last_active = NOW() [SQLite]
7. Async worker: brain.md regenerated
8. Audit log: context_switch recorded
Total time: ~200ms (SQLite read + display — no LLM invoked)


### Workflow B — Project Bootstrap

```
User: kortex create fastapi project called payments-service
```
1. Intent Classifier [Python]: FULL PATH — bootstrap intent
2. Planner Node [SLM — 1 inference pass]:
Outlines generates valid TaskPlan JSON:
{ intent: 'bootstrap', tasks: [9 steps], confidence: 0.94 }
3. Permission Engine: Tier 2 → session approval requested
'Create project at C:/Projects/payments-service — allow for this session?'
4. User confirms → session cache updated
5. Execution Node runs tasks in dependency order:
[1/9] Creating directory
[2/9] Initialising Poetry
[3/9] Installing FastAPI, uvicorn, pytest
[4/9] Scaffolding src/, tests/, docs/
[5/9] Applying Python .gitignore template
[6/9] Git init + initial commit
[7/9] Writing SQLite project record
[8/9] Opening VS Code
[9/9] Activating venv in terminal
6. Learning Node [async]: evaluates result, logs to audit
7. Memory Node: SQLite write → async brain.md generation
8. Kortex: 'payments-service ready · 9/9 complete'
Total time: ~30 seconds (1 LLM pass + sequential execution)

### Workflow C — Workflow Memory Capture

```
User runs 3 times across 2 days (within same project context):
pytest tests/ && ruff check src/ && git commit -am 'update' && git push
```
1. Learning Node [Python pattern detector]: sequence matched 3×
Filters passed: >1 command, <15min gaps, no unique args
2. Non-blocking suggestion displayed:
'Detected repeated sequence: test → lint → commit → push
Save as a named workflow? (y/name it / n/never ask again)'
3. User: 'safe-push'
4. Memory Node: INSERT INTO workflows (id, name, steps...) [SQLite]
5. Async worker: brain.md updated with new workflow entry

```
Next execution:
User: kortex run safe-push
```
1. Intent Classifier: FAST PATH — known workflow trigger
2. Workflow loaded from SQLite
3. Execution Node runs steps: test [auto] → lint [auto]
→ 'Commit message?' [user input] → commit [Tier 2, session cached]
→ push [Tier 2, session cached]
4. Learning Node: increments run_count in SQLite
Total time: ~100ms routing + actual command execution time


### Workflow D — Document RAG Query

```
User drops 'payments-spec-v3.pdf' into C:/Projects/payments-service/docs/
```
1. Watchdog detects new file [always running]
2. File & Knowledge Node triggered:
document_parser extracts text from PDF
Text chunked: 512 tokens, 50 token overlap
async_chromadb_upsert: embeddings stored [background, non-blocking]
Memory Node: SQLite updated with doc record

```
User: kortex ask 'what are the rate limiting requirements?'
```
1. Intent Classifier: MEDIUM PATH — RAG query
2. File & Knowledge Node:
chromadb_retrieval: top 3 chunks retrieved
SLM synthesises answer from chunks [1 inference pass]
Confidence: 0.81 → local answer sufficient
3. Response:
'100 req/min per API key, 429 + Retry-After on breach.
Burst: 150 req/min for 30 seconds.'
Source: payments-spec-v3.pdf — Section 3.2, page 7
4. Audit log: rag_query recorded

### Workflow E — MCP + Skill Execution

```
User: kortex review my latest PR
```
1. Intent Classifier: FULL PATH — skill trigger detected
2. Planner Node [SLM]: matches 'code-reviewer' skill
TaskPlan generated: { tasks: [fetch_pr, load_context, review, log_findings] }
3. Permission Engine: GitHub MCP read → Tier 2 → session approval
4. Execution Node:
mcp_caller: GitHub MCP fetches latest PR diff
file_reader: loads relevant source files
sqlite_query: loads code style notes from project record
5. SLM evaluates diff. Confidence: 0.61 → below threshold
6. API Gateway: sanitised diff (no raw code) + task → Claude API
7. API returns structured review findings
8. Learning Node [async]: findings logged to problems table as suggestions
9. Response: findings grouped by severity, sources cited
Total time: ~8 seconds (MCP fetch + API call)


### SECTION 8 — TECHNOLOGY STACK

**Component Technology Reason**

**Core daemon** Python 3.11+ Rich ecosystem, fastest LLM tooling,
team familiarity

**Agent orchestration** LangGraph State machine routing in Python —
no LLM decides control flow

**Constrained decoding** Outlines + Pydantic Schema enforcement at token level
— eliminates malformed JSON

**Local SLM runtime** Ollama + ollama-python Local-first, model-agnostic, consumer
hardware

**Default SLM model** qwen2.5:7b Best tool-calling reliability at 7B scale

**Primary storage** SQLite (WAL mode) via
SQLAlchemy

```
Single source of truth — ACID, zero
server, crash-safe
```
**Vector DB** ChromaDB (local, async view) Lightweight, Python-native, rebuilt
from SQLite on demand

**File watching** Watchdog (Python) Event-driven, reliable Windows
support, ~5MB RAM

**Fast file search** Everything SDK / Voidtools CLI NTFS MFT direct read — instant
full-disk search

**Document parsing** PyMuPDF + python-docx +
openpyxl

```
Best-in-class extraction, fully local
```
**Text embeddings** sentence-transformers (local) Local embedding generation — no
API calls for indexing

**Terminal integration** pywinpty + subprocess Windows native PTY — full terminal
control

**IDE control** VS Code CLI (code command) Simple, reliable, cross-platform

**Desktop UI** Textual (TUI) or Electron + React Decide at Tier 0 — Textual for speed,
Electron for judges

**OS keychain** keyring (Python) Windows Credential Manager — API
keys never in flat files

**Async HTTP** httpx Modern async client for API handoff
calls

**MCP client** mcp (Anthropic Python SDK) Official MCP implementation

**Sync abstraction** Configured folder path only Drive/Dropbox handles sync — zero
custom sync code


### SECTION 9 — ENGINEERING HARDENING DECISIONS

**Risk Mitigation**

**Data sync corruption
(three-way atomic write)**

```
SQLite is single source of truth. brain.md and ChromaDB are async
views. SQLite write failure = retry 3x then escalate. Async view
failures queue silently and retry. No corruption possible.
```
**SLM hallucinated JSON
breaking execution**

```
Outlines constrained decoding enforced at token generation level.
SLM physically cannot output JSON that violates the registered
Pydantic schema. No try/catch JSON parsing needed.
```
**Agent swarm latency (8
agents × LLM pass)**

```
Collapsed to 5 nodes. LangGraph Python edges handle routing —
zero LLM inference for control flow. Fast path skips Planner entirely
for known commands. Max 2 LLM passes for complex tasks.
```
**Resource throttling during
active development**

```
60-second model unload timer. ChromaDB lazy init. Watchdog and
Everything SDK are always-on but consume ~7MB RAM combined.
Zero VRAM when idle.
```
**Workflow pattern detector
false positives**

```
Exact sequence matching within project context only. Filters: min 2
commands, <15min gaps, excludes single-word and unique-arg
commands. Suggestion dismissed once = never shown again for that
pattern.
```
**SLM confidence below
threshold on critical tasks**

```
Confidence float in constrained TaskPlan output. Threshold
configurable per task category. Below threshold = API handoff with
sanitised payload. User informed of API call before it happens.
```
**SQLite corruption (only true
data loss scenario)**

```
WAL mode enabled (crash-safe). Daily backup snapshots to
{KORTEX_ROOT}/backups/. On restore: kortex restore reads
brain.md files and rebuilds SQLite.
```
**Morning brief notification
blindness**

```
Off by default. On-demand only via kortex brief. Opt-in auto-run on
startup via settings. Never auto-triggered without user enabling it.
```

### SECTION 10 — REFERENCES

1. Agentic AI Market Size & Growth

McKinsey & Company — *The State of AI in 2025

https://www.mckinsey.com/capabilities/quantumblack/our-insights/the-state-of-ai

2. Developer Context Switching Cost

GitLab — 2024 Global DevSecOps Report

https://about.gitlab.com/developer-survey/

3. MCP Adoption & Growth Statistics

Anthropic — *Model Context Protocol Documentation*

https://docs.anthropic.com/en/docs/agents-and-tools/mcp

4. Local/Self-Hosted AI for Enterprise

CNCF — Cloud Native AI Whitepaper 2025

https://www.cncf.io/reports/cloud-native-ai-whitepaper/

5. Agentic AI Enterprise Adoption

Deloitte — Now Decides Next: Insights from the Leading Edge of AI Adoption

https://www.deloitte.com/us/en/insights/focus/cognitive-technologies/state-of-ai-and-intelligent-automati
on-in-business-survey.html

6. Small Language Models & On-Device AI

Microsoft Research — *Phi-3 Technical Report: A Capable Language Model Locally on Your Phone*

https://arxiv.org/abs/2404.14219

7. AI Developer Productivity Research

GitHub — *The Impact of AI on Developer Productivity: Evidence from GitHub Copilot*

https://arxiv.org/abs/2302.06590

8. Multi-Agent Systems & Workflow Automation

Stanford HAI — AI Index Report 2025

https://aiindex.stanford.edu/report/


