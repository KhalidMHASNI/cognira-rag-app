"""Embedding providers — OpenAI, local (sentence-transformers), Ollama, with Redis caching."""

from __future__ import annotations

import hashlib
import json
import logging
from abc import ABC, abstractmethod

from app.config import settings

log = logging.getLogger(__name__)

_redis = None


async def _get_redis():
    global _redis
    if _redis is None:
        try:
            import redis.asyncio as aioredis
            _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
            await _redis.ping()
        except Exception:
            log.warning("Redis unavailable, embedding cache disabled", exc_info=True)
            _redis = False
    return _redis if _redis else None


def _cache_key(text: str) -> str:
    return f"emb:{hashlib.sha256(text.encode()).hexdigest()[:16]}"


class EmbeddingProvider(ABC):
    dimension: int

    @abstractmethod
    async def _embed_raw(self, texts: list[str]) -> list[list[float]]: ...

    async def embed(self, texts: list[str]) -> list[list[float]]:
        redis = await _get_redis()
        if not redis:
            return await self._embed_raw(texts)

        results: list[list[float] | None] = [None] * len(texts)
        to_embed: list[tuple[int, str]] = []

        keys = [_cache_key(t) for t in texts]
        cached = await redis.mget(keys)
        for i, val in enumerate(cached):
            if val:
                results[i] = json.loads(val)
            else:
                to_embed.append((i, texts[i]))

        if to_embed:
            raw_texts = [t for _, t in to_embed]
            embeddings = await self._embed_raw(raw_texts)
            pipe = redis.pipeline()
            for (idx, text), emb in zip(to_embed, embeddings):
                results[idx] = emb
                pipe.setex(_cache_key(text), settings.embedding_cache_ttl, json.dumps(emb))
            await pipe.execute()

        return results  # type: ignore

    async def embed_query(self, text: str) -> list[float]:
        result = await self.embed([text])
        return result[0]


class OpenAIEmbeddings(EmbeddingProvider):
    def __init__(self):
        from openai import AsyncOpenAI
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.embedding_model
        self.dimension = settings.embedding_dimension

    async def _embed_raw(self, texts: list[str]) -> list[list[float]]:
        all_embeddings: list[list[float]] = []
        batch_size = settings.embedding_batch_size
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            resp = await self.client.embeddings.create(
                input=batch, model=self.model, dimensions=self.dimension
            )
            all_embeddings.extend([d.embedding for d in resp.data])
        return all_embeddings


class LocalEmbeddings(EmbeddingProvider):
    def __init__(self, model_name: str = "BAAI/bge-m3"):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name)
        self.dimension = self.model.get_sentence_embedding_dimension()

    async def _embed_raw(self, texts: list[str]) -> list[list[float]]:
        embeddings = self.model.encode(
            texts, normalize_embeddings=True, batch_size=settings.embedding_batch_size,
        )
        return embeddings.tolist()


class OllamaEmbeddings(EmbeddingProvider):
    def __init__(self):
        self.model = settings.ollama_embedding_model
        self.dimension = settings.embedding_dimension

    async def _embed_raw(self, texts: list[str]) -> list[list[float]]:
        import httpx
        results: list[list[float]] = []
        async with httpx.AsyncClient() as client:
            for text in texts:
                resp = await client.post(
                    f"{settings.ollama_base_url}/api/embed",
                    json={"model": self.model, "input": text},
                    timeout=60.0,
                )
                data = resp.json()
                emb = data.get("embeddings", [[]])[0]
                results.append(emb)
        return results


_provider: EmbeddingProvider | None = None


def get_embedding_provider() -> EmbeddingProvider:
    global _provider
    if _provider is None:
        if settings.embedding_provider == "openai":
            _provider = OpenAIEmbeddings()
        elif settings.embedding_provider == "ollama":
            _provider = OllamaEmbeddings()
        else:
            _provider = LocalEmbeddings()
    return _provider
