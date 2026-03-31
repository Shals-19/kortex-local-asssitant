"""
API Gateway for external LLM calls when local confidence is low.
Phase 4 Intelligence: p4-api-handoff
"""

from typing import Optional, Any
import httpx
import os
from .schemas import TaskPlan


class APIGateway:
    """Handles API calls when confidence is low"""
    
    def __init__(self):
        self.api_key = os.getenv("ANTHROPIC_API_KEY")
        self.enabled = os.getenv("API_HANDOFF_ENABLED", "false").lower() == "true"
        self.base_url = "https://api.anthropic.com/v1/messages"
        
    async def should_use_api(self, confidence: float, task_type: str) -> bool:
        """Determine if API should be used"""
        if not self.enabled or not self.api_key:
            return False
        
        threshold = float(os.getenv("API_CONFIDENCE_THRESHOLD", "0.70"))
        return confidence < threshold
        
    async def sanitize_data(self, data: dict) -> dict:
        """Remove sensitive info before API call"""
        sanitized = data.copy()
        
        # Remove file paths, code content, credentials
        sensitive_keys = [
            'file_path', 'file_content', 'code', 'credentials', 
            'api_key', 'password', 'token', 'secret', 'private_key'
        ]
        
        for key in sensitive_keys:
            sanitized.pop(key, None)
            
        # Redact file paths in nested structures
        if 'context' in sanitized and isinstance(sanitized['context'], dict):
            for key in list(sanitized['context'].keys()):
                if any(s in key.lower() for s in ['path', 'file', 'dir']):
                    sanitized['context'][key] = "[REDACTED]"
                    
        return sanitized
        
    async def call_api(
        self, 
        prompt: str, 
        system: Optional[str] = None,
        max_tokens: int = 4096
    ) -> dict:
        """Call external API (Anthropic Claude)"""
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY not set")
            
        async with httpx.AsyncClient(timeout=60.0) as client:
            payload = {
                "model": "claude-3-5-sonnet-20241022",
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}]
            }
            
            if system:
                payload["system"] = system
                
            response = await client.post(
                self.base_url,
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json"
                },
                json=payload
            )
            
            response.raise_for_status()
            return response.json()
            
    async def get_plan_with_api(
        self, 
        task_description: str, 
        context: Optional[dict] = None
    ) -> dict:
        """Get task plan from API when local model confidence is low"""
        # Sanitize context before sending
        safe_context = await self.sanitize_data(context or {})
        
        system_prompt = """You are KORTEX, a local-first AI development assistant.
Generate a structured task plan with clear steps and tool calls.
Return JSON with: steps (list of {description, tool, confidence})."""
        
        user_prompt = f"""Task: {task_description}

Context: {safe_context}

Generate a detailed execution plan."""
        
        result = await self.call_api(user_prompt, system_prompt)
        
        # Extract content from Claude response
        if "content" in result and len(result["content"]) > 0:
            content = result["content"][0]
            if content.get("type") == "text":
                return {"plan": content.get("text", "")}
                
        return {"plan": ""}


# Global singleton
api_gateway = APIGateway()
