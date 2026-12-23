# MCP RAG Demo

Minimal MVP: MCP server exposing a RAG tool over Streamable HTTP, called by an LLM via Groq tool calling.

## What it is

- **MCP server** (`server.py`) — exposes `search_docs` tool that retrieves relevant chunks from local `docs/*.md` using multilingual embeddings and cosine similarity.
- **FastAPI gateway** (`gateway.py`) — receives client questions, runs the tool-calling loop: Groq → MCP server (HTTP) → Groq → answer.
- No LangChain: chunking, embeddings, and retrieval are implemented manually to show what happens under the hood.

Architecture:

Client → FastAPI (port 8000) → Groq (tool calling)
                                    ↓
                          MCP server (port 3001) → RAG search over docs/
                                    ↓
                              Groq → final answer

## How it works

1. FastAPI receives the question.
2. It fetches the tool list from the MCP server via `list_tools`.
3. Groq LLM receives the question + tool schema and decides to call `search_docs`.
4. FastAPI executes the tool call through the MCP session (HTTP).
5. The retrieved chunks are sent back to Groq, which synthesizes the final answer.

## Requirements

- Python 3.11+
- [uv](https://docs.astral.sh/uv/)
- Groq API key (free tier): https://console.groq.com/keys

## Install

```bash
uv sync
export GROQ_API_KEY="gsk_..."
```

## Run

Start the MCP server (terminal 1):

```bash
uv run python server.py
```

Start the FastAPI gateway (terminal 2):

```bash
uv run uvicorn app.gateway:app --port 8000
```

Ask a question:

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"text": "Как устроена корутина?"}'
```

Response:

```json
{
  "answer":"## Как устроена корутина\n\n**Корутина** — это обобщение обычной подпрограммы (функции), которое умеет..."
}
```

Or point your browser at http://127.0.0.1:8000/docs and send your question via Swagger UI.

## Design decisions

- **No LangChain** — chunking, embeddings, and cosine similarity are implemented manually to show what happens under the hood.
- **Multilingual embeddings** — `paraphrase-multilingual-MiniLM-L12-v2` supports Russian and English queries over mixed-language docs.
- **Streamable HTTP transport** — MCP server runs as an independent service; the gateway does not spawn subprocesses.
- **Tool-calling loop with `max_rounds`** — the LLM may call tools multiple times before answering.
- **Retry on `tool_use_failed`** — Groq's `gpt-oss-120b` sometimes hallucinates undeclared tools; retries lower temperature per Groq's official strategy.
