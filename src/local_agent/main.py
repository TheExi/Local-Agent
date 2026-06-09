from __future__ import annotations

import argparse
import asyncio
import os

import uvicorn


async def chat_loop() -> None:
    from local_agent.app_factory import build_pipeline
    pipeline = build_pipeline()
    print("Local Agent ready. 输入 /exit 退出。")
    while True:
        user_input = input("> ").strip()
        if user_input in {"/exit", "/quit"}:
            break
        if not user_input:
            continue
        result = await pipeline.run(user_input)
        print(result.reply)
        if result.stored_memory_ids:
            print(f"[memory stored: {result.stored_memory_ids}]")


def main() -> None:
    parser = argparse.ArgumentParser(description="Local Agent MVP")
    parser.add_argument("command", choices=["chat", "serve"], nargs="?", default="chat")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind")
    args = parser.parse_args()

    if args.command == "chat":
        asyncio.run(chat_loop())
    elif args.command == "serve":
        uvicorn.run(
            "local_agent.api:app",
            host=args.host,
            port=args.port,
            reload=False,
        )


if __name__ == "__main__":
    main()