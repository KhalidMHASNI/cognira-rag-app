"""Embedding providers — OpenAI, local (sentence-transformers), Ollama, with Redis caching."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from abc import ABC, abstractmethod

from app.config import settings

log = logging.getLogger(__name__)

_redis = None


async def get_redis():
    """The Redis client, or None while Redis cannot be reached."""
    global _redis
    if _redis is None:
        import redis.asyncio as aioredis
        _redis = aioredis.from_url(
            settings.redis_url, decode_responses=True, socket_connect_timeout=2
        )
    try:
        await _redis.ping()
    except Exception:
        log.warning("Redis unavailable", exc_info=True)
        return None
    return _redis


def _cache_key(model: str, text: str) -> str:
    return f"emb:{hashlib.sha256(f'{model}:{text}'.encode()).hexdigest()}"


class EmbeddingProvider(ABC):
    name: str  # part of the cache key, so another model never reuses old vectors

    @abstractmethod
    async def _embed_raw(self, texts: list[str]) -> list[list[float]]: ...

    async def embed(self, texts: list[str]) -> list[list[float]]:
        redis = await get_redis()
        if not redis:
            return await self._embed_raw(texts)

        results: list[list[float] | None] = [None] * len(texts)
        to_embed: list[tuple[int, str]] = []

        keys = [_cache_key(self.name, t) for t in texts]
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
            for (idx, text), emb in zip(to_embed, embeddings, strict=True):
                results[idx] = emb
                pipe.setex(_cache_key(self.name, text), settings.embedding_cache_ttl, json.dumps(emb))
            await pipe.execute()

        return results  # type: ignore

    async def embed_query(self, text: str) -> list[float]:
        result = await self.embed([text])
        return result[0]


class OpenAIEmbeddings(EmbeddingProvider):
    def __init__(self):
        from openai import AsyncOpenAI
        base_url = settings.embedding_base_url or settings.openai_base_url
        self.client = AsyncOpenAI(
            api_key=settings.openai_api_key or "not-needed", base_url=base_url or None
        )
        self.model = settings.embedding_model
        self.name = f"{base_url or 'openai'}/{self.model}"
        # only OpenAI's own models can shorten their vectors
        self.options = {} if base_url else {"dimensions": settings.embedding_dimension}

    async def _embed_raw(self, texts: list[str]) -> list[list[float]]:
        all_embeddings: list[list[float]] = []
        batch_size = settings.embedding_batch_size
        for i in range(0, len(texts), batch_size):
            resp = await self.client.embeddings.create(
                input=texts[i : i + batch_size], model=self.model, **self.options
            )
            all_embeddings.extend([d.embedding for d in resp.data])
        return all_embeddings


class LocalEmbeddings(EmbeddingProvider):
    def __init__(self, model_name: str = "BAAI/bge-m3"):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name)
        self.name = f"local/{model_name}"

    async def _embed_raw(self, texts: list[str]) -> list[list[float]]:
        embeddings = await asyncio.to_thread(
            self.model.encode,
            texts, normalize_embeddings=True, batch_size=settings.embedding_batch_size,
        )
        return embeddings.tolist()


class OllamaEmbeddings(EmbeddingProvider):
    def __init__(self):
        self.model = settings.ollama_embedding_model
        self.name = f"ollama/{self.model}"

    async def _embed_raw(self, texts: list[str]) -> list[list[float]]:
        import httpx
        results: list[list[float]] = []
        batch_size = settings.embedding_batch_size
        async with httpx.AsyncClient(timeout=300.0) as client:
            for i in range(0, len(texts), batch_size):
                resp = await client.post(
                    f"{settings.ollama_base_url.rstrip('/')}/api/embed",
                    json={"model": self.model, "input": texts[i : i + batch_size]},
                )
                resp.raise_for_status()
                results.extend(resp.json()["embeddings"])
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
