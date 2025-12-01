import asyncio
from datetime import datetime
from pathlib import Path
from typing import Dict, List

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent
HISTORY_DIR = BASE_DIR / "history"
KNOWLEDGE_DIR = BASE_DIR / "knowledge"
STATIC_DIR = BASE_DIR / "static"

SUPPORTED_MODELS = [
    "gpt-4-0613",
    "gpt-4",
    "gpt-3.5-turbo",
    "gpt-3.5-turbo-instruct",
    "gpt-5.1-codex-mini",
    "gpt-5.1-chat-latest",
    "gpt-5.1",
    "gpt-5.1-codex",
    "davinci-002",
    "babbage-002",
]

HISTORY_DIR.mkdir(exist_ok=True)
KNOWLEDGE_DIR.mkdir(exist_ok=True)
STATIC_DIR.mkdir(exist_ok=True)


class PromptRequest(BaseModel):
    prompt: str = Field(..., description="User prompt that will be broadcast to all models")
    web_access: bool = Field(
        False, description="Whether the models should be allowed to perform web-assisted lookups."
    )


class ModelResponse(BaseModel):
    model: str
    content: str
    latency_ms: int
    used_web_access: bool


class PromptResponse(BaseModel):
    prompt: str
    context_snippet: str
    responses: List[ModelResponse]


app = FastAPI(title="Local AI Hub", description="Multimodel hub for parallel responses.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


async def load_knowledge_context(max_chars: int = 2000) -> str:
    """Aggregate text from files in the knowledge directory.

    For now this function performs lightweight extraction for .txt, .md, and .json files.
    PDF extraction can be integrated later by adding a parser dependency.
    """

    snippets: List[str] = []
    for file_path in sorted(KNOWLEDGE_DIR.iterdir()):
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in {".txt", ".md", ".json"}:
            continue
        try:
            text = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = file_path.read_text(errors="ignore")
        snippets.append(f"# {file_path.name}\n{text}")
    combined = "\n\n".join(snippets)
    return combined[:max_chars]


async def simulate_model_response(model: str, prompt: str, context: str, web_access: bool) -> ModelResponse:
    """Placeholder for parallel model calls.

    Real implementations should call the OpenAI or proxy endpoints. The current
    version simulates latency and echoes the prompt alongside the supplied context
    preview to allow UI testing without API keys.
    """

    start = asyncio.get_event_loop().time()
    await asyncio.sleep(0.2 + 0.2 * (hash(model) % 5))
    latency_ms = int((asyncio.get_event_loop().time() - start) * 1000)
    preview = context[:320].replace("\n", " ") if context else "no knowledge context"
    content = (
        f"[{model}] Draft reply to: '{prompt}'. "
        f"Knowledge preview: {preview or 'n/a'}. Web access: {'enabled' if web_access else 'disabled'}."
    )
    return ModelResponse(model=model, content=content, latency_ms=latency_ms, used_web_access=web_access)


async def dispatch_to_models(prompt: str, context: str, web_access: bool) -> List[ModelResponse]:
    tasks = [simulate_model_response(model, prompt, context, web_access) for model in SUPPORTED_MODELS]
    return await asyncio.gather(*tasks)


def persist_history(payload: PromptResponse) -> None:
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
    history_file = HISTORY_DIR / f"session_{timestamp}.json"
    history_file.write_text(payload.json(indent=2, ensure_ascii=False), encoding="utf-8")


@app.get("/")
async def root() -> FileResponse:
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend not found. Please build static assets.")
    return FileResponse(index_file)


@app.get("/api/models", response_model=List[str])
async def list_models() -> List[str]:
    return SUPPORTED_MODELS


@app.post("/api/query", response_model=PromptResponse)
async def handle_query(request: PromptRequest) -> PromptResponse:
    context = await load_knowledge_context()
    responses = await dispatch_to_models(request.prompt, context, request.web_access)
    payload = PromptResponse(prompt=request.prompt, context_snippet=context, responses=responses)
    persist_history(payload)
    return payload


async def fetch_web_content(query: str) -> Dict[str, str]:
    """Stub for future web-access support.

    Replace this with DuckDuckGo, Google Custom Search, or scraping adapters. The
    function remains unused until real web access is wired into the model calls.
    """

    async with httpx.AsyncClient() as client:
        await client.get("https://example.com", timeout=5.0)
    return {"query": query, "results": "Web search placeholder"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
