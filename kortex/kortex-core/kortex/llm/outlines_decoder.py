"""
Outlines-based Constrained Decoder for KORTEX

Provides structured JSON generation with:
- Pydantic schema enforcement
- Choice constraints
- Regex pattern constraints

Note: This module requires 'outlines' package which uses transformers.
For production use with Ollama, consider using the native JSON mode
in OllamaClient or implementing custom constrained decoding.
"""

from typing import Type, TypeVar, List, Optional, Any
from pydantic import BaseModel
import logging

logger = logging.getLogger(__name__)

T = TypeVar('T', bound=BaseModel)


class ConstrainedDecoder:
    """
    Outlines-based constrained generation.
    
    Uses Outlines library for guaranteed schema-conformant output.
    Falls back to prompt-based JSON generation if Outlines unavailable.
    """
    
    def __init__(self, model_name: str = "qwen2.5:7b"):
        """
        Initialize constrained decoder.
        
        Args:
            model_name: Model identifier for Outlines
        """
        self.model_name = model_name
        self._model = None
        self._outlines_available = None
        
    def _check_outlines(self) -> bool:
        """Check if outlines is available."""
        if self._outlines_available is None:
            try:
                import outlines
                self._outlines_available = True
                logger.debug("Outlines library available")
            except ImportError:
                self._outlines_available = False
                logger.warning(
                    "Outlines not installed. Install with: pip install outlines. "
                    "Falling back to prompt-based generation."
                )
        return self._outlines_available
        
    def _get_model(self) -> Any:
        """
        Get or initialize the Outlines model.
        
        Returns:
            Outlines model instance
            
        Raises:
            ImportError: If outlines is not installed
        """
        if not self._check_outlines():
            raise ImportError(
                "Outlines is required for constrained decoding. "
                "Install with: pip install outlines"
            )
            
        if self._model is None:
            from outlines import models
            logger.info(f"Initializing Outlines model: {self.model_name}")
            # Note: This loads a transformers model, not Ollama
            # For Ollama integration, consider using outlines-core or custom implementation
            self._model = models.transformers(self.model_name)
        return self._model
        
    async def generate_structured(
        self, 
        prompt: str, 
        schema: Type[T],
        system: Optional[str] = None,
        max_tokens: int = 512
    ) -> T:
        """
        Generate output constrained to Pydantic schema.
        
        Args:
            prompt: User prompt
            schema: Pydantic model class defining output structure
            system: Optional system prompt
            max_tokens: Maximum tokens to generate
            
        Returns:
            Instance of the schema class with generated data
        """
        if not self._check_outlines():
            # Fallback: Use prompt engineering
            return await self._fallback_structured(prompt, schema, system)
            
        from outlines import generate
        
        model = self._get_model()
        generator = generate.json(model, schema)
        
        full_prompt = self._build_prompt(prompt, system)
        
        logger.debug(f"Generating structured output for schema: {schema.__name__}")
        result = generator(full_prompt, max_tokens=max_tokens)
        return result
        
    async def generate_choice(
        self, 
        prompt: str, 
        choices: List[str],
        system: Optional[str] = None
    ) -> str:
        """
        Generate output constrained to specific choices.
        
        Args:
            prompt: User prompt
            choices: List of valid output choices
            system: Optional system prompt
            
        Returns:
            One of the provided choices
        """
        if not self._check_outlines():
            # Fallback: Use prompt engineering
            return await self._fallback_choice(prompt, choices, system)
            
        from outlines import generate
        
        model = self._get_model()
        generator = generate.choice(model, choices)
        
        full_prompt = self._build_prompt(prompt, system)
        
        logger.debug(f"Generating choice from {len(choices)} options")
        return generator(full_prompt)
        
    async def generate_regex(
        self,
        prompt: str,
        pattern: str,
        system: Optional[str] = None
    ) -> str:
        """
        Generate output matching a regex pattern.
        
        Args:
            prompt: User prompt
            pattern: Regex pattern to match
            system: Optional system prompt
            
        Returns:
            Generated string matching the pattern
        """
        if not self._check_outlines():
            raise ImportError("Regex generation requires Outlines library")
            
        from outlines import generate
        
        model = self._get_model()
        generator = generate.regex(model, pattern)
        
        full_prompt = self._build_prompt(prompt, system)
        
        logger.debug(f"Generating regex-constrained output: {pattern}")
        return generator(full_prompt)
        
    def _build_prompt(self, prompt: str, system: Optional[str] = None) -> str:
        """Build full prompt with optional system message."""
        if system:
            return f"{system}\n\n{prompt}"
        return prompt
        
    async def _fallback_structured(
        self,
        prompt: str,
        schema: Type[T],
        system: Optional[str] = None
    ) -> T:
        """
        Fallback structured generation using prompt engineering.
        
        Uses the schema's JSON schema representation to guide generation.
        """
        import json
        
        # Get JSON schema from Pydantic model
        json_schema = schema.model_json_schema()
        
        fallback_system = system or ""
        fallback_system += f"""

You must respond with valid JSON that matches this schema:
{json.dumps(json_schema, indent=2)}

Respond ONLY with the JSON object, no other text."""
        
        # This would need an OllamaClient instance - raise for now
        raise NotImplementedError(
            "Fallback structured generation requires OllamaClient. "
            "Please install outlines or use OllamaClient.generate_json() directly."
        )
        
    async def _fallback_choice(
        self,
        prompt: str,
        choices: List[str],
        system: Optional[str] = None
    ) -> str:
        """
        Fallback choice generation using prompt engineering.
        """
        choices_str = ", ".join(f'"{c}"' for c in choices)
        
        fallback_system = system or ""
        fallback_system += f"""

You must respond with exactly one of these choices: {choices_str}
Respond with ONLY the choice, nothing else."""
        
        raise NotImplementedError(
            "Fallback choice generation requires OllamaClient. "
            "Please install outlines or implement custom choice logic."
        )


class OllamaConstrainedDecoder:
    """
    Constrained decoder that uses Ollama's native JSON mode.
    
    This is a simpler alternative to Outlines that works directly
    with Ollama without loading a separate transformers model.
    """
    
    def __init__(self, client: Any):  # OllamaClient
        """
        Initialize with an OllamaClient instance.
        
        Args:
            client: OllamaClient instance
        """
        self.client = client
        
    async def generate_structured(
        self,
        prompt: str,
        schema: Type[T],
        system: Optional[str] = None,
        personality_preset: Optional[str] = None,
        brain_context: Optional[str] = None
    ) -> T:
        """
        Generate structured output using Ollama's JSON mode.
        
        Args:
            prompt: User prompt
            schema: Pydantic model class
            system: Optional system prompt
            personality_preset: Personality ID (jarvis, friday, edith, neutral)
            brain_context: Content from brain.md to inject
            
        Returns:
            Instance of schema populated with generated data
        """
        import json
        
        json_schema = schema.model_json_schema()
        
        enhanced_system = system or "You are a helpful assistant."
        enhanced_system += f"""

Respond with valid JSON matching this schema:
{json.dumps(json_schema, indent=2)}"""
        
        # Pass personality and brain_context to generate_json
        result = await self.client.generate_json(
            prompt=prompt,
            schema=json_schema,
            system=enhanced_system,
            personality_preset=personality_preset,
            brain_context=brain_context
        )
        
        return schema.model_validate(result)
        
    async def generate_choice(
        self,
        prompt: str,
        choices: List[str],
        system: Optional[str] = None
    ) -> str:
        """
        Generate a choice from given options.
        
        Args:
            prompt: User prompt
            choices: Valid choices
            system: Optional system prompt
            
        Returns:
            One of the choices
        """
        choices_str = ", ".join(f'"{c}"' for c in choices)
        
        enhanced_prompt = f"""{prompt}

Choose exactly one of: {choices_str}
Respond with only your choice, nothing else."""
        
        result = await self.client.generate(
            prompt=enhanced_prompt,
            system=system,
            temperature=0.1  # Low temp for deterministic choice
        )
        
        # Validate result is in choices
        result = result.strip().strip('"').strip("'")
        if result in choices:
            return result
            
        # Fuzzy match
        result_lower = result.lower()
        for choice in choices:
            if choice.lower() == result_lower:
                return choice
                
        logger.warning(f"Generated '{result}' not in choices, returning first match")
        return choices[0]
