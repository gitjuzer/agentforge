"""
Memory management system for AgentForge.

Provides a unified interface over four memory backends -- short-term,
long-term, episodic, and semantic -- each optimised for a different
retention and retrieval pattern.  Includes a measurement framework that
tracks recall accuracy, retrieval latency, staleness, and efficiency.

Key components
--------------
- **ShortTermMemory** -- in-memory LRU cache with automatic summarisation
- **LongTermMemory** -- ChromaDB-backed vector store for project knowledge
- **EpisodicMemory** -- SQLAlchemy-backed task execution log
- **SemanticMemory** -- code embedding store for codebase understanding
- **MemoryMeasurement** -- quantitative health metrics for the memory system
- **MemoryManager** -- unified facade with ``store``, ``retrieve``, ``forget``,
  and ``measure`` methods
"""

from __future__ import annotations

import hashlib
import logging
import time
from abc import ABC, abstractmethod
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Tuple

from sqlalchemy import delete, desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import MemoryEntry

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Domain types
# ---------------------------------------------------------------------------

class MemoryType(str, Enum):
    """Recognised memory backend categories."""

    SHORT_TERM = "short_term"
    LONG_TERM = "long_term"
    EPISODIC = "episodic"
    SEMANTIC = "semantic"


@dataclass
class MemoryItem:
    """Unified representation of a stored memory regardless of backend."""

    id: str
    content: str
    memory_type: MemoryType
    relevance_score: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    accessed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    access_count: int = 0


@dataclass
class MemoryMetrics:
    """Quantitative health metrics for the memory system."""

    recall_accuracy: float = 0.0       # 0-1 : fraction of relevant items actually retrieved
    retrieval_latency_ms: float = 0.0  # average lookup time
    memory_staleness_days: float = 0.0 # mean age of most-accessed memories
    storage_efficiency: float = 0.0    # ratio of accessed-at-least-once to total
    total_entries: int = 0
    entries_by_type: Dict[str, int] = field(default_factory=dict)


@dataclass
class ForgetCriteria:
    """Criteria for memory eviction / pruning."""

    memory_type: Optional[MemoryType] = None
    older_than_days: Optional[int] = None
    min_relevance: Optional[float] = None
    max_access_count: Optional[int] = None
    content_pattern: Optional[str] = None


# ---------------------------------------------------------------------------
# Abstract backend interface
# ---------------------------------------------------------------------------

class MemoryBackend(ABC):
    """Interface that all memory backends implement."""

    @abstractmethod
    async def store(self, item: MemoryItem) -> str:
        """Store a memory item and return its id."""

    @abstractmethod
    async def retrieve(self, query: str, top_k: int = 5) -> List[MemoryItem]:
        """Retrieve the *top_k* most relevant items for *query*."""

    @abstractmethod
    async def forget(self, criteria: ForgetCriteria) -> int:
        """Delete items matching *criteria*. Return count deleted."""

    @abstractmethod
    async def count(self) -> int:
        """Return total number of items in this backend."""


# ---------------------------------------------------------------------------
# ShortTermMemory -- in-memory LRU cache
# ---------------------------------------------------------------------------

class ShortTermMemory(MemoryBackend):
    """Fast, in-memory LRU cache for conversation context.

    When the cache exceeds ``max_entries`` the oldest items are evicted.
    A summarisation callback is invoked before eviction so that important
    context can be condensed and promoted to long-term memory.
    """

    def __init__(
        self,
        max_entries: int = 200,
        summarise_threshold: int = 150,
        on_summarise: Optional[Any] = None,
    ) -> None:
        self._max = max_entries
        self._summarise_threshold = summarise_threshold
        # on_summarise: async callable(List[MemoryItem]) -> Optional[str]
        self._on_summarise = on_summarise
        self._cache: OrderedDict[str, MemoryItem] = OrderedDict()

    async def store(self, item: MemoryItem) -> str:
        item.memory_type = MemoryType.SHORT_TERM
        self._cache[item.id] = item
        self._cache.move_to_end(item.id)

        # Trigger summarisation if threshold breached.
        if len(self._cache) >= self._summarise_threshold and self._on_summarise:
            await self._trigger_summarise()

        # Hard eviction at max.
        while len(self._cache) > self._max:
            self._cache.popitem(last=False)

        return item.id

    async def retrieve(self, query: str, top_k: int = 5) -> List[MemoryItem]:
        """Simple substring relevance search over cached items."""
        query_lower = query.lower()
        scored: List[Tuple[float, MemoryItem]] = []

        for item in self._cache.values():
            content_lower = item.content.lower()
            # Compute a naive relevance: fraction of query tokens present.
            tokens = query_lower.split()
            if not tokens:
                continue
            hits = sum(1 for t in tokens if t in content_lower)
            score = hits / len(tokens)
            if score > 0:
                item.access_count += 1
                item.accessed_at = datetime.now(timezone.utc)
                scored.append((score, item))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item for _, item in scored[:top_k]]

    async def forget(self, criteria: ForgetCriteria) -> int:
        keys_to_delete: List[str] = []
        now = datetime.now(timezone.utc)

        for key, item in self._cache.items():
            if criteria.older_than_days is not None:
                age = (now - item.created_at).days
                if age < criteria.older_than_days:
                    continue
            if criteria.max_access_count is not None:
                if item.access_count > criteria.max_access_count:
                    continue
            if criteria.content_pattern is not None:
                import re
                if not re.search(criteria.content_pattern, item.content, re.IGNORECASE):
                    continue
            keys_to_delete.append(key)

        for k in keys_to_delete:
            del self._cache[k]
        return len(keys_to_delete)

    async def count(self) -> int:
        return len(self._cache)

    async def _trigger_summarise(self) -> None:
        """Summarise the oldest half of the cache via the callback."""
        items = list(self._cache.values())
        oldest_half = items[: len(items) // 2]
        try:
            if self._on_summarise:
                await self._on_summarise(oldest_half)
        except Exception:
            logger.exception("Summarisation callback failed.")


# ---------------------------------------------------------------------------
# LongTermMemory -- ChromaDB vector store
# ---------------------------------------------------------------------------

class LongTermMemory(MemoryBackend):
    """Persistent vector-similarity store backed by ChromaDB.

    Stores project knowledge: architectural decisions, patterns, solutions.
    Falls back gracefully when ChromaDB is unavailable.
    """

    COLLECTION_NAME: str = "agentforge_long_term"

    def __init__(self, chroma_client: Optional[Any] = None, persist_dir: str = "./chromadb") -> None:
        self._client = chroma_client
        self._persist_dir = persist_dir
        self._collection: Optional[Any] = None

    async def _ensure_collection(self) -> Any:
        """Lazily initialise the ChromaDB collection."""
        if self._collection is not None:
            return self._collection

        if self._client is None:
            try:
                import chromadb
                self._client = chromadb.Client(chromadb.Settings(
                    chroma_db_impl="duckdb+parquet",
                    persist_directory=self._persist_dir,
                    anonymized_telemetry=False,
                ))
            except Exception:
                logger.warning("ChromaDB unavailable -- long-term memory is disabled.")
                return None

        self._collection = self._client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        return self._collection

    async def store(self, item: MemoryItem) -> str:
        item.memory_type = MemoryType.LONG_TERM
        collection = await self._ensure_collection()
        if collection is None:
            logger.warning("Skipping long-term store -- no ChromaDB collection.")
            return item.id

        metadata = {
            "created_at": item.created_at.isoformat(),
            "relevance_score": item.relevance_score,
            **{k: str(v) for k, v in item.metadata.items()},
        }

        collection.upsert(
            ids=[item.id],
            documents=[item.content],
            metadatas=[metadata],
        )
        return item.id

    async def retrieve(self, query: str, top_k: int = 5) -> List[MemoryItem]:
        collection = await self._ensure_collection()
        if collection is None:
            return []

        try:
            results = collection.query(query_texts=[query], n_results=top_k)
        except Exception:
            logger.exception("ChromaDB query failed.")
            return []

        items: List[MemoryItem] = []
        if results and results.get("ids"):
            for idx, doc_id in enumerate(results["ids"][0]):
                doc = results["documents"][0][idx] if results.get("documents") else ""
                distance = results["distances"][0][idx] if results.get("distances") else 0.0
                meta = results["metadatas"][0][idx] if results.get("metadatas") else {}
                items.append(MemoryItem(
                    id=doc_id,
                    content=doc,
                    memory_type=MemoryType.LONG_TERM,
                    relevance_score=max(0.0, 1.0 - distance),
                    metadata=meta,
                ))
        return items

    async def forget(self, criteria: ForgetCriteria) -> int:
        collection = await self._ensure_collection()
        if collection is None:
            return 0

        # ChromaDB doesn't support complex predicates well -- delete by id if
        # criteria includes content_pattern, otherwise fall back to deleting all.
        try:
            if criteria.content_pattern:
                # Fetch, filter, delete.
                all_items = collection.get()
                ids_to_delete: List[str] = []
                import re
                for idx, doc in enumerate(all_items.get("documents", [])):
                    if re.search(criteria.content_pattern, doc, re.IGNORECASE):
                        ids_to_delete.append(all_items["ids"][idx])
                if ids_to_delete:
                    collection.delete(ids=ids_to_delete)
                return len(ids_to_delete)
            else:
                # No targeted criteria -- refuse to delete everything blindly.
                logger.warning("LongTermMemory.forget() requires content_pattern or specific criteria.")
                return 0
        except Exception:
            logger.exception("Failed to forget long-term memories.")
            return 0

    async def count(self) -> int:
        collection = await self._ensure_collection()
        if collection is None:
            return 0
        return collection.count()


# ---------------------------------------------------------------------------
# EpisodicMemory -- SQLAlchemy-backed execution log
# ---------------------------------------------------------------------------

class EpisodicMemory(MemoryBackend):
    """Stores task-execution episodes: what was attempted, which model was
    used, whether it succeeded, and what the outcome was.

    Backed by the ``memory_entries`` table with ``memory_type = 'episodic'``.
    """

    def __init__(self, db_session: AsyncSession) -> None:
        self._db = db_session

    async def store(self, item: MemoryItem) -> str:
        item.memory_type = MemoryType.EPISODIC
        entry = MemoryEntry(
            memory_type=MemoryType.EPISODIC.value,
            content=item.content,
            embedding_id=item.id,
            relevance_score=item.relevance_score,
            created_at=item.created_at,
            accessed_at=item.accessed_at,
            access_count=item.access_count,
        )
        self._db.add(entry)
        await self._db.commit()
        await self._db.refresh(entry)
        return str(entry.id)

    async def retrieve(self, query: str, top_k: int = 5) -> List[MemoryItem]:
        """Keyword search over episodic entries (simple LIKE matching)."""
        pattern = f"%{query}%"
        stmt = (
            select(MemoryEntry)
            .where(
                MemoryEntry.memory_type == MemoryType.EPISODIC.value,
                MemoryEntry.content.ilike(pattern),
            )
            .order_by(desc(MemoryEntry.created_at))
            .limit(top_k)
        )
        result = await self._db.execute(stmt)
        rows = result.scalars().all()

        items: List[MemoryItem] = []
        for row in rows:
            # Bump access stats.
            row.access_count = (row.access_count or 0) + 1
            row.accessed_at = datetime.now(timezone.utc)

            items.append(MemoryItem(
                id=str(row.id),
                content=row.content,
                memory_type=MemoryType.EPISODIC,
                relevance_score=row.relevance_score or 0.0,
                created_at=row.created_at,
                accessed_at=row.accessed_at,
                access_count=row.access_count,
            ))
        await self._db.commit()
        return items

    async def forget(self, criteria: ForgetCriteria) -> int:
        conditions = [MemoryEntry.memory_type == MemoryType.EPISODIC.value]

        if criteria.older_than_days is not None:
            cutoff = datetime.now(timezone.utc) - timedelta(days=criteria.older_than_days)
            conditions.append(MemoryEntry.created_at < cutoff)

        if criteria.min_relevance is not None:
            conditions.append(MemoryEntry.relevance_score < criteria.min_relevance)

        if criteria.max_access_count is not None:
            conditions.append(MemoryEntry.access_count <= criteria.max_access_count)

        stmt = delete(MemoryEntry).where(*conditions)
        result = await self._db.execute(stmt)
        await self._db.commit()
        return result.rowcount  # type: ignore[return-value]

    async def count(self) -> int:
        stmt = select(func.count()).select_from(MemoryEntry).where(
            MemoryEntry.memory_type == MemoryType.EPISODIC.value,
        )
        result = await self._db.execute(stmt)
        return result.scalar_one()


# ---------------------------------------------------------------------------
# SemanticMemory -- code-embedding store
# ---------------------------------------------------------------------------

class SemanticMemory(MemoryBackend):
    """Stores code embeddings for codebase understanding: file summaries,
    function signatures, module dependency graphs.

    Uses ChromaDB with a separate collection from ``LongTermMemory``.
    """

    COLLECTION_NAME: str = "agentforge_semantic"

    def __init__(self, chroma_client: Optional[Any] = None, persist_dir: str = "./chromadb") -> None:
        self._client = chroma_client
        self._persist_dir = persist_dir
        self._collection: Optional[Any] = None

    async def _ensure_collection(self) -> Any:
        if self._collection is not None:
            return self._collection

        if self._client is None:
            try:
                import chromadb
                self._client = chromadb.Client(chromadb.Settings(
                    chroma_db_impl="duckdb+parquet",
                    persist_directory=self._persist_dir,
                    anonymized_telemetry=False,
                ))
            except Exception:
                logger.warning("ChromaDB unavailable -- semantic memory is disabled.")
                return None

        self._collection = self._client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        return self._collection

    async def store(self, item: MemoryItem) -> str:
        item.memory_type = MemoryType.SEMANTIC
        collection = await self._ensure_collection()
        if collection is None:
            return item.id

        metadata = {
            "created_at": item.created_at.isoformat(),
            "file_path": item.metadata.get("file_path", ""),
            "symbol_type": item.metadata.get("symbol_type", ""),
            "language": item.metadata.get("language", ""),
        }

        collection.upsert(
            ids=[item.id],
            documents=[item.content],
            metadatas=[metadata],
        )
        return item.id

    async def retrieve(self, query: str, top_k: int = 5) -> List[MemoryItem]:
        collection = await self._ensure_collection()
        if collection is None:
            return []

        try:
            results = collection.query(query_texts=[query], n_results=top_k)
        except Exception:
            logger.exception("ChromaDB semantic query failed.")
            return []

        items: List[MemoryItem] = []
        if results and results.get("ids"):
            for idx, doc_id in enumerate(results["ids"][0]):
                doc = results["documents"][0][idx] if results.get("documents") else ""
                distance = results["distances"][0][idx] if results.get("distances") else 0.0
                meta = results["metadatas"][0][idx] if results.get("metadatas") else {}
                items.append(MemoryItem(
                    id=doc_id,
                    content=doc,
                    memory_type=MemoryType.SEMANTIC,
                    relevance_score=max(0.0, 1.0 - distance),
                    metadata=meta,
                ))
        return items

    async def forget(self, criteria: ForgetCriteria) -> int:
        collection = await self._ensure_collection()
        if collection is None:
            return 0

        try:
            if criteria.content_pattern:
                import re
                all_items = collection.get()
                ids_to_delete: List[str] = []
                for idx, doc in enumerate(all_items.get("documents", [])):
                    if re.search(criteria.content_pattern, doc, re.IGNORECASE):
                        ids_to_delete.append(all_items["ids"][idx])
                if ids_to_delete:
                    collection.delete(ids=ids_to_delete)
                return len(ids_to_delete)
            return 0
        except Exception:
            logger.exception("Failed to forget semantic memories.")
            return 0

    async def count(self) -> int:
        collection = await self._ensure_collection()
        if collection is None:
            return 0
        return collection.count()


# ---------------------------------------------------------------------------
# MemoryMeasurement
# ---------------------------------------------------------------------------

class MemoryMeasurement:
    """Compute quantitative health metrics for the memory subsystem.

    Metrics
    -------
    - **recall_accuracy**: ratio of queries that returned at least one relevant
      result (relevance > threshold) to total queries.
    - **retrieval_latency**: rolling average of retrieval call durations.
    - **memory_staleness**: mean age of the top-accessed memories.
    - **storage_efficiency**: ratio of memories accessed at least once to total.
    """

    RELEVANCE_THRESHOLD: float = 0.3

    def __init__(self) -> None:
        self._query_count: int = 0
        self._relevant_query_count: int = 0
        self._latency_samples: List[float] = []
        self._max_samples: int = 1000

    def record_query(self, latency_ms: float, results: List[MemoryItem]) -> None:
        """Record metrics for a single retrieval call."""
        self._query_count += 1
        if any(r.relevance_score >= self.RELEVANCE_THRESHOLD for r in results):
            self._relevant_query_count += 1

        self._latency_samples.append(latency_ms)
        if len(self._latency_samples) > self._max_samples:
            self._latency_samples = self._latency_samples[-self._max_samples:]

    async def compute(self, db_session: AsyncSession) -> MemoryMetrics:
        """Compute a full ``MemoryMetrics`` snapshot."""
        # Recall accuracy.
        recall = (
            self._relevant_query_count / self._query_count
            if self._query_count > 0
            else 0.0
        )

        # Retrieval latency.
        avg_latency = (
            sum(self._latency_samples) / len(self._latency_samples)
            if self._latency_samples
            else 0.0
        )

        # Memory staleness: average age of top-10 most-accessed memories.
        top_accessed_stmt = (
            select(MemoryEntry)
            .order_by(desc(MemoryEntry.access_count))
            .limit(10)
        )
        result = await db_session.execute(top_accessed_stmt)
        top_rows = result.scalars().all()

        now = datetime.now(timezone.utc)
        if top_rows:
            ages = []
            for row in top_rows:
                created = row.created_at
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                ages.append((now - created).total_seconds() / 86400.0)
            staleness = sum(ages) / len(ages)
        else:
            staleness = 0.0

        # Storage efficiency: accessed-at-least-once / total.
        total_stmt = select(func.count()).select_from(MemoryEntry)
        total_result = await db_session.execute(total_stmt)
        total_entries = total_result.scalar_one()

        accessed_stmt = select(func.count()).select_from(MemoryEntry).where(
            MemoryEntry.access_count > 0,
        )
        accessed_result = await db_session.execute(accessed_stmt)
        accessed_entries = accessed_result.scalar_one()

        efficiency = accessed_entries / total_entries if total_entries > 0 else 0.0

        # Entries by type.
        type_stmt = (
            select(MemoryEntry.memory_type, func.count())
            .group_by(MemoryEntry.memory_type)
        )
        type_result = await db_session.execute(type_stmt)
        entries_by_type = {row[0]: row[1] for row in type_result.all()}

        return MemoryMetrics(
            recall_accuracy=round(recall, 4),
            retrieval_latency_ms=round(avg_latency, 2),
            memory_staleness_days=round(staleness, 2),
            storage_efficiency=round(efficiency, 4),
            total_entries=total_entries,
            entries_by_type=entries_by_type,
        )


# ---------------------------------------------------------------------------
# MemoryManager -- unified facade
# ---------------------------------------------------------------------------

class MemoryManager:
    """Unified facade over all memory backends.

    Provides a single ``store`` / ``retrieve`` / ``forget`` / ``measure``
    interface while delegating to the appropriate backend based on
    ``MemoryType``.

    Usage::

        manager = MemoryManager(db_session)
        await manager.store("Some important decision", MemoryType.LONG_TERM)
        results = await manager.retrieve("important decision", MemoryType.LONG_TERM, top_k=3)
        metrics = await manager.measure()
    """

    def __init__(
        self,
        db_session: AsyncSession,
        *,
        chroma_client: Optional[Any] = None,
        persist_dir: str = "./chromadb",
        short_term_max: int = 200,
        on_summarise: Optional[Any] = None,
    ) -> None:
        self._db = db_session
        self._measurement = MemoryMeasurement()

        # Instantiate backends.
        self._backends: Dict[MemoryType, MemoryBackend] = {
            MemoryType.SHORT_TERM: ShortTermMemory(
                max_entries=short_term_max,
                on_summarise=on_summarise,
            ),
            MemoryType.LONG_TERM: LongTermMemory(
                chroma_client=chroma_client,
                persist_dir=persist_dir,
            ),
            MemoryType.EPISODIC: EpisodicMemory(db_session),
            MemoryType.SEMANTIC: SemanticMemory(
                chroma_client=chroma_client,
                persist_dir=persist_dir,
            ),
        }

    def _backend(self, memory_type: MemoryType) -> MemoryBackend:
        return self._backends[memory_type]

    @staticmethod
    def _make_id(content: str, memory_type: MemoryType) -> str:
        """Generate a deterministic id from content and type."""
        raw = f"{memory_type.value}:{content}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    # -- Public API --------------------------------------------------------

    async def store(
        self,
        content: str,
        memory_type: MemoryType,
        *,
        relevance_score: float = 0.5,
        metadata: Optional[Dict[str, Any]] = None,
        item_id: Optional[str] = None,
    ) -> str:
        """Store a piece of information into the specified memory backend.

        Returns the assigned item id.
        """
        item = MemoryItem(
            id=item_id or self._make_id(content, memory_type),
            content=content,
            memory_type=memory_type,
            relevance_score=relevance_score,
            metadata=metadata or {},
        )
        backend = self._backend(memory_type)
        stored_id = await backend.store(item)
        logger.debug("Stored memory [%s] id=%s (type=%s)", stored_id, item.id, memory_type.value)
        return stored_id

    async def retrieve(
        self,
        query: str,
        memory_type: MemoryType,
        top_k: int = 5,
    ) -> List[MemoryItem]:
        """Retrieve the most relevant memories matching *query*.

        Retrieval latency and recall are tracked for the measurement subsystem.
        """
        backend = self._backend(memory_type)

        start = time.monotonic()
        results = await backend.retrieve(query, top_k=top_k)
        elapsed_ms = (time.monotonic() - start) * 1000.0

        self._measurement.record_query(elapsed_ms, results)

        logger.debug(
            "Retrieved %d items from %s in %.1fms for query '%.40s...'",
            len(results), memory_type.value, elapsed_ms, query,
        )
        return results

    async def retrieve_all(
        self,
        query: str,
        top_k: int = 5,
    ) -> Dict[MemoryType, List[MemoryItem]]:
        """Query all backends and return results grouped by type."""
        results: Dict[MemoryType, List[MemoryItem]] = {}
        for mem_type in MemoryType:
            results[mem_type] = await self.retrieve(query, mem_type, top_k=top_k)
        return results

    async def forget(self, criteria: ForgetCriteria) -> int:
        """Remove memories matching *criteria*.

        If ``criteria.memory_type`` is set, only that backend is affected.
        Otherwise all backends are cleaned.
        """
        total_deleted = 0

        if criteria.memory_type is not None:
            backend = self._backend(criteria.memory_type)
            total_deleted = await backend.forget(criteria)
        else:
            for backend in self._backends.values():
                total_deleted += await backend.forget(criteria)

        logger.info("Forgot %d memory items (criteria=%s)", total_deleted, criteria)
        return total_deleted

    async def measure(self) -> MemoryMetrics:
        """Compute and return current memory health metrics."""
        return await self._measurement.compute(self._db)

    # -- Backend access (for advanced use) ---------------------------------

    def get_backend(self, memory_type: MemoryType) -> MemoryBackend:
        """Return the raw backend for direct operations."""
        return self._backend(memory_type)
