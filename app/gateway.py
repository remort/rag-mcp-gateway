import json
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from pydantic import BaseModel
from groq import Groq
from mcp import Client
from app.server import MCP_URL

GROQ_API_KEY = os.environ["GROQ_API_KEY"]
GROQ_MODEL = "qwen/qwen3.8-27b"
SYSTEM_PROMPT = """You are a helpful assistant that answers questions about Python coroutines and asyncio.

You have access to a search_docs tool that searches a local knowledge base.
Always use it before answering.

After receiving search results:
- Synthesize a clear, well-structured answer in your own words.
- Do NOT copy raw fragments verbatim.
- Do NOT include score values or bracket citations like [*file.md*].
- Cite sources naturally at the end: "Sources: file1.md, file2.md".
- If the results do not contain the answer, say so explicitly.
"""


groq_client = Groq(api_key=GROQ_API_KEY)


class Question(BaseModel):
    text: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with Client(MCP_URL) as mcp_client:
        app.state.mcp_client = mcp_client
        # Cache tool list once at startup
        tools_result = await mcp_client.list_tools()
        app.state.groq_tools = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description or "",
                    "parameters": t.input_schema,
                },
            }
            for t in tools_result.tools
        ]
        yield


app = FastAPI(lifespan=lifespan)


def call_groq_with_retry(max_retries: int = 4, **kwargs):
    """Retry Groq call with decreasing temperature on tool_use_failed."""
    temperature = kwargs.pop("temperature", 0.6)
    last_error = None
    for attempt in range(max_retries):
        try:
            return groq_client.chat.completions.create(
                temperature=temperature, **kwargs
            )
        except Exception as e:
            last_error = e
            if "tool_use_failed" in str(e) and attempt < max_retries - 1:
                temperature = max(temperature - 0.2, 0.2)
                continue
            raise
    raise last_error


@app.post("/ask")
async def ask(q: Question) -> dict:
    async with Client(MCP_URL) as mcp_client:
        # 1. Discover tools from the already-running MCP server
        tools_result = await mcp_client.list_tools()
        groq_tools = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description or "",
                    "parameters": t.input_schema,
                },
            }
            for t in tools_result.tools
        ]

        messages = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            },
            {"role": "user", "content": q.text},
        ]

        # 2. Tool calling loop: Groq -> MCP -> Groq -> ...
        max_rounds = 5
        for _ in range(max_rounds):
            print('Call Groq')
            response = call_groq_with_retry(
                model=GROQ_MODEL,
                messages=messages,
                tools=groq_tools,
                tool_choice="auto",
            )
            msg = response.choices[0].message
            messages.append(msg)
            print('msg', msg)

            # Final answer from the model
            if msg.content and not msg.tool_calls:
                return {"answer": msg.content}

            # Execute tool calls via the MCP server (HTTP, not subprocess)
            if msg.tool_calls:
                print('call tools', msg.tool_calls)
                for call in msg.tool_calls:
                    name = call.function.name
                    args = json.loads(call.function.arguments)

                    result = await mcp_client.call_tool(name, args)
                    text = "\n".join(
                        block.text for block in result.content
                        if getattr(block, "type", None) == "text"
                    )
                    messages.append({
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": text,
                    })
            else:
                return {"answer": "(empty response)"}

        return {"answer": "(max rounds reached)"}
