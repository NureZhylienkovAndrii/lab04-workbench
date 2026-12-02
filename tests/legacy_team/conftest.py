import pytest

import workbench.nodes


@pytest.fixture(autouse=True)
def disable_real_retrieval(monkeypatch):
    def fake_retrieve(query):
        return {
            "kb_context": "",
            "kb_sources": [],
            "kb_status": "not_found",
            "kb_error": "",
            "kb_seconds": 0.0,
            "embedding_calls": 0,
        }

    monkeypatch.setattr(
        workbench.nodes,
        "retrieve",
        fake_retrieve,
    )
