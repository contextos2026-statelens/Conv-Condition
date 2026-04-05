#!/usr/bin/env python3
import asyncio
import json
import os
import sys
from urllib import error, request

try:
    import websockets
except ModuleNotFoundError:
    print("Missing dependency: websockets")
    print("Install with: python3 -m pip install websockets")
    sys.exit(1)


WS_HOST = os.environ.get("GAZE_WS_HOST", "0.0.0.0")
WS_PORT = int(os.environ.get("GAZE_WS_PORT", "8765"))
GAZE_API_URL = os.environ.get("GAZE_API_URL", "http://127.0.0.1:5080/api/gaze")


def post_to_gaze_api(body):
    data = json.dumps(body).encode("utf-8")
    req = request.Request(
        GAZE_API_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with request.urlopen(req, timeout=3) as resp:
        return resp.status


async def handle_client(websocket):
    client = websocket.remote_address
    print(f"[gaze-ws] connected: {client}")
    try:
        async for message in websocket:
            try:
                parsed = json.loads(message)
            except json.JSONDecodeError:
                print("[gaze-ws] skip invalid JSON")
                continue

            try:
                status = await asyncio.to_thread(post_to_gaze_api, parsed)
                print(f"[gaze-bridge] -> {GAZE_API_URL} status={status} keys={list(parsed.keys())}")
            except error.URLError as e:
                print(f"[gaze-bridge] post failed: {e}")
            except Exception as e:
                print(f"[gaze-bridge] unexpected error: {e}")
    finally:
        print(f"[gaze-ws] disconnected: {client}")


async def main():
    print("=" * 60)
    print("WebSocket -> ConvMonitor Gaze Bridge")
    print(f"Listen: ws://{WS_HOST}:{WS_PORT}")
    print(f"Forward: {GAZE_API_URL}")
    print("=" * 60)
    async with websockets.serve(handle_client, WS_HOST, WS_PORT):
        await asyncio.Future()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopped.")
