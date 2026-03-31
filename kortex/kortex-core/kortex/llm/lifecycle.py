"""
Model Lifecycle Manager for KORTEX

Manages SLM lifecycle with:
- 60-second inactivity timeout for VRAM unloading
- Lazy loading (model loads only on first request)
- Thread-safe lock for concurrent requests
"""

import asyncio
from datetime import datetime, timedelta
from typing import Optional, AsyncIterator, Any
import logging

from .ollama_client import OllamaClient

logger = logging.getLogger(__name__)


class ModelLifecycleManager:
    """
    Manages SLM lifecycle with automatic unload after inactivity.
    
    Key features:
    - Lazy loading: Model only loads on first request
    - Auto-unload: Frees VRAM after 60s of inactivity
    - Thread-safe: Uses asyncio.Lock for concurrent access
    """
    
    DEFAULT_UNLOAD_TIMEOUT = 60  # seconds
    
    def __init__(
        self, 
        client: OllamaClient, 
        unload_timeout: int = DEFAULT_UNLOAD_TIMEOUT
    ):
        """
        Initialize lifecycle manager.
        
        Args:
            client: OllamaClient instance
            unload_timeout: Seconds of inactivity before unloading (default: 60)
        """
        self.client = client
        self.unload_timeout = unload_timeout
        self._last_activity: Optional[datetime] = None
        self._model_loaded = False
        self._unload_task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()
        self._load_count = 0  # Track load/unload cycles
        
    async def ensure_loaded(self) -> None:
        """
        Ensure model is loaded in memory.
        
        If model is not loaded, triggers a warmup request to load it.
        Resets the inactivity timer and schedules unload.
        """
        async with self._lock:
            if not self._model_loaded:
                logger.info(f"Loading model {self.client.model}...")
                load_start = datetime.now()
                
                try:
                    # Trigger model load with minimal generation
                    await self.client._client.generate(
                        model=self.client.model,
                        prompt="warmup",
                        options={"num_predict": 1}
                    )
                    self._model_loaded = True
                    self._load_count += 1
                    load_time = (datetime.now() - load_start).total_seconds()
                    logger.info(f"Model loaded in {load_time:.2f}s (load #{self._load_count})")
                except Exception as e:
                    logger.error(f"Failed to load model: {e}")
                    raise
                    
            self._last_activity = datetime.now()
            self._schedule_unload()
            
    def _schedule_unload(self) -> None:
        """Schedule model unload after timeout."""
        if self._unload_task and not self._unload_task.done():
            self._unload_task.cancel()
            try:
                # Suppress CancelledError
                self._unload_task.exception()
            except (asyncio.CancelledError, asyncio.InvalidStateError):
                pass
                
        self._unload_task = asyncio.create_task(self._unload_timer())
        
    async def _unload_timer(self) -> None:
        """Timer coroutine that unloads model after inactivity."""
        try:
            await asyncio.sleep(self.unload_timeout)
            
            async with self._lock:
                if self._last_activity:
                    idle_time = datetime.now() - self._last_activity
                    if idle_time >= timedelta(seconds=self.unload_timeout):
                        await self._unload_model()
        except asyncio.CancelledError:
            # Timer was cancelled due to new activity
            pass
            
    async def _unload_model(self) -> None:
        """
        Unload model from VRAM.
        
        Uses Ollama's keep_alive=0 to immediately release memory.
        """
        if self._model_loaded:
            logger.info(
                f"Unloading model {self.client.model} "
                f"(idle for {self.unload_timeout}s)"
            )
            try:
                # Ollama unloads model when keep_alive=0
                await self.client._client.generate(
                    model=self.client.model,
                    prompt="",
                    keep_alive=0
                )
                logger.info("Model unloaded - VRAM freed")
            except Exception as e:
                logger.warning(f"Unload request failed (may already be unloaded): {e}")
            finally:
                self._model_loaded = False
                
    async def generate(
        self, 
        prompt: str, 
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        **kwargs: Any
    ) -> str:
        """
        Generate with automatic lifecycle management.
        
        Ensures model is loaded before generation and updates activity timer.
        
        Args:
            prompt: User prompt
            system: Optional system prompt
            temperature: Sampling temperature
            **kwargs: Additional arguments passed to client.generate()
            
        Returns:
            Generated text
        """
        await self.ensure_loaded()
        try:
            result = await self.client.generate(
                prompt=prompt,
                system=system,
                temperature=temperature,
                **kwargs
            )
            self._update_activity()
            return result
        except Exception as e:
            logger.error(f"Generation failed: {e}")
            raise
            
    async def generate_stream(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: Optional[float] = None
    ) -> AsyncIterator[str]:
        """
        Stream generation with lifecycle management.
        
        Args:
            prompt: User prompt
            system: Optional system prompt
            temperature: Sampling temperature
            
        Yields:
            Generated text chunks
        """
        await self.ensure_loaded()
        try:
            async for chunk in self.client.generate_stream(
                prompt=prompt,
                system=system,
                temperature=temperature
            ):
                yield chunk
            self._update_activity()
        except Exception as e:
            logger.error(f"Stream generation failed: {e}")
            raise
            
    async def generate_json(
        self,
        prompt: str,
        schema: Optional[dict] = None,
        system: Optional[str] = None
    ) -> dict:
        """
        Generate JSON with lifecycle management.
        
        Args:
            prompt: User prompt
            schema: Optional JSON schema
            system: Optional system prompt
            
        Returns:
            Parsed JSON dict
        """
        await self.ensure_loaded()
        try:
            result = await self.client.generate_json(
                prompt=prompt,
                schema=schema,
                system=system
            )
            self._update_activity()
            return result
        except Exception as e:
            logger.error(f"JSON generation failed: {e}")
            raise
            
    def _update_activity(self) -> None:
        """Update last activity timestamp and reschedule unload."""
        self._last_activity = datetime.now()
        self._schedule_unload()
        
    async def force_unload(self) -> None:
        """Force immediate model unload."""
        async with self._lock:
            if self._unload_task and not self._unload_task.done():
                self._unload_task.cancel()
            await self._unload_model()
            
    async def health_check(self) -> bool:
        """Check if Ollama and model are available."""
        return await self.client.health_check()
        
    @property
    def is_loaded(self) -> bool:
        """Check if model is currently loaded in memory."""
        return self._model_loaded
        
    @property
    def idle_seconds(self) -> float:
        """Get seconds since last activity."""
        if not self._last_activity:
            return float('inf')
        return (datetime.now() - self._last_activity).total_seconds()
        
    @property
    def load_count(self) -> int:
        """Get number of times model has been loaded."""
        return self._load_count
        
    def status(self) -> dict:
        """Get current lifecycle status."""
        return {
            "model": self.client.model,
            "loaded": self._model_loaded,
            "idle_seconds": self.idle_seconds if self._last_activity else None,
            "unload_timeout": self.unload_timeout,
            "load_count": self._load_count,
            "last_activity": self._last_activity.isoformat() if self._last_activity else None
        }
