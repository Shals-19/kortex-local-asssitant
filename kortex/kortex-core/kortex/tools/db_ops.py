"""Database operation tools for KORTEX."""

import os
import aiosqlite
from typing import Optional, Any

from .registry import tool


@tool(
    id="sqlite_query",
    name="SQLite Query",
    description="Execute read-only SQL queries on SQLite databases.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "database": {
                "type": "string",
                "description": "Path to SQLite database file"
            },
            "query": {
                "type": "string",
                "description": "SQL query to execute"
            },
            "params": {
                "type": "array",
                "description": "Query parameters for parameterized queries"
            },
            "limit": {
                "type": "integer",
                "default": 100,
                "description": "Maximum rows to return"
            }
        },
        "required": ["database", "query"]
    },
    returns={
        "type": "object",
        "properties": {
            "rows": {"type": "array"},
            "columns": {"type": "array"},
            "row_count": {"type": "integer"}
        }
    }
)
async def sqlite_query(params: dict) -> dict:
    """Execute a read-only SQLite query.
    
    Args:
        params: Dict with 'database', 'query', optional 'params', 'limit'
        
    Returns:
        Dict with rows, column names, and row count
    """
    database = params["database"]
    query = params["query"]
    query_params = params.get("params", [])
    limit = params.get("limit", 100)
    
    # Basic safety check - block write operations
    query_upper = query.upper().strip()
    write_keywords = ['INSERT', 'UPDATE', 'DELETE', 'DROP', 'CREATE', 'ALTER', 'TRUNCATE']
    for keyword in write_keywords:
        if query_upper.startswith(keyword):
            return {
                "rows": [],
                "columns": [],
                "row_count": 0,
                "error": f"Write operation '{keyword}' not allowed in sqlite_query. Use sqlite_writer instead."
            }
    
    if not os.path.exists(database):
        return {
            "rows": [],
            "columns": [],
            "row_count": 0,
            "error": f"Database not found: {database}"
        }
    
    try:
        async with aiosqlite.connect(database) as db:
            db.row_factory = aiosqlite.Row
            
            # Add LIMIT if not present
            if 'LIMIT' not in query_upper:
                query = f"{query} LIMIT {limit}"
            
            cursor = await db.execute(query, query_params)
            rows = await cursor.fetchall()
            
            # Get column names
            columns = [description[0] for description in cursor.description] if cursor.description else []
            
            # Convert rows to dicts
            result_rows = [dict(row) for row in rows]
            
            return {
                "rows": result_rows,
                "columns": columns,
                "row_count": len(result_rows)
            }
            
    except Exception as e:
        return {
            "rows": [],
            "columns": [],
            "row_count": 0,
            "error": str(e)
        }


@tool(
    id="sqlite_writer",
    name="SQLite Writer",
    description="Execute write operations (INSERT, UPDATE, DELETE) on SQLite databases.",
    tier=2,
    schema={
        "type": "object",
        "properties": {
            "database": {
                "type": "string",
                "description": "Path to SQLite database file"
            },
            "query": {
                "type": "string",
                "description": "SQL statement to execute"
            },
            "params": {
                "type": "array",
                "description": "Query parameters for parameterized queries"
            },
            "many": {
                "type": "array",
                "description": "List of parameter tuples for executemany"
            }
        },
        "required": ["database", "query"]
    },
    returns={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "rows_affected": {"type": "integer"},
            "last_row_id": {"type": "integer"}
        }
    }
)
async def sqlite_writer(params: dict) -> dict:
    """Execute write operations on SQLite.
    
    Args:
        params: Dict with 'database', 'query', optional 'params', 'many'
        
    Returns:
        Dict with success status, rows affected, and last row ID
    """
    database = params["database"]
    query = params["query"]
    query_params = params.get("params", [])
    many = params.get("many")
    
    try:
        # Create database if it doesn't exist
        async with aiosqlite.connect(database) as db:
            if many:
                cursor = await db.executemany(query, many)
            else:
                cursor = await db.execute(query, query_params)
            
            await db.commit()
            
            return {
                "success": True,
                "rows_affected": cursor.rowcount,
                "last_row_id": cursor.lastrowid
            }
            
    except Exception as e:
        return {
            "success": False,
            "rows_affected": 0,
            "last_row_id": 0,
            "error": str(e)
        }


@tool(
    id="sqlite_schema",
    name="SQLite Schema",
    description="Get schema information for a SQLite database.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "database": {
                "type": "string",
                "description": "Path to SQLite database file"
            },
            "table": {
                "type": "string",
                "description": "Specific table to get schema for"
            }
        },
        "required": ["database"]
    },
    returns={
        "type": "object",
        "properties": {
            "tables": {"type": "array"},
            "schema": {"type": "object"}
        }
    }
)
async def sqlite_schema(params: dict) -> dict:
    """Get SQLite database schema.
    
    Args:
        params: Dict with 'database', optional 'table'
        
    Returns:
        Dict with table list and schema info
    """
    database = params["database"]
    table = params.get("table")
    
    if not os.path.exists(database):
        return {
            "tables": [],
            "schema": {},
            "error": f"Database not found: {database}"
        }
    
    try:
        async with aiosqlite.connect(database) as db:
            # Get list of tables
            cursor = await db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
            tables = [row[0] for row in await cursor.fetchall()]
            
            schema = {}
            
            # Get schema for specific table or all tables
            target_tables = [table] if table else tables
            
            for tbl in target_tables:
                if tbl not in tables:
                    continue
                    
                # Get column info
                cursor = await db.execute(f"PRAGMA table_info({tbl})")
                columns = []
                for row in await cursor.fetchall():
                    columns.append({
                        "name": row[1],
                        "type": row[2],
                        "not_null": bool(row[3]),
                        "default": row[4],
                        "primary_key": bool(row[5])
                    })
                
                # Get indexes
                cursor = await db.execute(f"PRAGMA index_list({tbl})")
                indexes = [row[1] for row in await cursor.fetchall()]
                
                schema[tbl] = {
                    "columns": columns,
                    "indexes": indexes
                }
            
            return {
                "tables": tables,
                "schema": schema
            }
            
    except Exception as e:
        return {
            "tables": [],
            "schema": {},
            "error": str(e)
        }
