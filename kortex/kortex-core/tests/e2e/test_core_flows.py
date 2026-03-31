"""
E2E tests for KORTEX critical workflows
Tests: project switch, workflow capture, RAG query, undo operation
"""
import pytest
import time
from httpx import AsyncClient
from kortex.main import app


@pytest.mark.asyncio
async def test_project_switch_flow():
    """Test cold project switch completes in <200ms"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        # Register project
        response = await client.post("/api/projects", json={
            "name": "test-project",
            "root_path": "/test/project",
            "stack": "python"
        })
        assert response.status_code == 200
        project = response.json()
        project_id = project["id"]
        
        # Switch to project (should be fast - target <200ms)
        start = time.perf_counter()
        response = await client.get(f"/api/projects/{project_id}")
        elapsed_ms = (time.perf_counter() - start) * 1000
        
        assert response.status_code == 200
        assert elapsed_ms < 200, f"Project switch took {elapsed_ms:.2f}ms, expected <200ms"
        
        # Verify project card is returned
        project_data = response.json()
        assert project_data["name"] == "test-project"
        assert project_data["stack"] == "python"


@pytest.mark.asyncio
async def test_workflow_capture_flow():
    """Test workflow pattern detection and execution"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        # Register project
        response = await client.post("/api/projects", json={
            "name": "workflow-test",
            "root_path": "/test/workflow",
            "stack": "python"
        })
        assert response.status_code == 200
        project = response.json()
        project_id = project["id"]
        
        # Log repeated commands to trigger workflow detection
        commands = [
            "git add .",
            "git commit -m 'feat: add feature'",
            "git push origin main"
        ]
        
        for _ in range(3):  # Repeat 3 times to trigger pattern detection
            for cmd in commands:
                await client.post(f"/api/projects/{project_id}/commands", json={
                    "command": cmd,
                    "timestamp": time.time()
                })
        
        # Check if workflow was captured
        response = await client.get(f"/api/projects/{project_id}/workflows")
        assert response.status_code == 200
        workflows = response.json()
        
        # Should have detected "safe-push" workflow
        workflow_names = [w["name"] for w in workflows]
        assert any("push" in name.lower() for name in workflow_names), \
            "Expected workflow pattern to be detected"
        
        # Execute the workflow
        workflow_id = workflows[0]["id"]
        response = await client.post(f"/api/workflows/{workflow_id}/execute")
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_rag_query_flow():
    """Test RAG query with ChromaDB vector search"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        # Register project with documents
        response = await client.post("/api/projects", json={
            "name": "rag-test",
            "root_path": "/test/rag",
            "stack": "python"
        })
        assert response.status_code == 200
        project = response.json()
        project_id = project["id"]
        
        # Upload a document to index
        doc_content = """
        Authentication System Documentation
        
        Our API uses JWT tokens for authentication.
        Tokens expire after 24 hours.
        Rate limiting: 100 requests per minute per user.
        """
        
        response = await client.post(f"/api/projects/{project_id}/documents", json={
            "name": "auth_docs.md",
            "content": doc_content
        })
        assert response.status_code == 200
        
        # Wait for indexing
        await client.post(f"/api/projects/{project_id}/index")
        
        # Query the RAG system
        response = await client.post(f"/api/projects/{project_id}/ask", json={
            "question": "What are the rate limiting requirements?"
        })
        assert response.status_code == 200
        result = response.json()
        
        # Verify response contains relevant information
        assert "answer" in result
        assert "sources" in result
        assert "100 requests per minute" in result["answer"].lower() or \
               "rate" in result["answer"].lower(), \
               "RAG should return rate limiting info"
        
        # Verify sources are cited
        assert len(result["sources"]) > 0, "Should cite sources"
        assert any("auth_docs.md" in s["name"] for s in result["sources"]), \
               "Should cite the auth documentation"


@pytest.mark.asyncio
async def test_undo_operation():
    """Test undo stack for rollback operations"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        # Register project
        response = await client.post("/api/projects", json={
            "name": "undo-test",
            "root_path": "/test/undo",
            "stack": "python"
        })
        assert response.status_code == 200
        project = response.json()
        project_id = project["id"]
        
        # Log a problem
        response = await client.post(f"/api/projects/{project_id}/problems", json={
            "title": "JWT tokens expire silently",
            "priority": "P1",
            "description": "Users are logged out without warning"
        })
        assert response.status_code == 200
        problem = response.json()
        problem_id = problem["id"]
        
        # Verify problem exists
        response = await client.get(f"/api/projects/{project_id}/problems/{problem_id}")
        assert response.status_code == 200
        
        # Undo the problem creation
        response = await client.post("/api/undo")
        assert response.status_code == 200
        
        # Verify problem was removed
        response = await client.get(f"/api/projects/{project_id}/problems/{problem_id}")
        assert response.status_code == 404, "Problem should be removed after undo"
        
        # Verify undo history
        response = await client.get("/api/undo/history")
        assert response.status_code == 200
        history = response.json()
        assert len(history) > 0, "Should have undo history"


@pytest.mark.asyncio
async def test_permission_system():
    """Test 3-tier permission system (Ask/Approve/Auto)"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        # Register project with default permissions
        response = await client.post("/api/projects", json={
            "name": "permission-test",
            "root_path": "/test/permissions",
            "stack": "python"
        })
        assert response.status_code == 200
        project = response.json()
        project_id = project["id"]
        
        # Set file operations to "Ask" mode
        response = await client.patch(f"/api/projects/{project_id}/permissions", json={
            "file_operations": "ask"
        })
        assert response.status_code == 200
        
        # Attempt file operation (should require approval)
        response = await client.post(f"/api/projects/{project_id}/files/write", json={
            "path": "/test/permissions/test.txt",
            "content": "test"
        })
        assert response.status_code == 202, "Should return 202 Accepted (pending approval)"
        
        # Set to "Auto" mode
        response = await client.patch(f"/api/projects/{project_id}/permissions", json={
            "file_operations": "auto"
        })
        assert response.status_code == 200
        
        # Attempt file operation (should execute immediately)
        response = await client.post(f"/api/projects/{project_id}/files/write", json={
            "path": "/test/permissions/test2.txt",
            "content": "test auto"
        })
        assert response.status_code == 200, "Should execute immediately in auto mode"


@pytest.mark.asyncio
async def test_ai_personality_switch():
    """Test AI personality switching (JARVIS, FRIDAY, EDITH)"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        # Register project
        response = await client.post("/api/projects", json={
            "name": "personality-test",
            "root_path": "/test/personality",
            "stack": "python"
        })
        assert response.status_code == 200
        project = response.json()
        project_id = project["id"]
        
        # Set personality to JARVIS
        response = await client.patch(f"/api/projects/{project_id}/personality", json={
            "personality": "jarvis"
        })
        assert response.status_code == 200
        
        # Ask a question and verify personality in response
        response = await client.post(f"/api/projects/{project_id}/ask", json={
            "question": "What is the project status?"
        })
        assert response.status_code == 200
        result = response.json()
        # JARVIS should have formal British tone
        assert "sir" in result["answer"].lower() or "at your service" in result["answer"].lower()
        
        # Switch to FRIDAY
        response = await client.patch(f"/api/projects/{project_id}/personality", json={
            "personality": "friday"
        })
        assert response.status_code == 200
        
        # Ask another question
        response = await client.post(f"/api/projects/{project_id}/ask", json={
            "question": "What is the project status?"
        })
        assert response.status_code == 200
        result = response.json()
        # FRIDAY should have casual Irish tone
        assert "boss" in result["answer"].lower() or "on it" in result["answer"].lower()


@pytest.mark.asyncio
async def test_performance_benchmarks():
    """Performance benchmarks for critical paths"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        # FAST path: SQLite lookup (<50ms)
        start = time.perf_counter()
        response = await client.get("/api/projects")
        elapsed_ms = (time.perf_counter() - start) * 1000
        assert response.status_code == 200
        assert elapsed_ms < 50, f"FAST path took {elapsed_ms:.2f}ms, expected <50ms"
        
        # MEDIUM path: Single LLM pass (1-3s target)
        response = await client.post("/api/projects", json={
            "name": "perf-test",
            "root_path": "/test/perf",
            "stack": "python"
        })
        project_id = response.json()["id"]
        
        start = time.perf_counter()
        response = await client.post(f"/api/projects/{project_id}/ask", json={
            "question": "What files exist in this project?"
        })
        elapsed_s = time.perf_counter() - start
        assert response.status_code == 200
        assert elapsed_s < 3, f"MEDIUM path took {elapsed_s:.2f}s, expected <3s"
