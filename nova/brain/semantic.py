"""
Semantic Memory — Pinecone + OpenAI Embeddings
Every content piece, nurse reaction, CTR signal embedded as a vector.
Agents query meaning, not keywords. Memory grows every day.
"""
import hashlib
import structlog
from datetime import datetime, timezone
from typing import Any

from openai import OpenAI
from pinecone import Pinecone

from nova.config import PineconeConfig, OpenAIConfig

log = structlog.get_logger()


class SemanticMemory:
    """Pinecone-backed semantic memory for nurse behavior patterns."""

    def __init__(self, pinecone_config: PineconeConfig, openai_config: OpenAIConfig):
        self.pc = Pinecone(api_key=pinecone_config.api_key)
        self.index = self.pc.Index(pinecone_config.index_name)
        self.openai = OpenAI(api_key=openai_config.api_key)
        self.embedding_model = openai_config.embedding_model
        self.dimensions = openai_config.embedding_dimensions

    def _embed(self, text: str) -> list[float]:
        """Generate embedding for text."""
        response = self.openai.embeddings.create(
            model=self.embedding_model,
            input=text,
            dimensions=self.dimensions,
        )
        return response.data[0].embedding

    def _content_hash(self, text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    async def store(
        self,
        content: str,
        category: str,
        metadata: dict[str, Any] | None = None,
        namespace: str = "default",
    ) -> str:
        """Store a piece of content with its semantic embedding."""
        vector_id = f"{category}_{self._content_hash(content)}"
        embedding = self._embed(content)
        meta = {
            "content": content[:1000],  # Pinecone metadata limit
            "category": category,
            "stored_at": datetime.now(timezone.utc).isoformat(),
            **(metadata or {}),
        }
        self.index.upsert(
            vectors=[{"id": vector_id, "values": embedding, "metadata": meta}],
            namespace=namespace,
        )
        log.info("semantic.stored", category=category, id=vector_id)
        return vector_id

    async def query(
        self,
        query: str,
        top_k: int = 10,
        filter_dict: dict | None = None,
        namespace: str = "default",
    ) -> list[dict]:
        """Semantic search — find content by meaning, not keywords."""
        embedding = self._embed(query)
        results = self.index.query(
            vector=embedding,
            top_k=top_k,
            include_metadata=True,
            filter=filter_dict,
            namespace=namespace,
        )
        matches = []
        for match in results.get("matches", []):
            matches.append({
                "id": match["id"],
                "score": match["score"],
                **match.get("metadata", {}),
            })
        log.info("semantic.queried", query=query[:80], results=len(matches))
        return matches

    async def find_best_hooks(
        self,
        persona: str,
        platform: str,
        days: int = 30,
        top_k: int = 10,
    ) -> list[dict]:
        """Brief Writer's primary query — find best-performing hooks."""
        query = (
            f"Highest engagement content hooks for {persona} nurses on {platform} "
            f"in the last {days} days. High save rate, high share rate, positive sentiment."
        )
        return await self.query(
            query=query,
            top_k=top_k,
            filter_dict={"category": "content_performance", "platform": platform},
        )

    async def find_nurse_patterns(
        self,
        pattern_type: str,
        top_k: int = 10,
    ) -> list[dict]:
        """Find behavioral patterns across nurse interactions."""
        query = f"Nurse behavioral pattern: {pattern_type}"
        return await self.query(
            query=query,
            top_k=top_k,
            filter_dict={"category": "behavioral_pattern"},
        )

    async def store_content_performance(
        self,
        content_text: str,
        platform: str,
        persona: str,
        metrics: dict,
    ) -> str:
        """Store content with its performance metrics for future learning."""
        enriched = (
            f"Content on {platform} for {persona}: {content_text}\n"
            f"Performance: CTR={metrics.get('ctr', 0):.2%}, "
            f"save_rate={metrics.get('save_rate', 0):.2%}, "
            f"share_rate={metrics.get('share_rate', 0):.2%}, "
            f"engagement={metrics.get('engagement_rate', 0):.2%}"
        )
        return await self.store(
            content=enriched,
            category="content_performance",
            metadata={
                "platform": platform,
                "persona": persona,
                **metrics,
            },
        )
