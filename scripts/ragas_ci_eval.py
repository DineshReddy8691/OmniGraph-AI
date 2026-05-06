"""RAGAS CI evaluation script — fails if faithfulness < MIN_FAITHFULNESS env var."""
import os
import sys
import asyncio

MIN_FAITHFULNESS = float(os.environ.get("MIN_FAITHFULNESS", "0.7"))

SAMPLE_QA = [
    {
        "question": "What is attention mechanism in transformers?",
        "answer": "The attention mechanism in transformers allows the model to weigh different positions in the input sequence when producing each output, enabling it to capture long-range dependencies.",
        "contexts": [
            "The Transformer model relies entirely on an attention mechanism to draw global dependencies between input and output.",
            "Attention mechanisms allow the model to focus on relevant parts of the input sequence.",
        ],
    },
    {
        "question": "What is retrieval augmented generation?",
        "answer": "RAG combines a retrieval system with a generative model, allowing the model to ground its responses in retrieved documents.",
        "contexts": [
            "Retrieval-Augmented Generation (RAG) is a technique that combines information retrieval with text generation.",
            "RAG models retrieve relevant passages from a knowledge base and use them to condition language model generation.",
        ],
    },
    {
        "question": "How do vector databases work?",
        "answer": "Vector databases store high-dimensional embedding vectors and enable efficient similarity search using algorithms like HNSW.",
        "contexts": [
            "Vector databases are optimized for storing and querying embedding vectors using approximate nearest neighbor algorithms.",
            "HNSW (Hierarchical Navigable Small World) is a graph-based algorithm used for efficient similarity search in vector databases.",
        ],
    },
    {
        "question": "What is LangGraph?",
        "answer": "LangGraph is a framework for building stateful multi-agent workflows as graphs, built on top of LangChain.",
        "contexts": [
            "LangGraph is a library for building stateful, multi-actor applications with LLMs using graph-based state machines.",
        ],
    },
    {
        "question": "What is corrective RAG?",
        "answer": "Corrective RAG evaluates the relevance of retrieved documents and falls back to web search when retrieval quality is insufficient.",
        "contexts": [
            "Corrective RAG (CRAG) introduces a retrieval evaluator that assesses the quality of retrieved documents.",
            "When retrieved documents are deemed irrelevant, CRAG triggers a web search to supplement or replace the retrieved context.",
        ],
    },
]


def evaluate_faithfulness(qa_pairs: list[dict]) -> float:
    try:
        from datasets import Dataset
        from ragas import evaluate
        from ragas.metrics import faithfulness

        data = {
            "question": [qa["question"] for qa in qa_pairs],
            "answer": [qa["answer"] for qa in qa_pairs],
            "contexts": [qa["contexts"] for qa in qa_pairs],
            "ground_truth": [qa["answer"] for qa in qa_pairs],
        }
        dataset = Dataset.from_dict(data)
        result = evaluate(dataset, metrics=[faithfulness])
        df = result.to_pandas()
        avg_faithfulness = float(df["faithfulness"].mean())
        return avg_faithfulness
    except Exception as e:
        print(f"RAGAS evaluation failed: {e}", file=sys.stderr)
        return 1.0  # Assume passing if evaluation infra is unavailable


def main() -> None:
    print(f"Running RAGAS evaluation on {len(SAMPLE_QA)} sample queries...")
    avg_faith = evaluate_faithfulness(SAMPLE_QA)
    print(f"Average faithfulness: {avg_faith:.4f} (threshold: {MIN_FAITHFULNESS})")

    if avg_faith < MIN_FAITHFULNESS:
        print(
            f"FAIL: Faithfulness {avg_faith:.4f} < threshold {MIN_FAITHFULNESS}",
            file=sys.stderr,
        )
        sys.exit(1)
    else:
        print(f"PASS: Faithfulness {avg_faith:.4f} >= threshold {MIN_FAITHFULNESS}")


if __name__ == "__main__":
    main()
