"""
KORTEX Database Configuration
SQLite with WAL mode and async SQLAlchemy engine
"""

import asyncio
from pathlib import Path
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    AsyncEngine,
    create_async_engine,
    async_sessionmaker,
)
from sqlalchemy import event, text
from sqlalchemy.pool import StaticPool

from .models import Base


import os

# Default database path
_env_root = os.environ.get("KORTEX_ROOT")
if _env_root:
    DEFAULT_DB_PATH = Path(_env_root) / "kortex.db"
else:
    DEFAULT_DB_PATH = Path.home() / ".kortex" / "kortex.db"


def _set_sqlite_pragma(dbapi_conn, connection_record):
    """Enable WAL mode and other SQLite optimizations on connect."""
    cursor = dbapi_conn.cursor()
    # Enable WAL mode for better concurrent read/write
    cursor.execute("PRAGMA journal_mode=WAL")
    # Set busy timeout to mitigate transient locking errors
    cursor.execute("PRAGMA busy_timeout=30000")
    # Enable foreign key enforcement
    cursor.execute("PRAGMA foreign_keys=ON")
    # Optimize for performance
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA cache_size=-64000")  # 64MB cache
    cursor.execute("PRAGMA temp_store=MEMORY")
    cursor.close()


def get_engine(db_path: Path | str | None = None, echo: bool = False) -> AsyncEngine:
    """
    Create an async SQLAlchemy engine for SQLite.
    
    Args:
        db_path: Path to the SQLite database file. Defaults to ~/.kortex/kortex.db
        echo: Whether to echo SQL statements (for debugging)
    
    Returns:
        AsyncEngine configured for SQLite with WAL mode
    """
    if db_path is None:
        db_path = DEFAULT_DB_PATH
    
    db_path = Path(db_path)
    
    # Ensure parent directory exists
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Create async engine with aiosqlite
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}",
        echo=echo,
        # Use StaticPool for SQLite to handle async properly
        poolclass=StaticPool,
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    
    # Register event listener for PRAGMA settings
    event.listen(engine.sync_engine, "connect", _set_sqlite_pragma)
    
    return engine


def get_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """
    Create an async session factory.
    
    Args:
        engine: The async SQLAlchemy engine
    
    Returns:
        async_sessionmaker configured for the engine
    """
    return async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )


@asynccontextmanager
async def _get_session_with_factory(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession, None]:
    """
    Context manager for database sessions with automatic commit/rollback.
    
    Args:
        session_factory: The async session factory
    
    Yields:
        AsyncSession for database operations
    """
    session = session_factory()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


async def _init_db_schema(engine: AsyncEngine) -> None:
    """
    Initialize the database schema.
    Creates all tables if they don't exist.
    
    Args:
        engine: The async SQLAlchemy engine
    """
    import sqlalchemy.exc
    import asyncio
    
    max_retries = 3
    for attempt in range(max_retries):
        try:
            async with engine.begin() as conn:
                # Use checkfirst=True to avoid "table already exists" errors
                await conn.run_sync(lambda conn: Base.metadata.create_all(conn, checkfirst=True))
            break  # Success
        except sqlalchemy.exc.OperationalError as e:
            error_str = str(e).lower()
            if "already exists" in error_str or "database is locked" in error_str:
                if attempt == max_retries - 1:
                    # Last attempt: another worker is likely creating or has created it
                    # We log it and move on
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.warning(f"Ignored DB init error on last attempt: {e}")
                else:
                    await asyncio.sleep(0.5 + attempt * 0.5)  # Exponential backoff
            else:
                raise
    
    # Verify WAL mode is enabled
    async with engine.connect() as conn:
        result = await conn.execute(text("PRAGMA journal_mode"))
        mode = result.scalar()
        if mode and mode.lower() != "wal":
            raise RuntimeError(f"Failed to enable WAL mode. Current mode: {mode}")


async def _seed_default_personalities(session: AsyncSession) -> None:
    """Seed default personality presets."""
    from .models import Personality
    from sqlalchemy import select
    
    # Check if presets already exist
    result = await session.execute(
        select(Personality).where(Personality.is_preset == True)
    )
    if result.scalars().first():
        return  # Already seeded
    
    presets = [
        Personality(
            id="jarvis",
            name="jarvis",
            display_name="JARVIS",
            description="Sophisticated AI assistant inspired by Iron Man's JARVIS",
            voice_style="formal_british",
            formality_level="high",
            catchphrases='["At your service, sir.", "Shall I proceed?", "I\'ve taken the liberty of..."]',
            system_prompt_modifier="You are JARVIS, a highly sophisticated AI assistant. Respond with wit, precision, and a touch of dry British humor.",
            is_preset=True,
        ),
        Personality(
            id="friday",
            name="friday",
            display_name="FRIDAY",
            description="Friendly and efficient AI assistant",
            voice_style="casual_professional",
            formality_level="medium",
            catchphrases='["On it!", "Got it, boss.", "Already ahead of you."]',
            system_prompt_modifier="You are FRIDAY, a friendly and efficient AI assistant. Be helpful, proactive, and personable.",
            is_preset=True,
        ),
        Personality(
            id="edith",
            name="edith",
            display_name="EDITH",
            description="Even Dead, I'm The Hero - tactical mission-focused assistant",
            voice_style="tactical",
            formality_level="high",
            catchphrases='["Protocol initiated.", "Mission parameters confirmed.", "Status: operational."]',
            system_prompt_modifier="You are EDITH, a tactical AI assistant. Be concise, structured, and mission-focused.",
            is_preset=True,
        ),
        Personality(
            id="neutral",
            name="neutral",
            display_name="Neutral",
            description="Standard assistant personality",
            voice_style="neutral",
            formality_level="medium",
            catchphrases='[]',
            system_prompt_modifier="Respond clearly and directly, without personality role-play.",
            is_preset=True,
        ),
    ]
    
    for preset in presets:
        session.add(preset)


class DatabaseManager:
    """
    High-level database manager for KORTEX.
    Handles engine creation, session management, and initialization.
    """
    
    def __init__(self, db_path: Path | str | None = None, echo: bool = False):
        """
        Initialize the database manager.
        
        Args:
            db_path: Path to the SQLite database file
            echo: Whether to echo SQL statements
        """
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.echo = echo
        self._engine: AsyncEngine | None = None
        self._session_factory: async_sessionmaker[AsyncSession] | None = None
    
    @property
    def engine(self) -> AsyncEngine:
        """Get or create the database engine."""
        if self._engine is None:
            self._engine = get_engine(self.db_path, self.echo)
        return self._engine
    
    @property
    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        """Get or create the session factory."""
        if self._session_factory is None:
            self._session_factory = get_session_factory(self.engine)
        return self._session_factory
    
    async def initialize(self, seed_personalities: bool = True) -> None:
        """
        Initialize the database schema and optionally seed default data.
        
        Args:
            seed_personalities: Whether to seed default personality presets
        """
        await _init_db_schema(self.engine)
        
        if seed_personalities:
            async with self.get_session() as session:
                await _seed_default_personalities(session)
    
    @asynccontextmanager
    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get a database session."""
        async with _get_session_with_factory(self.session_factory) as session:
            yield session
    
    async def close(self) -> None:
        """Close the database engine."""
        if self._engine is not None:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None


# ============================================================================
# Global Database Manager Instance (for FastAPI lifespan)
# ============================================================================

_db_manager: DatabaseManager | None = None


async def init_database() -> None:
    """Initialize the global database manager (called at startup)."""
    global _db_manager
    _db_manager = DatabaseManager()
    await _db_manager.initialize(seed_personalities=True)


async def close_database() -> None:
    """Close the global database manager (called at shutdown)."""
    global _db_manager
    if _db_manager is not None:
        await _db_manager.close()
        _db_manager = None


def get_db_manager() -> DatabaseManager:
    """Get the global database manager instance."""
    if _db_manager is None:
        raise RuntimeError("Database not initialized. Call init_database() first.")
    return _db_manager


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Get a database session from the global manager."""
    db = get_db_manager()
    async with db.get_session() as session:
        yield session
