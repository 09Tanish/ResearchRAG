import json

import pytest
from fastapi import HTTPException

from researchrag.modules.library import retrieval


def test_chunk_coverage() -> None:
    content = "".join(f"sample {i} " for i in range(1000))
    parts = retrieval.chunks(content)
    assert all(0 < len(part) <= 1000 for part in parts)
    assert parts[0] + "".join(part[120:] for part in parts[1:]) == content
    assert len(json.loads(retrieval.local_vector("cobalt"))) == 384


@pytest.mark.anyio
async def test_external_vectors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RR_OPENAI_KEY", "fixture")
    rows = [{"index": i, "embedding": [float(i + 1)] * 384} for i in (1, 0)]

    async def provider(endpoint: str, body: dict[str, object]) -> dict[str, object]:
        assert endpoint == "embeddings" and body["dimensions"] == 384
        return {"data": rows}

    monkeypatch.setattr(retrieval, "provider", provider)
    model, vectors = await retrieval.embed(["one", "two"])
    assert model == "text-embedding-3-small"
    assert [json.loads(v)[0] for v in vectors] == [1, 2]
    rows.pop()
    with pytest.raises(HTTPException) as err:
        await retrieval.embed(["one", "two"])
    assert err.value.status_code == 503
