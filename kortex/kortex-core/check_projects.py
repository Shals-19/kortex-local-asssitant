import asyncio
import sys
import os

# Add current directory to PYTHONPATH
sys.path.append(os.getcwd())

from kortex.storage.database import init_database, get_session
from kortex.storage.models import Project
from sqlalchemy import select

async def check_projects():
    await init_database()
    async with get_session() as session:
        result = await session.execute(select(Project))
        projects = result.scalars().all()
        if not projects:
            print("No projects found in database.")
        else:
            for p in projects:
                print(f"ID: {p.id}, Name: {p.name}, Path: {p.path}")

if __name__ == "__main__":
    asyncio.run(check_projects())
