from __future__ import annotations

import argparse
import asyncio

from local_agent.app_factory import build_pipeline


async def chat_loop() -> None:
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
    parser.add_argument("command", choices=["chat"], nargs="?", default="chat")
    args = parser.parse_args()

    if args.command == "chat":
        asyncio.run(chat_loop())


if __name__ == "__main__":
    main()

