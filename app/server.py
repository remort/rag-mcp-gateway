"""MCP server: retrieval over local markdown documents (RAG)."""

import signal
import sys
from pathlib import Path
import numpy as np
from sentence_transformers import SentenceTransformer
from mcp.server.mcpserver import MCPServer

DOCS_DIR = Path(__file__).parent.parent / "docs"
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CHUNK_SIZE = 400          # characters per chunk
CHUNK_OVERLAP = 80        # overlap between chunks
TOP_K = 3                 # number of chunks to return
MCP_HOST = "127.0.0.1"
MCP_PORT = "3001"
MCP_URL = f"http://{MCP_HOST}:{MCP_PORT}/mcp"

mcp = MCPServer("RAG-Demo")


class Retriever:
    """Holds indexed chunks and embeddings; lazy-initializes on first search."""

    def __init__(self, docs_dir: Path = DOCS_DIR, model_name: str = MODEL_NAME):
        self.docs_dir = docs_dir
        self.model_name = model_name
        self._model: SentenceTransformer | None = None
        self._chunks: list[dict] = []
        self._embeddings: np.ndarray | None = None

    def _get_model(self) -> SentenceTransformer:
        if self._model is None:
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def _chunk_text(self, text: str, source: str) -> list[dict]:
        chunks = []
        start = 0
        while start < len(text):
            end = start + CHUNK_SIZE
            chunk = text[start:end].strip()
            if chunk:
                chunks.append({"text": chunk, "source": source, "start": start})
            start += CHUNK_SIZE - CHUNK_OVERLAP
        return chunks

    def _load_and_index(self) -> None:
        if not self.docs_dir.exists():
            raise FileNotFoundError(f"Docs directory not found: {self.docs_dir}")

        md_files = sorted(self.docs_dir.glob("*.md"))
        if not md_files:
            raise FileNotFoundError(f"No .md files found in {self.docs_dir}")

        all_chunks: list[dict] = []
        for path in md_files:
            text = path.read_text(encoding="utf-8")
            all_chunks.extend(self._chunk_text(text, path.name))

        if not all_chunks:
            raise ValueError("Documents are empty, nothing to index")

        model = self._get_model()
        texts = [c["text"] for c in all_chunks]
        embeddings = model.encode(texts, normalize_embeddings=True)

        self._chunks = all_chunks
        self._embeddings = np.asarray(embeddings, dtype=np.float32)

    def search(self, query: str, top_k: int = TOP_K) -> list[dict]:
        if self._embeddings is None or not self._chunks:
            self._load_and_index()

        model = self._get_model()
        q_vec = np.asarray(model.encode(query, normalize_embeddings=True), dtype=np.float32)

        scores = self._embeddings @ q_vec
        top_indices = np.argsort(scores)[::-1][:top_k]

        return [
            {
                "text": self._chunks[i]["text"],
                "source": self._chunks[i]["source"],
                "score": float(scores[i]),
            }
            for i in top_indices
        ]


_retriever = Retriever()


@mcp.tool()
def search_docs(query: str) -> str:
    """Search the local knowledge base (markdown docs about coroutines and asyncio)."""
    results = _retriever.search(query)
    if not results:
        return "No results found."
    return "\n\n---\n\n".join(
        f"[{r['source']} | score={r['score']:.3f}]\n{r['text']}" for r in results
    )


if __name__ == "__main__":
    def _handle_sigint(signum, frame):
        print("\nShutting down MCP server...", flush=True)
        sys.exit(0)

    signal.signal(signal.SIGINT, _handle_sigint)
    mcp.run(transport="streamable-http", host="127.0.0.1", port=3001)
