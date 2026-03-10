"""
Tests for the memory manager system.

Covers:
  - Short-term memory store and retrieve
  - LRU eviction when max entries exceeded
  - Forget by pattern matching
  - Memory item creation and properties
"""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.memory.manager import (
    ShortTermMemory,
    MemoryItem,
    MemoryType,
    ForgetCriteria,
)

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Short-Term Memory Tests
# ---------------------------------------------------------------------------

class TestShortTermMemory:
    """Tests for in-memory LRU cache backend."""

    async def test_short_term_store_and_retrieve(self):
        """Test basic store and retrieve operations."""
        memory = ShortTermMemory(max_entries=100)

        item = MemoryItem(
            id="test-1",
            content="Sample context for retrieval",
            memory_type=MemoryType.SHORT_TERM,
        )

        # Store the item
        stored_id = await memory.store(item)
        assert stored_id == "test-1"

        # Retrieve it
        results = await memory.retrieve("context for retrieval", top_k=5)
        assert len(results) > 0
        assert any(r.id == "test-1" for r in results)

    async def test_short_term_lru_eviction(self):
        """Test that LRU eviction occurs when max_entries is exceeded."""
        max_entries = 5
        memory = ShortTermMemory(max_entries=max_entries)

        # Store more items than max_entries
        for i in range(max_entries + 3):
            item = MemoryItem(
                id=f"item-{i}",
                content=f"Content number {i}",
                memory_type=MemoryType.SHORT_TERM,
            )
            await memory.store(item)

        # Should have evicted oldest items
        count = await memory.count()
        assert count == max_entries, (
            f"Expected {max_entries} items after eviction, got {count}"
        )

        # First items should be evicted (oldest)
        results = await memory.retrieve("item-0", top_k=1)
        assert len(results) == 0, "First stored item should be evicted"

        # Latest items should still be present
        results = await memory.retrieve("item-7", top_k=1)
        assert len(results) > 0, "Last stored item should still be present"

    async def test_short_term_forget_by_pattern(self):
        """Test forgetting items by content pattern matching."""
        memory = ShortTermMemory(max_entries=100)

        # Store various items
        items = [
            MemoryItem(id="temp-1", content="temporary data to delete", memory_type=MemoryType.SHORT_TERM),
            MemoryItem(id="perm-1", content="permanent data to keep", memory_type=MemoryType.SHORT_TERM),
            MemoryItem(id="temp-2", content="temporary info that should go", memory_type=MemoryType.SHORT_TERM),
        ]

        for item in items:
            await memory.store(item)

        assert await memory.count() == 3

        # Forget all items with "temporary" in content
        criteria = ForgetCriteria(content_pattern=r"temporary")
        deleted = await memory.forget(criteria)

        assert deleted == 2, f"Expected to delete 2 items, deleted {deleted}"
        assert await memory.count() == 1, "Should have 1 item left"

        # Verify the permanent item remains
        results = await memory.retrieve("permanent", top_k=1)
        assert len(results) > 0, "Permanent item should remain"

    async def test_short_term_count(self):
        """Test counting items in the cache."""
        memory = ShortTermMemory(max_entries=100)
        assert await memory.count() == 0

        for i in range(5):
            item = MemoryItem(
                id=f"item-{i}",
                content=f"Content {i}",
                memory_type=MemoryType.SHORT_TERM,
            )
            await memory.store(item)

        assert await memory.count() == 5

    async def test_short_term_retrieve_empty_when_no_match(self):
        """Test that retrieve returns empty list when no items match."""
        memory = ShortTermMemory(max_entries=100)

        item = MemoryItem(
            id="test-1",
            content="apple banana cherry",
            memory_type=MemoryType.SHORT_TERM,
        )
        await memory.store(item)

        results = await memory.retrieve("dragon xyz", top_k=5)
        assert len(results) == 0, "Should return empty list for non-matching query"

    async def test_short_term_retrieve_respects_top_k(self):
        """Test that retrieve respects the top_k limit."""
        memory = ShortTermMemory(max_entries=100)

        for i in range(10):
            item = MemoryItem(
                id=f"item-{i}",
                content="matching content here",
                memory_type=MemoryType.SHORT_TERM,
            )
            await memory.store(item)

        results = await memory.retrieve("matching", top_k=3)
        assert len(results) <= 3, f"Should return at most 3 items, got {len(results)}"


# ---------------------------------------------------------------------------
# Memory Item Tests
# ---------------------------------------------------------------------------

class TestMemoryItem:
    """Tests for MemoryItem dataclass."""

    def test_memory_item_creation(self):
        """Test creating a MemoryItem with required fields."""
        item = MemoryItem(
            id="test-id",
            content="Test content",
            memory_type=MemoryType.SHORT_TERM,
        )

        assert item.id == "test-id"
        assert item.content == "Test content"
        assert item.memory_type == MemoryType.SHORT_TERM
        assert item.relevance_score == 0.0
        assert item.access_count == 0
        assert item.metadata == {}
        assert item.created_at is not None
        assert item.accessed_at is not None

    def test_memory_item_with_metadata(self):
        """Test creating a MemoryItem with metadata."""
        metadata = {"source": "user_input", "priority": "high"}
        item = MemoryItem(
            id="test-id",
            content="Content",
            memory_type=MemoryType.EPISODIC,
            metadata=metadata,
        )

        assert item.metadata == metadata
        assert item.metadata["source"] == "user_input"

    def test_memory_item_with_relevance_score(self):
        """Test creating a MemoryItem with custom relevance score."""
        item = MemoryItem(
            id="test-id",
            content="Content",
            memory_type=MemoryType.LONG_TERM,
            relevance_score=0.85,
        )

        assert item.relevance_score == 0.85

    def test_memory_item_timestamps(self):
        """Test that MemoryItem has proper timestamps."""
        from datetime import datetime, timezone

        item = MemoryItem(
            id="test-id",
            content="Content",
            memory_type=MemoryType.SHORT_TERM,
        )

        assert isinstance(item.created_at, datetime)
        assert isinstance(item.accessed_at, datetime)
        assert item.created_at.tzinfo == timezone.utc
        assert item.accessed_at.tzinfo == timezone.utc


# ---------------------------------------------------------------------------
# ForgetCriteria Tests
# ---------------------------------------------------------------------------

class TestForgetCriteria:
    """Tests for ForgetCriteria dataclass."""

    def test_forget_criteria_by_pattern(self):
        """Test creating ForgetCriteria with content pattern."""
        criteria = ForgetCriteria(content_pattern=r"debug.*log")
        assert criteria.content_pattern == r"debug.*log"
        assert criteria.memory_type is None
        assert criteria.older_than_days is None

    def test_forget_criteria_by_type(self):
        """Test creating ForgetCriteria for a specific memory type."""
        criteria = ForgetCriteria(memory_type=MemoryType.EPISODIC)
        assert criteria.memory_type == MemoryType.EPISODIC

    def test_forget_criteria_combined(self):
        """Test creating ForgetCriteria with multiple conditions."""
        criteria = ForgetCriteria(
            memory_type=MemoryType.SHORT_TERM,
            older_than_days=7,
            min_relevance=0.3,
        )

        assert criteria.memory_type == MemoryType.SHORT_TERM
        assert criteria.older_than_days == 7
        assert criteria.min_relevance == 0.3

    def test_forget_criteria_default_is_empty(self):
        """Test that default ForgetCriteria has all None values."""
        criteria = ForgetCriteria()
        assert criteria.memory_type is None
        assert criteria.older_than_days is None
        assert criteria.min_relevance is None
        assert criteria.max_access_count is None
        assert criteria.content_pattern is None
