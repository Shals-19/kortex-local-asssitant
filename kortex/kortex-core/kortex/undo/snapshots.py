"""
Snapshot management for undo operations.

Handles file backups and database record snapshots
to enable restoration of previous states.
"""

import shutil
import hashlib
import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Any

logger = logging.getLogger(__name__)


class SnapshotManager:
    """
    Manages file and data snapshots for undo operations.
    
    Handles:
    - File backups before modifications
    - Database record snapshots
    - Cleanup of old backups (24-hour retention)
    """
    
    def __init__(self, backup_dir: Path):
        """
        Initialize the snapshot manager.
        
        Args:
            backup_dir: Directory to store file backups
        """
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        
        # Sub-directories for organization
        self.file_backup_dir = self.backup_dir / "files"
        self.db_snapshot_dir = self.backup_dir / "db_snapshots"
        
        self.file_backup_dir.mkdir(exist_ok=True)
        self.db_snapshot_dir.mkdir(exist_ok=True)
    
    async def create_file_backup(self, file_path: Path) -> str:
        """
        Create backup before file modification.
        
        Args:
            file_path: Path to the file to backup
            
        Returns:
            Path to the backup file
            
        Raises:
            FileNotFoundError: If source file doesn't exist
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"Cannot backup non-existent file: {file_path}")
        
        # Generate unique backup name with timestamp and hash
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        
        # Include partial hash of original path for uniqueness
        path_hash = hashlib.md5(str(file_path).encode()).hexdigest()[:8]
        
        backup_name = f"{file_path.name}.{timestamp}.{path_hash}.bak"
        backup_path = self.file_backup_dir / backup_name
        
        # Store metadata alongside backup
        metadata = {
            "original_path": str(file_path.absolute()),
            "backup_time": timestamp,
            "original_size": file_path.stat().st_size,
            "original_mtime": file_path.stat().st_mtime,
        }
        
        metadata_path = backup_path.with_suffix(".bak.meta")
        
        try:
            # Copy file preserving metadata
            shutil.copy2(file_path, backup_path)
            
            # Save metadata
            with open(metadata_path, 'w') as f:
                json.dump(metadata, f, indent=2)
                
            logger.info(f"Created backup: {backup_path}")
            return str(backup_path)
            
        except Exception as e:
            # Cleanup on failure
            if backup_path.exists():
                backup_path.unlink()
            if metadata_path.exists():
                metadata_path.unlink()
            raise RuntimeError(f"Failed to create backup: {e}") from e
    
    async def restore_file(self, backup_path: str, original_path: str) -> None:
        """
        Restore file from backup.
        
        Args:
            backup_path: Path to the backup file
            original_path: Where to restore the file
        """
        backup_path = Path(backup_path)
        original_path = Path(original_path)
        
        if not backup_path.exists():
            raise FileNotFoundError(f"Backup not found: {backup_path}")
        
        # Ensure parent directory exists
        original_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Copy backup to original location
        shutil.copy2(backup_path, original_path)
        
        logger.info(f"Restored {original_path} from {backup_path}")
    
    async def delete_backup(self, backup_path: str) -> None:
        """
        Delete a backup file and its metadata.
        
        Args:
            backup_path: Path to the backup to delete
        """
        backup_path = Path(backup_path)
        metadata_path = backup_path.with_suffix(".bak.meta")
        
        if backup_path.exists():
            backup_path.unlink()
        if metadata_path.exists():
            metadata_path.unlink()
            
        logger.debug(f"Deleted backup: {backup_path}")
    
    async def create_db_snapshot(
        self, 
        table: str, 
        record_id: str, 
        data: dict[str, Any]
    ) -> dict[str, Any]:
        """
        Snapshot database record before modification.
        
        Args:
            table: Table name
            record_id: Record identifier
            data: Current record data
            
        Returns:
            Snapshot dictionary with metadata
        """
        timestamp = datetime.now().isoformat()
        
        snapshot = {
            "table": table,
            "id": record_id,
            "data": data,
            "snapshot_time": timestamp,
        }
        
        # Optionally persist to disk for large records
        if len(json.dumps(data)) > 10000:  # > 10KB
            snapshot_file = self.db_snapshot_dir / f"{table}_{record_id}_{timestamp}.json"
            with open(snapshot_file, 'w') as f:
                json.dump(snapshot, f, indent=2, default=str)
            snapshot["persisted_path"] = str(snapshot_file)
            
        return snapshot
    
    async def get_db_snapshot(self, snapshot: dict[str, Any]) -> dict[str, Any]:
        """
        Retrieve database snapshot data.
        
        Args:
            snapshot: Snapshot dictionary (may reference persisted file)
            
        Returns:
            The original record data
        """
        if "persisted_path" in snapshot:
            with open(snapshot["persisted_path"], 'r') as f:
                full_snapshot = json.load(f)
            return full_snapshot["data"]
        return snapshot.get("data", {})
    
    async def cleanup_old_backups(self, max_age_hours: int = 24) -> int:
        """
        Remove backups older than max_age.
        
        Args:
            max_age_hours: Maximum age in hours (default 24)
            
        Returns:
            Number of files cleaned up
        """
        cutoff = datetime.now() - timedelta(hours=max_age_hours)
        cutoff_timestamp = cutoff.timestamp()
        
        cleaned = 0
        
        # Clean file backups
        for backup_file in self.file_backup_dir.iterdir():
            try:
                if backup_file.stat().st_mtime < cutoff_timestamp:
                    backup_file.unlink()
                    cleaned += 1
                    logger.debug(f"Cleaned up old backup: {backup_file}")
            except Exception as e:
                logger.warning(f"Failed to cleanup {backup_file}: {e}")
        
        # Clean db snapshots
        for snapshot_file in self.db_snapshot_dir.iterdir():
            try:
                if snapshot_file.stat().st_mtime < cutoff_timestamp:
                    snapshot_file.unlink()
                    cleaned += 1
            except Exception as e:
                logger.warning(f"Failed to cleanup {snapshot_file}: {e}")
        
        if cleaned > 0:
            logger.info(f"Cleaned up {cleaned} old backup files")
            
        return cleaned
    
    async def get_backup_stats(self) -> dict[str, Any]:
        """
        Get statistics about current backups.
        
        Returns:
            Dictionary with backup statistics
        """
        file_count = sum(1 for _ in self.file_backup_dir.iterdir())
        db_count = sum(1 for _ in self.db_snapshot_dir.iterdir())
        
        total_size = sum(
            f.stat().st_size 
            for f in self.backup_dir.rglob("*") 
            if f.is_file()
        )
        
        return {
            "file_backups": file_count,
            "db_snapshots": db_count,
            "total_size_bytes": total_size,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "backup_dir": str(self.backup_dir),
        }
