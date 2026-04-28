# type: ignore
import time
import os
from pathlib import Path
import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Any, Optional
import uvicorn
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

_base = os.getenv("LLAMA_API_BASE", "http://10.213.191.188:8000/api/v1")
BRI_URL = os.getenv("LLAMA_URL", f"{_base}/chat/completion")
BRI_API_KEY = os.getenv("LLAMA_API_KEY", "")

app = FastAPI()


class ChatRequest(BaseModel):
    model: Optional[str] = None
    messages: list[dict[str, Any]]
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    max_completion_tokens: Optional[int] = None
    top_p: Optional[float] = None
    functions: Optional[list] = None
    tools: Optional[list] = None


@app.post("/v1/chat/completions")
def chat_completions(req: ChatRequest):
    sampling_params = {}
    if req.temperature is not None:
        sampling_params["temperature"] = req.temperature
    max_tok = req.max_completion_tokens or req.max_tokens
    if max_tok:
        sampling_params["max_tokens"] = max_tok
    if req.top_p is not None:
        sampling_params["top_p"] = req.top_p

    body = {
        "messages": req.messages,
        "functions": req.functions,
        "sampling_params": sampling_params or None,
    }

    try:
        resp = requests.post(
            BRI_URL,
            headers={
                "Content-Type": "application/json",
                "Authorization": BRI_API_KEY,
            },
            json=body,
            timeout=120,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        raise HTTPException(status_code=502, detail=str(e))

    bri = resp.json()
    if bri.get("response_code") != 200:
        raise HTTPException(status_code=502, detail=bri.get("error_message"))

    data = bri["data"]
    usage = data.get("usage", {})

    return JSONResponse(
        {
            "id": data.get("chat_request_id", "chatcmpl-proxy"),
            "object": "chat.completion",
            "created": int(time.time()),
            "model": req.model or "bri-llm",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": data.get("llm_answer", ""),
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("generation_tokens", 0),
                "total_tokens": usage.get("total_tokens", 0),
            },
        }
    )


@app.get("/v1/models")
def list_models():
    return {"object": "list", "data": [{"id": "bri-llm", "object": "model"}]}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
