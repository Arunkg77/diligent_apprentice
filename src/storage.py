"""Storage layer implementing the Repository pattern.

This module provides data access abstractions and a concrete JSON-based storage engine.
It uses file locking and atomic rename swaps to handle concurrent writes safely.
"""

import abc
import os
import json
import asyncio
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID
import portalocker

from src.models import Expense
from src.utils import (
    DatabaseCorruptionException,
    custom_json_dumps,
    custom_json_loads,
    logger,
    DEFAULT_STORAGE_FILE,
)


class IExpenseRepository(abc.ABC):
    """Interface for the Expense Repository to decouple service layer from storage details."""

    @abc.abstractmethod
    async def add(self, expense: Expense) -> Expense:
        """Add a new expense to storage.

        Args:
            expense: The Expense domain model instance to save.

        Returns:
            Expense: The saved Expense instance.
        """
        pass

    @abc.abstractmethod
    async def get_all(self) -> List[Expense]:
        """Retrieve all expenses from storage.

        Returns:
            List[Expense]: A list of all stored expenses.
        """
        pass

    @abc.abstractmethod
    async def get_by_id(self, expense_id: UUID) -> Optional[Expense]:
        """Retrieve an expense by its unique identifier.

        Args:
            expense_id: The UUID of the expense to find.

        Returns:
            Optional[Expense]: The found Expense, or None if not found.
        """
        pass

    @abc.abstractmethod
    async def delete(self, expense_id: UUID) -> bool:
        """Delete an expense from storage by its ID.

        Args:
            expense_id: The UUID of the expense to delete.

        Returns:
            bool: True if deleted successfully, False if not found.
        """
        pass


class JSONExpenseRepository(IExpenseRepository):
    """Thread-safe and process-safe JSON file implementation of IExpenseRepository."""

    def __init__(self, file_path: str = DEFAULT_STORAGE_FILE):
        """Initialize the repository, configuring path and lock file.

        Args:
            file_path: The file path to the JSON storage.
        """
        self.file_path = Path(file_path)
        self.lock_file_path = self.file_path.with_suffix(".lock")
        self._async_lock = asyncio.Lock()
        self._cache: Dict[UUID, Expense] = {}
        self._initialize_storage()

    def _initialize_storage(self) -> None:
        """Create the storage file and directories if missing, or load initial cache."""
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock_file_path.parent.mkdir(parents=True, exist_ok=True)

        # Create empty lock file if not present
        if not self.lock_file_path.exists():
            self.lock_file_path.touch()

        # If data file is missing, initialize with an empty list
        if not self.file_path.exists():
            logger.info("Storage file not found. Creating empty file at: %s", self.file_path)
            self._write_to_file([])
            return

        # Load file into cache, handling corruption gracefully
        try:
            self._load_from_file()
        except (json.JSONDecodeError, DatabaseCorruptionException) as exc:
            logger.warning(
                "Corrupted database file detected: %s. Backing up and starting fresh. Error: %s",
                self.file_path,
                str(exc),
            )
            self._backup_corrupted_file()
            self._write_to_file([])

    def _backup_corrupted_file(self) -> None:
        """Rename the corrupted JSON storage file to prevent data loss."""
        backup_path = self.file_path.with_suffix(".json.backup")
        if self.file_path.exists():
            try:
                os.replace(self.file_path, backup_path)
                logger.info("Corrupted storage file backed up to: %s", backup_path)
            except Exception as exc:
                logger.error("Failed to backup corrupted file: %s", str(exc))

    def _load_from_file(self) -> None:
        """Read data from the JSON file under a shared read lock and populate cache."""
        with open(self.lock_file_path, "a+", encoding="utf-8") as lock_f:
            # Acquire a shared lock to allow concurrent reads but block writes
            portalocker.lock(lock_f, portalocker.LOCK_SH)
            try:
                if not self.file_path.exists() or os.path.getsize(self.file_path) == 0:
                    self._cache = {}
                    return

                with open(self.file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                    if not content.strip():
                        self._cache = {}
                        return

                    try:
                        data = custom_json_loads(content)
                    except json.JSONDecodeError as exc:
                        raise DatabaseCorruptionException() from exc

                    if not isinstance(data, list):
                        raise DatabaseCorruptionException("Root of JSON must be a list")

                    # Re-populate the cache from file contents
                    self._cache = {}
                    for item in data:
                        expense = Expense.from_dict(item)
                        self._cache[expense.id] = expense
            finally:
                portalocker.unlock(lock_f)

    def _write_to_file(self, data_list: List[Dict[str, Any]]) -> None:
        """Write serialized list to file atomically using a temporary file and an exclusive lock."""
        temp_file = self.file_path.with_suffix(".json.tmp")
        
        # 1. Write data to a temporary file first
        with open(temp_file, "w", encoding="utf-8") as f:
            f.write(custom_json_dumps(data_list))

        # 2. Acquire exclusive lock to swap files
        with open(self.lock_file_path, "a+", encoding="utf-8") as lock_f:
            portalocker.lock(lock_f, portalocker.LOCK_EX)
            try:
                # Atomic swap replace on filesystem
                os.replace(temp_file, self.file_path)
            except Exception as exc:
                logger.error("Atomic swap file operation failed: %s", str(exc))
                if temp_file.exists():
                    try:
                        os.remove(temp_file)
                    except Exception:
                        pass
                raise exc
            finally:
                portalocker.unlock(lock_f)

    async def add(self, expense: Expense) -> Expense:
        """Add an expense, checking for duplicates, then write to file."""
        async with self._async_lock:
            # Fetch fresh state to prevent overwriting updates from other workers
            self._load_from_file()

            if expense.id in self._cache:
                raise ValueError(f"Duplicate ID detected: {expense.id}")

            self._cache[expense.id] = expense
            
            # Persist changes
            data_list = [exp.to_dict() for exp in self._cache.values()]
            self._write_to_file(data_list)
            return expense

    async def get_all(self) -> List[Expense]:
        """Fetch all expenses from local storage."""
        async with self._async_lock:
            self._load_from_file()
            return list(self._cache.values())

    async def get_by_id(self, expense_id: UUID) -> Optional[Expense]:
        """Fetch a specific expense by ID."""
        async with self._async_lock:
            self._load_from_file()
            return self._cache.get(expense_id)

    async def delete(self, expense_id: UUID) -> bool:
        """Delete an expense by ID, returning True if deleted, False if non-existent."""
        async with self._async_lock:
            self._load_from_file()
            if expense_id not in self._cache:
                return False

            del self._cache[expense_id]
            
            # Persist changes
            data_list = [exp.to_dict() for exp in self._cache.values()]
            self._write_to_file(data_list)
            return True
