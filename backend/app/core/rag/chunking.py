"""Semantic chunking: splits documents at topic boundaries using embedding similarity."""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np


@dataclass
class TextChunk:
    content: str
    start_char: int
    end_char: int
    index: int


def _split_sentences(text: str) -> list[tuple[str, int]]:
    """Split text into sentences with their start positions."""
    sentences: list[tuple[str, int]] = []
    # the limit is for text without any punctuation
    for m in re.finditer(r"[^.!?؟\n]{1,2000}[.!?؟\n]*", text):
        s = m.group().strip()
        if s:
            sentences.append((s, m.start()))
    return sentences


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    dot = np.dot(a, b)
    norm = np.linalg.norm(a) * np.linalg.norm(b)
    if norm == 0:
        return 0.0
    return float(dot / norm)


async def semantic_chunk(
    text: str,
    embed_fn,
    similarity_threshold: float = 0.5,
    min_chunk_size: int = 100,
) -> list[TextChunk]:
    """Split text into chunks at semantic boundaries.

    1. Split into sentences
    2. Group consecutive sentences into windows
    3. Embed each window
    4. Find drops in cosine similarity between adjacent windows, the split points
    5. Merge groups smaller than min_chunk_size
    """
    sentences = _split_sentences(text)
    if not sentences:
        return []

    if len(sentences) <= 3:
        return [TextChunk(content=text.strip(), start_char=0, end_char=len(text), index=0)]

    # group into overlapping windows of 3 sentences for stable embeddings
    window_size = 3
    windows: list[str] = []
    for i in range(len(sentences)):
        window_sents = [s for s, _ in sentences[i : i + window_size]]
        windows.append(" ".join(window_sents))

    embeddings = await embed_fn(windows)
    emb_array = np.array(embeddings)

    # compute similarity between consecutive windows
    similarities = []
    for i in range(len(emb_array) - 1):
        sim = _cosine_similarity(emb_array[i], emb_array[i + 1])
        similarities.append(sim)

    if not similarities:
        return [TextChunk(content=text.strip(), start_char=0, end_char=len(text), index=0)]

    # find split points where similarity drops below threshold
    # use percentile-based threshold if fixed threshold yields too few/many splits
    p20 = float(np.percentile(similarities, 20))
    threshold = max(similarity_threshold, p20)

    split_indices: list[int] = []
    for i, sim in enumerate(similarities):
        if sim < threshold:
            split_indices.append(i + 1)

    # build chunks from split points
    groups: list[list[tuple[str, int]]] = []
    prev = 0
    for idx in split_indices:
        group = sentences[prev:idx]
        if group:
            groups.append(group)
        prev = idx
    tail = sentences[prev:]
    if tail:
        groups.append(tail)

    # merge small groups, so a heading stays with the text below it
    merged: list[list[tuple[str, int]]] = []
    buffer: list[tuple[str, int]] = []
    buffer_len = 0
    for group in groups:
        group_text = " ".join(s for s, _ in group)
        group_len = len(group_text)
        if buffer_len < min_chunk_size:
            buffer.extend(group)
            buffer_len += group_len
        else:
            merged.append(buffer)
            buffer = list(group)
            buffer_len = group_len
    if buffer:
        if merged and buffer_len < min_chunk_size:
            merged[-1].extend(buffer)
        else:
            merged.append(buffer)

    chunks: list[TextChunk] = []
    for i, group in enumerate(merged):
        content = " ".join(s for s, _ in group)
        start = group[0][1]
        last_sent = group[-1]
        end = last_sent[1] + len(last_sent[0])
        chunks.append(TextChunk(content=content, start_char=start, end_char=end, index=i))

    return chunks
