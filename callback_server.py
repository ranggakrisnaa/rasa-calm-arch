"""
Callback receiver untuk Rasa callback channel.
Jalankan: python callback_server.py
Rasa akan POST response bot ke http://localhost:5034/bot
"""

import json
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
import uvicorn

app = FastAPI()

STATEMENTS_DIR = Path("statements")
STATEMENTS_DIR.mkdir(exist_ok=True)
app.mount("/statements", StaticFiles(directory=STATEMENTS_DIR), name="statements")


@app.post("/bot")
async def receive_bot_response(request: Request):
    payload = await request.json()
    messages = payload if isinstance(payload, list) else [payload]
    print("\n--- BOT RESPONSE ---")
    for msg in messages:
        recipient = msg.get("recipient_id", "unknown")
        text = msg.get("text", "")
        if text:
            print(f"[{recipient}] {text}")
        for key in ("image", "buttons", "attachment", "custom"):
            if msg.get(key):
                print(f"[{recipient}] {key}: {msg[key]}")
    print("--------------------\n")
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=5034)
