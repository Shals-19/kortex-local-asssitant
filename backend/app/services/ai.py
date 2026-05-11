import json
from typing import Any

import httpx

from app.config import get_settings
from app.schemas import WorkflowCommand


class AIService:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def generate(self, prompt: str, system_prompt: str = "", temperature: float = 0.2) -> str:
        payload = {
            "model": self.settings.ollama_model,
            "prompt": prompt,
            "system": system_prompt,
            "stream": False,
            "options": {"temperature": temperature, "num_ctx": 32768},
        }
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(f"{self.settings.ollama_base_url}/api/generate", json=payload)
                response.raise_for_status()
                return response.json().get("response", "").strip()
        except Exception:
            return self.offline_response(prompt, system_prompt)

    async def embed(self, text: str) -> list[float] | None:
        """Embed a single text via Ollama /api/embeddings (single-input only per PRD)."""
        payload = {"model": self.settings.ollama_embed_model, "prompt": text}
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(f"{self.settings.ollama_base_url}/api/embeddings", json=payload)
                response.raise_for_status()
                return response.json().get("embedding")
        except Exception:
            return None

    async def embed_many(self, chunks: list[str]) -> list[list[float]]:
        """Embed texts one at a time — Ollama /api/embeddings is single-input only."""
        embeddings: list[list[float]] = []
        for chunk in chunks:
            vector = await self.embed(chunk)
            embeddings.append(vector or [])
        return embeddings

    def offline_response(self, prompt: str, system_prompt: str = "") -> str:
        if "WORKFLOW_JSON" in prompt:
            return json.dumps(
                {
                    "name": "generated_workflow",
                    "description": "Offline fallback workflow. Start Ollama for project-tailored generation.",
                    "commands": [
                        {"step": 1, "cmd": "npm install", "on_fail": "abort"},
                        {"step": 2, "cmd": "npm test", "on_fail": "abort"},
                        {"step": 3, "cmd": "npm run build", "on_fail": "abort"},
                    ],
                }
            )
        if "COGNITION_REPORT_JSON" in prompt:
            return json.dumps(
                {
                    "completion_percentage": 35,
                    "implemented": ["Project shell and database records are available."],
                    "missing": ["Run Ollama and ChromaDB for grounded cognition over uploaded code."],
                    "technical_debt": [{"severity": "medium", "item": "Cognition is using offline fallback text."}],
                    "next_steps": [{"priority": "high", "item": "Upload project files and trigger analysis again."}],
                }
            )
        summary = prompt.strip().splitlines()[-1][:240]
        return (
            f"I am running in offline fallback mode because Ollama is unavailable. "
            f"I saved your message and can answer from local project metadata. "
            f"Last request: {summary}"
        )

    async def chat(self, personality_prompt: str, project_context: str, retrieved_context: str, history: str, user_message: str) -> str:
        prompt = "\n\n".join(
            [
                "Project context:",
                project_context,
                "Retrieved context:",
                retrieved_context or "No retrieved chunks available.",
                "Recent chat:",
                history or "No recent messages.",
                "User message:",
                user_message,
            ]
        )
        return await self.generate(prompt, personality_prompt, temperature=0.3)

    async def workflow(self, project_context: str, instruction: str) -> dict[str, Any]:
        prompt = f"""WORKFLOW_JSON
Create valid JSON for a developer workflow using this schema:
{{"name": "string (snake_case)", "description": "string", "commands": [{{"step": number, "cmd": "string", "on_fail": "abort|continue|report"}}]}}

Project:
{project_context}

Instruction:
{instruction}

Respond with ONLY the JSON object. No preamble, no explanation, no markdown fences."""
        raw = await self.generate(prompt, temperature=0.1)
        try:
            data = json.loads(raw)
            # Validate commands against the WorkflowCommand schema
            data["commands"] = [WorkflowCommand(**item).model_dump() for item in data.get("commands", [])]
            return data
        except Exception:
            return json.loads(self.offline_response("WORKFLOW_JSON"))

    async def cognition(self, project_context: str) -> dict[str, Any]:
        prompt = f"""COGNITION_REPORT_JSON
Return JSON with completion_percentage, implemented, missing, technical_debt, and next_steps.
Base the report only on this local project context:
{project_context}"""
        raw = await self.generate(prompt, temperature=0.2)
        try:
            return json.loads(raw)
        except Exception:
            return json.loads(self.offline_response("COGNITION_REPORT_JSON"))


ai_service = AIService()
