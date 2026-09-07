"""Bounded vLLM embedding and reranker adapters, enabled only by explicit configuration."""

import math
from collections.abc import Sequence

from smc.adapters.runners.vllm_planning_model import VllmPlanningModel


class VllmEmbeddings:
    def __init__(self, base_url: str, model: str, timeout_seconds: float = 30) -> None:
        self._client = VllmPlanningModel(base_url, model, timeout_seconds)
        self._model = model
        self._cache: dict[str, list[float]] = {}

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        pending = list(dict.fromkeys(text for text in texts if text not in self._cache))
        for offset in range(0, len(pending), 16):
            batch = pending[offset : offset + 16]
            response = self._client._post(
                "/v1/embeddings",
                {
                    "model": self._model,
                    "input": batch,
                    "encoding_format": "float",
                },
            )
            items = response.get("data")
            if response.get("model") != self._model or not isinstance(items, list):
                raise ValueError("invalid embeddings response")
            vectors: dict[int, list[float]] = {}
            for item in items:
                if not isinstance(item, dict):
                    raise ValueError("invalid embedding item")
                index, vector = item.get("index"), item.get("embedding")
                if (
                    type(index) is not int
                    or index in vectors
                    or not 0 <= index < len(batch)
                    or not isinstance(vector, list)
                    or not vector
                    or any(
                        type(value) not in (int, float) or not math.isfinite(value)
                        for value in vector
                    )
                ):
                    raise ValueError("invalid embedding vector")
                vectors[index] = [float(value) for value in vector]
            if set(vectors) != set(range(len(batch))):
                raise ValueError("missing embeddings")
            for index, text in enumerate(batch):
                self._cache[text] = vectors[index]
        result = [list(self._cache[text]) for text in texts]
        if len(self._cache) > 4096:
            self._cache.clear()
        return result


class VllmReranker:
    def __init__(self, base_url: str, model: str, timeout_seconds: float = 30) -> None:
        self._client = VllmPlanningModel(base_url, model, timeout_seconds)
        self._model = model

    def score(self, query: str, documents: Sequence[str]) -> list[float]:
        response = self._client._post(
            "/rerank",
            {
                "model": self._model,
                "query": query,
                "documents": list(documents),
                "top_n": len(documents),
            },
        )
        items = response.get("results")
        if not isinstance(items, list):
            raise ValueError("invalid reranking response")
        scores: dict[int, float] = {}
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("invalid reranking item")
            index, score = item.get("index"), item.get("relevance_score")
            if (
                type(index) is not int
                or index in scores
                or not 0 <= index < len(documents)
                or not isinstance(score, (int, float))
                or isinstance(score, bool)
                or not math.isfinite(score)
            ):
                raise ValueError("invalid reranking score")
            scores[index] = float(score)
        if set(scores) != set(range(len(documents))):
            raise ValueError("missing reranking scores")
        return [scores[index] for index in range(len(documents))]
