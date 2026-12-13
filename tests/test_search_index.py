"""Check the committed search index and measure retrieval against answers in the PDF.

The quality test embeds each visitor question separately with the pinned q8 model.
The structure and PDF checks also run without the optional model dependencies.
"""

import json
import re
import shutil

import pytest

from scripts import build_search_index as search

# Each answer must occur in a retrieved passage starting on the cited physical PDF page.
QUESTIONS = [
    ("What causes cascading delays at popular charging stations?", 1, r"uncoordinated charging"),
    ("Which queueing theory did Keskin use for stochastic waiting times?", 1, r"M/G/1"),
    ("What speed is used as the reference for energy consumption?", 2, r"80\s*km/h"),
    ("What is the speed limit on the upper-branch highway?", 2, r"60[–-]120"),
    ("What charging efficiency is assumed when calculating the bill?", 2, r"0\.95"),
    ("How does charging power change above 80%?", 2, r"5\s*kW floor"),
    ("How often does simulated annealing lower its temperature?", 2, r"30 iterations"),
    ("How many elite individuals does the genetic algorithm keep?", 2, r"2 best"),
    ("Did adaptive inertia significantly outperform static inertia?", 2, r"0\.30"),
    ("How do learners improve during the learner phase of TLBO?", 3, r"peer interaction"),
    ("How many actions can the DQN choose from at a station?", 3, r"20 compound actions"),
    ("Which replay method is used to train the dueling DQN?", 3, r"Prioritized Experience Replay"),
    ("How much more expensive is charging in the Double-Premium scenario?", 3, r"25\s*%"),
    ("Which statistical correction was used for the paired benchmark comparisons?", 3, r"Holm correction"),
    ("Which optimizer performed best under congestion?", 3, r"2331\.8"),
    ("What was the GA mean objective on Single-Small?", 4, r"281\.5"),
    ("How did 45 particles compare with 30 in the swarm size experiment?", 4, r"2010\.1"),
    ("Why does the DQN spend so much on charging?", 5, r"6\.7 times cheaper"),
    ("What happened when the genetic algorithm population was reduced to 30?", 5, r"2201\.2"),
    ("What hybrid optimization using simulated annealing is proposed?", 5, r"intensive local search"),
]
INDEX = json.loads(search.OUT.read_text(encoding="utf-8"))


def test_index_structure() -> None:
    """Check the model identity, vector dimensions and document boundaries."""
    items = INDEX["passages"]
    assert (INDEX["model"], INDEX["revision"], INDEX["dtype"]) == (search.MODEL, search.REVISION, "q8")
    assert search.load_vectors(INDEX).shape == (len(items), 384)
    assert {p["doc"] for p in items} == {"EV_Fleet_Routing_Optimization.pdf"}
    assert all(p["section"] and "@" not in p["text"] for p in items)
    assert items[0]["section"] == "Abstract"
    assert items[-1]["section"].endswith("Conclusion")


@pytest.mark.skipif(not all(shutil.which(tool) for tool in ("pdftotext", "pdfinfo")), reason="Poppler required")
def test_index_matches_pdf() -> None:
    """Re-run the page and number checks even when the model is unavailable."""
    assert INDEX["passages"] == search.passages()


@pytest.fixture(scope="module")
def embed() -> search.Embedder:
    """Use the pinned tokenizer and model when both are available locally."""
    pytest.importorskip("onnxruntime")
    hub = pytest.importorskip("huggingface_hub")
    pytest.importorskip("tokenizers")
    for name in ("tokenizer.json", search.ONNX_FILE):
        if not isinstance(hub.try_to_load_from_cache(search.MODEL, name, revision=search.REVISION), str):
            pytest.skip("Build the search index once to cache the pinned model")
    return search.Embedder()


def test_index_matches_model(embed: search.Embedder) -> None:
    """Compare stored vectors with fresh embeddings from across the paper."""
    items = INDEX["passages"]
    vectors = search.load_vectors(INDEX)
    for i in (0, len(items) // 2, len(items) - 1):
        fresh = embed([search.embed_text(items[i])])[0]
        assert float(fresh @ vectors[i]) > 0.97


def test_hit_at_3(embed: search.Embedder) -> None:
    """Count hits only when both the answer text and its page match."""
    passages = INDEX["passages"]
    vectors = search.load_vectors(INDEX)
    queries = embed([question for question, _, _ in QUESTIONS])
    misses = []
    for (question, page, answer), query in zip(QUESTIONS, queries, strict=True):
        top = [passages[i] for i in search.rank(question, query, passages, vectors)[:3]]
        if not any(p["page"] == page and re.search(answer, p["text"], re.IGNORECASE) for p in top):
            misses.append(question)
    hits = len(QUESTIONS) - len(misses)
    print(f"hit@3 = {hits}/{len(QUESTIONS)} ({hits / len(QUESTIONS):.1%}). Misses: {misses}")
    assert hits / len(QUESTIONS) >= 0.75
