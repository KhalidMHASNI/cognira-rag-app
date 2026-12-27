"""Embedding providers — OpenAI and local (sentence-transformers / BGE-M3)."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from app.config import settings


class EmbeddingProvider(ABC):
    dimension: int

    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]: ...

    @abstractmethod
    async def embed_query(self, text: str) -> list[float]: ...


class OpenAIEmbeddings(EmbeddingProvider):
    def __init__(self):
        from openai import AsyncOpenAI

        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.embedding_model
        self.dimension = settings.embedding_dimension

    async def embed(self, texts: list[str]) -> list[list[float]]:
        # batch in groups of 100 (OpenAI limit is 2048 but 100 is safer for token limits)
        all_embeddings: list[list[float]] = []
        for i in range(0, len(texts), 100):
            batch = texts[i : i + 100]
            resp = await self.client.embeddings.create(
                input=batch, model=self.model, dimensions=self.dimension
            )
            all_embeddings.extend([d.embedding for d in resp.data])
        return all_embeddings

    async def embed_query(self, text: str) -> list[float]:
        result = await self.embed([text])
        return result[0]


class LocalEmbeddings(EmbeddingProvider):
    """BGE-M3 or any sentence-transformers model, runs on GPU if available."""

    def __init__(self, model_name: str = "BAAI/bge-m3"):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name)
        self.dimension = self.model.get_sentence_embedding_dimension()

    async def embed(self, texts: list[str]) -> list[list[float]]:
        embeddings = self.model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()

    async def embed_query(self, text: str) -> list[float]:
        embedding = self.model.encode([text], normalize_embeddings=True)
        return embedding[0].tolist()


_provider: EmbeddingProvider | None = None


def get_embedding_provider() -> EmbeddingProvider:
    global _provider
    if _provider is None:
        if settings.embedding_provider == "openai":
            _provider = OpenAIEmbeddings()
        else:
            _provider = LocalEmbeddings()
    return _provider
