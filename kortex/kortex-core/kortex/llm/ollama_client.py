"""
Ollama Client for KORTEX

Provides async interface to Ollama API with:
- Health checks on startup
- Lazy loading (no load until first request)
- Streaming and non-streaming generation
- JSON-constrained output support
- **Personality system integration (brain.md super-prompt)**
"""

import ollama
from typing import Optional, AsyncIterator, Dict, Any, List
import logging

logger = logging.getLogger(__name__)


class OllamaClient:
    """Async client for Ollama API"""
    
    DEFAULT_HOST = "http://localhost:11434"
    DEFAULT_MODEL = "qwen2.5:7b"
    
    def __init__(
        self, 
        host: str = DEFAULT_HOST, 
        model: str = DEFAULT_MODEL,
        default_temperature: float = 0.7
    ):
        """
        Initialize Ollama client.
        
        Args:
            host: Ollama server URL (default: http://localhost:11434)
            model: Model name to use (default: qwen2.5:7b)
            default_temperature: Default sampling temperature
        """
        self.host = host
        self.model = model
        self.default_temperature = default_temperature
        self._client = ollama.AsyncClient(host=host)
        
    async def health_check(self) -> bool:
        """
        Check if Ollama is running and model is available.
        
        Returns:
            True if Ollama is healthy and model exists, False otherwise
        """
        try:
            models = await self._client.list()
            model_base = self.model.split(':')[0]
            available = any(
                m.get('name', '').startswith(model_base) 
                for m in models.get('models', [])
            )
            if available:
                logger.debug(f"Health check passed: {self.model} available")
            else:
                logger.warning(f"Model {self.model} not found in Ollama")
            return available
        except Exception as e:
            logger.error(f"Ollama health check failed: {e}")
            return False
            
    async def list_models(self) -> List[str]:
        """List all available models in Ollama."""
        try:
            models = await self._client.list()
            return [m.get('name', '') for m in models.get('models', [])]
        except Exception as e:
            logger.error(f"Failed to list models: {e}")
            return []
            
    async def generate(
        self, 
        prompt: str, 
        system: Optional[str] = None,
        personality_preset: Optional[str] = None,
        brain_context: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stop: Optional[List[str]] = None
    ) -> str:
        """
        Generate completion (non-streaming).
        
        Args:
            prompt: User prompt
            system: Optional system prompt
            personality_preset: Personality ID (jarvis, friday, edith, neutral)
            brain_context: Content from brain.md to inject as context
            temperature: Sampling temperature (uses default if not specified)
            max_tokens: Maximum tokens to generate
            stop: Stop sequences
            
        Returns:
            Generated text response
        """
        # Build enhanced system prompt with personality + brain context
        enhanced_system = self._build_enhanced_system_prompt(
            base_system=system,
            personality_preset=personality_preset,
            brain_context=brain_context
        )
        
        messages = self._build_messages(prompt, enhanced_system)
        options = self._build_options(temperature, max_tokens, stop)
        
        try:
            response = await self._client.chat(
                model=self.model,
                messages=messages,
                options=options
            )
            content = response.get('message', {}).get('content', '')
            logger.debug(f"Generated {len(content)} chars")
            return content
        except Exception as e:
            logger.error(f"Generation failed: {e}")
            raise
            
    async def generate_stream(
        self, 
        prompt: str, 
        system: Optional[str] = None,
        personality_preset: Optional[str] = None,
        brain_context: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> AsyncIterator[str]:
        """
        Stream generation token by token.
        
        Args:
            prompt: User prompt
            system: Optional system prompt
            personality_preset: Personality ID (jarvis, friday, edith, neutral)
            brain_context: Content from brain.md to inject as context
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            
        Yields:
            Generated text chunks
        """
        # Build enhanced system prompt with personality + brain context
        enhanced_system = self._build_enhanced_system_prompt(
            base_system=system,
            personality_preset=personality_preset,
            brain_context=brain_context
        )
        messages = self._build_messages(prompt, system)
        options = self._build_options(temperature, max_tokens)
        
        try:
            stream = await self._client.chat(
                model=self.model,
                messages=messages,
                options=options,
                stream=True
            )
            async for chunk in stream:
                content = chunk.get('message', {}).get('content', '')
                if content:
                    yield content
        except Exception as e:
            logger.error(f"Stream generation failed: {e}")
            raise
            
    async def generate_with_context(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """
        Generate with full message history (for multi-turn conversations).
        
        Args:
            messages: List of {"role": "user"|"assistant"|"system", "content": "..."}
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            
        Returns:
            Generated text response
        """
        options = self._build_options(temperature, max_tokens)
        
        try:
            response = await self._client.chat(
                model=self.model,
                messages=messages,
                options=options
            )
            return response.get('message', {}).get('content', '')
        except Exception as e:
            logger.error(f"Contextual generation failed: {e}")
            raise
            
    async def generate_json(
        self, 
        prompt: str, 
        schema: Optional[dict] = None,
        system: Optional[str] = None,
        personality_preset: Optional[str] = None,
        brain_context: Optional[str] = None
    ) -> dict:
        """
        Generate JSON-constrained output.
        
        Note: This method provides basic JSON generation. For strict schema
        enforcement, use ConstrainedDecoder with Outlines.
        
        Args:
            prompt: User prompt
            schema: Optional JSON schema hint (for prompt engineering)
            system: Optional system prompt
            personality_preset: Personality ID (jarvis, friday, edith, neutral)
            brain_context: Content from brain.md to inject
            
        Returns:
            Parsed JSON dict
        """
        json_system = system or "You are a helpful assistant that responds only in valid JSON."
        if schema:
            json_system += f"\n\nRespond with JSON matching this schema:\n{schema}"
        
        # Build enhanced system prompt with personality + brain context
        enhanced_system = self._build_enhanced_system_prompt(
            base_system=json_system,
            personality_preset=personality_preset,
            brain_context=brain_context
        )
            
        messages = self._build_messages(prompt, enhanced_system)
        
        try:
            response = await self._client.chat(
                model=self.model,
                messages=messages,
                format="json",
                options={"temperature": 0.3}  # Lower temp for structured output
            )
            content = response.get('message', {}).get('content', '{}')
            import json
            return json.loads(content)
        except Exception as e:
            logger.error(f"JSON generation failed: {e}")
            raise
            
    async def embed(self, text: str) -> List[float]:
        """
        Generate embeddings for text.
        
        Args:
            text: Text to embed
            
        Returns:
            Embedding vector
        """
        try:
            response = await self._client.embeddings(
                model=self.model,
                prompt=text
            )
            return response.get('embedding', [])
        except Exception as e:
            logger.error(f"Embedding failed: {e}")
            raise
            
    def _build_messages(
        self, 
        prompt: str, 
        system: Optional[str] = None
    ) -> List[Dict[str, str]]:
        """Build message list for chat API."""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return messages
        
    def _build_options(
        self,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stop: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Build options dict for Ollama API."""
        options = {
            "temperature": temperature if temperature is not None else self.default_temperature
        }
        if max_tokens:
            options["num_predict"] = max_tokens
        if stop:
            options["stop"] = stop
        return options
    
    def _build_enhanced_system_prompt(
        self,
        base_system: Optional[str] = None,
        personality_preset: Optional[str] = None,
        brain_context: Optional[str] = None
    ) -> str:
        """
        Build enhanced system prompt with personality and brain context.
        
        This is THE KEY METHOD that makes brain.md work as a super-prompt.
        
        Args:
            base_system: Base task-specific system prompt
            personality_preset: Personality ID (jarvis, friday, edith, neutral)
            brain_context: Content from brain.md to inject
            
        Returns:
            Combined system prompt with personality + context
        """
        from ..storage.personalities import get_system_prompt
        
        parts = []
        
        # 1. Start with base task-specific system prompt
        if base_system:
            parts.append(base_system)
            
        # 2. Add personality modifier (from personalities.py)
        if personality_preset:
            personality_system = get_system_prompt(personality_preset, "")
            if personality_system:
                parts.append("\n" + "="*60)
                parts.append(personality_system)
                
        # 3. Inject brain.md context (this is the super-prompt!)
        if brain_context:
            parts.append("\n" + "="*60)
            parts.append(brain_context)
            
        # Combine all parts
        if not parts:
            return ""
            
        return "\n\n".join(parts)

