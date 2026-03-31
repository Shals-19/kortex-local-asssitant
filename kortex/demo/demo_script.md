# KORTEX Demo Script

**Purpose**: Demonstrate key KORTEX capabilities in a live demo setting.

**Total Duration**: ~10 minutes

---

## Setup (Pre-Demo)

Before starting the demo, ensure:

```bash
# 1. Services are running
docker-compose ps

# 2. Model is loaded
curl http://localhost:11434/api/tags | jq '.models[] | select(.name=="qwen2.5:7b")'

# 3. Test project exists
ls ~/demo-project

# 4. Terminal is clean
clear
```

---

## Demo 1: Cold Project Switch (<200ms) ⚡

**Goal**: Show instant context switching with zero latency.

**Script**:

```bash
# Current location: ~
pwd
# Output: /home/user

# Switch to project
cd ~/demo-project

# KORTEX auto-detects and displays project card instantly
```

**Expected Output**:
```
╭─────────────────────────────────────────────╮
│ Project: demo-project                        │
│ Stack: Python (FastAPI + PostgreSQL)        │
│ Status: 2 active problems, 1 workflow        │
│ Last: 5 minutes ago                          │
│ Files: 247 | LOC: 12,384                     │
╰─────────────────────────────────────────────╯

⏱️  Context switch: 147ms
```

**Talking Points**:
- Sub-200ms target achieved (147ms)
- No cloud latency - fully local
- Project awareness is automatic
- Shows active problems and workflows at a glance

---

## Demo 2: Workflow Capture 🔄

**Goal**: Demonstrate automatic workflow pattern detection.

**Script**:

```bash
# Scenario: Developer repeatedly runs same commands

# First time
git add .
git commit -m "feat: add user auth"
git push origin main

# Second time (different feature)
git add .
git commit -m "feat: add rate limiting"
git push origin main

# Third time (KORTEX detects pattern)
git add .
git commit -m "feat: add logging"
git push origin main
```

**Expected Output** (after 3rd occurrence):
```
💡 Workflow Pattern Detected!

   Name: safe-push
   Commands:
     1. git add .
     2. git commit -m "<message>"
     3. git push origin main
   
   Occurrences: 3
   
   Save as workflow? [y/n]
```

**User Input**: `y`

**KORTEX Response**:
```
✓ Workflow "safe-push" saved

Run anytime with: kortex run safe-push
```

**Now demonstrate saved workflow**:

```bash
# Make a change
echo "# New feature" >> README.md

# Run the saved workflow
kortex run safe-push --message "docs: update README"
```

**Expected Output**:
```
🚀 Executing workflow: safe-push

   ✓ git add . (0.1s)
   ✓ git commit -m "docs: update README" (0.2s)
   ✓ git push origin main (1.3s)

   Total: 1.6s
```

**Talking Points**:
- KORTEX learns your patterns automatically
- No manual configuration needed
- Workflows can be parameterized (e.g., commit message)
- Saves time on repetitive tasks

---

## Demo 3: RAG Query with Source Citations 📚

**Goal**: Show local RAG capabilities with cited sources.

**Setup**: Ensure demo project has indexed documentation.

**Script**:

```bash
# Ask a technical question
kortex ask "what are the rate limiting requirements for the API?"
```

**Expected Output**:
```
🤖 JARVIS

At your service, Sir. Based on the project documentation:

The API implements rate limiting with the following requirements:

• 100 requests per minute per user
• 1,000 requests per hour per organization
• 429 status code returned when limit exceeded
• Rate limit headers included in all responses:
  - X-RateLimit-Limit
  - X-RateLimit-Remaining
  - X-RateLimit-Reset

The implementation uses Redis for distributed rate limiting across
multiple API instances, with a sliding window algorithm to ensure
fair distribution.

📎 Sources:
   1. docs/api/rate-limiting.md (relevance: 0.98)
   2. docs/architecture/redis-config.md (relevance: 0.87)
   3. src/middleware/rate_limiter.py (relevance: 0.76)

⏱️  Query time: 1.2s
```

**Follow-up question**:

```bash
# Ask a follow-up to test memory
kortex ask "what happens when the limit is exceeded?"
```

**Expected Output**:
```
🤖 JARVIS

As I mentioned previously, when the rate limit is exceeded, the API
returns a 429 status code. Additionally:

• Response includes Retry-After header with seconds until reset
• Error message: "Rate limit exceeded. Please try again later."
• No request is processed (rejected before reaching handler)
• Client libraries should implement exponential backoff

📎 Sources:
   1. docs/api/rate-limiting.md (relevance: 0.95)

⏱️  Query time: 0.8s (cached context)
```

**Talking Points**:
- RAG uses ChromaDB for vector search
- Sources are always cited (transparency)
- Context is maintained across questions
- Faster on follow-ups due to caching
- 100% local - no OpenAI/Anthropic API calls

---

## Demo 4: Undo Operation ↩️

**Goal**: Show rollback capability for safety.

**Script**:

```bash
# Log a problem
kortex problem "JWT tokens expire silently" --priority P1

# KORTEX confirms
```

**Expected Output**:
```
✓ Problem logged: JWT tokens expire silently (P1)
  ID: prob-9f8a7b6c
```

**Continue**:

```bash
# Check problems
kortex problems
```

**Expected Output**:
```
Active Problems (1):

P1 │ prob-9f8a7b6c │ JWT tokens expire silently
   │ Created: 2 minutes ago
```

**Now demonstrate undo**:

```bash
# Oops, wrong priority - let's undo
kortex undo
```

**Expected Output**:
```
↩️  Undoing: Create problem "JWT tokens expire silently"

   ✓ Problem prob-9f8a7b6c removed
   
   Undo stack: 5 operations available
```

**Verify**:

```bash
# Check problems again
kortex problems
```

**Expected Output**:
```
Active Problems (0):

No active problems. Great work!
```

**Show undo history**:

```bash
kortex undo --list
```

**Expected Output**:
```
Undo History (last 24 hours):

1. ✓ Create problem "JWT tokens expire silently" [UNDONE]
   2 minutes ago

2. Register project "demo-project"
   1 hour ago

3. Run workflow "safe-push"
   2 hours ago

4. Ask query "what are the rate limiting requirements?"
   3 hours ago

5. Update project permissions (file_ops: ask → auto)
   5 hours ago

Undo retention: 24 hours
```

**Talking Points**:
- Safety net for mistakes
- 24-hour retention window
- Can undo any operation
- Full history available
- Atomic rollback (no partial states)

---

## Demo 5: AI Personality Switch 🤖

**Goal**: Show different AI personalities in action.

**Script**:

```bash
# Current personality: JARVIS (default)
kortex ask "what's the project status?"
```

**Expected Output**:
```
🤖 JARVIS

At your service, Sir.

The project is in excellent condition:
• All tests passing (247/247)
• 2 workflows automated
• No critical problems
• Last updated: 5 minutes ago

Shall I provide more details on any particular aspect?
```

**Switch to FRIDAY**:

```bash
kortex personality set friday
kortex ask "what's the project status?"
```

**Expected Output**:
```
🤖 FRIDAY

On it, boss!

Project's looking good:
• Tests: All green ✓
• Workflows: 2 ready to roll
• Problems: None (you're on fire!)
• Last touch: 5 mins back

Need me to dig deeper into anything?
```

**Switch to EDITH**:

```bash
kortex personality set edith
kortex ask "what's the project status?"
```

**Expected Output**:
```
🤖 EDITH

[SYSTEM ONLINE]

PROJECT STATUS REPORT:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• TEST SUITE: 247/247 OPERATIONAL
• AUTOMATION: 2 WORKFLOWS ACTIVE
• THREAT LEVEL: NONE DETECTED
• LAST UPDATE: T-00:05:00

TACTICAL RECOMMENDATION: MAINTAIN CURRENT COURSE

[REPORT COMPLETE]
```

**Switch back**:

```bash
kortex personality set jarvis
```

**Talking Points**:
- Personality is per-project configurable
- Affects all interactions (queries, confirmations, errors)
- Doesn't change functionality, only presentation
- Can create custom personalities
- Useful for team preferences or fun

---

## Demo 6: Permission System 🔒

**Goal**: Show 3-tier permission control.

**Script**:

```bash
# Check current permissions
kortex permissions
```

**Expected Output**:
```
Project Permissions: demo-project

File Operations:      AUTO ✓
Git Operations:       ASK  ?
Database Operations:  NEVER ✗
Network Operations:   ASK  ?

Modes:
• AUTO  - Execute immediately (no prompts)
• ASK   - Prompt for approval before executing
• NEVER - Block all operations (read-only)
```

**Demonstrate ASK mode**:

```bash
# Try to push to git (currently set to ASK)
kortex run git-push
```

**Expected Output**:
```
⚠️  Permission Required

   Operation: git push origin main
   Category: Git Operations (ASK mode)
   
   Files to be pushed:
   • src/auth.py (+42, -12)
   • tests/test_auth.py (+89, -5)
   
   Allow this operation? [y/n/always]
```

**User Input**: `y`

**KORTEX Response**:
```
✓ Permission granted

🚀 Executing: git push origin main
   
   ✓ Pushed 2 commits to origin/main (1.2s)
```

**Change permission level**:

```bash
# Set git operations to AUTO
kortex permissions set git-ops auto
```

**Expected Output**:
```
✓ Updated: Git Operations → AUTO

  Future git operations will execute immediately without prompts.
  
  Revert with: kortex permissions set git-ops ask
```

**Talking Points**:
- Granular control over operation types
- Default is ASK for safety
- Can set to AUTO for trusted workflows
- NEVER mode for read-only projects
- Permission changes are logged in undo stack

---

## Demo 7: Performance Comparison 📊

**Goal**: Show FAST vs MEDIUM vs FULL routing paths.

**Script**:

```bash
# FAST path: Direct SQLite lookup (<50ms)
time kortex projects
```

**Expected Output**:
```
Projects (3):

1. demo-project      [ACTIVE]
2. api-backend       
3. frontend-app      

⏱️  Query time: 32ms [FAST PATH]

real    0m0.032s
```

**MEDIUM path: Single LLM pass (1-3s)**:

```bash
# Simple question requiring LLM
time kortex ask "how many files are in this project?"
```

**Expected Output**:
```
🤖 JARVIS

The project contains 247 files across the following categories:
• Python source: 89 files
• Tests: 67 files
• Configuration: 12 files
• Documentation: 34 files
• Other: 45 files

⏱️  Query time: 1.4s [MEDIUM PATH - 1 LLM call]

real    0m1.423s
```

**FULL path: Max 2 LLM passes (5-15s)**:

```bash
# Complex question requiring planning + execution
time kortex ask "analyze the authentication flow and identify potential security issues"
```

**Expected Output**:
```
🤖 JARVIS

[LLM Pass 1: Planning analysis]
I'll examine the authentication implementation across multiple files...

[LLM Pass 2: Security analysis]
Based on my review, I've identified the following:

✓ Secure Implementations:
  • Password hashing uses bcrypt with proper salt
  • JWT tokens include expiration
  • CSRF protection enabled

⚠️  Potential Issues:
  1. JWT refresh tokens never expire (src/auth/jwt.py:87)
  2. Rate limiting not applied to login endpoint (src/api/auth.py:42)
  3. Password reset tokens use predictable generation (src/auth/reset.py:56)

📎 Sources:
   1. src/auth/jwt.py
   2. src/auth/reset.py
   3. src/api/auth.py
   4. docs/security/authentication.md

⏱️  Query time: 8.7s [FULL PATH - 2 LLM calls]

real    0m8.742s
```

**Talking Points**:
- Smart routing minimizes LLM calls
- Simple queries use cached data (FAST)
- Most questions need only 1 LLM pass (MEDIUM)
- Complex analysis limited to 2 passes (FULL)
- Enforced limit prevents runaway costs/latency

---

## Wrap-Up & Q&A

**Key Takeaways**:

1. **Speed**: Sub-200ms context switching, local-first architecture
2. **Intelligence**: Workflow capture, RAG, pattern detection
3. **Safety**: Undo stack, permission system, sandboxed execution
4. **Flexibility**: AI personalities, custom workflows
5. **Cost**: Zero API costs, no recurring fees

**Technical Highlights**:

- 5-node LangGraph with smart routing
- SQLite WAL for fast persistence
- ChromaDB for local vector search
- Multi-stage Docker builds (optimized)
- E2E test coverage for critical paths

**Questions to Anticipate**:

**Q**: Can I use a different LLM?
**A**: Yes, supports any Ollama model or OpenAI-compatible API.

**Q**: What about larger projects?
**A**: Tested up to 100k files. ChromaDB handles large codebases well.

**Q**: Can I use this for teams?
**A**: Currently single-user. Team sync is on roadmap.

**Q**: What about non-Python projects?
**A**: Stack-agnostic. Works with any language/framework.

**Q**: How much does it cost to run?
**A**: Zero recurring costs. One-time hardware (8GB+ RAM recommended).

---

## Demo Environment Cleanup

```bash
# Stop services
docker-compose down

# Remove demo data
rm -rf ~/demo-project/.kortex

# Reset database
docker volume rm kortex-data
```

---

**End of Demo Script**
