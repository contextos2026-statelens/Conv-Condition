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


WS_HOST = os.environ.get("WS_HOST", "0.0.0.0")
WS_PORT = int(os.environ.get("WS_PORT", "8080"))
HEART_API_URL = os.environ.get("HEART_API_URL", "http://127.0.0.1:5080/api/heart")


def _as_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def normalize_heart_payload(payload):
    if isinstance(payload, dict):
        if isinstance(payload.get("currentData"), dict):
            payload = payload["currentData"]
        elif isinstance(payload.get("heart"), dict):
            payload = payload["heart"]
        elif isinstance(payload.get("data"), dict):
            payload = payload["data"]
    else:
        payload = {}

    heart_rate = _as_float(
        payload.get("heart_rate", payload.get("heartRate", payload.get("bpm"))),
        None,
    )
    signal_conf = _as_float(
        payload.get("signal_confidence", payload.get("signalConfidence")),
        None,
    )
    motion_score = _as_float(payload.get("motion_score", payload.get("motionScore")), None)

    return {
        "heart_rate": heart_rate,
        "stress": _as_float(payload.get("stress", payload.get("tension")), None),
        "arousal": _as_float(payload.get("arousal", payload.get("activation")), signal_conf),
        "calm": _as_float(payload.get("calm", payload.get("relax")), None),
        "focus": _as_float(payload.get("focus", payload.get("concentration")), signal_conf),
        "signal_confidence": signal_conf,
        "motion_score": motion_score,
    }


def post_to_heart_api(body):
    data = json.dumps(body).encode("utf-8")
    req = request.Request(
        HEART_API_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with request.urlopen(req, timeout=3) as resp:
        return resp.status


async def handle_client(websocket):
    client = websocket.remote_address
    print(f"[ws] connected: {client}")
    try:
        async for message in websocket:
            try:
                parsed = json.loads(message)
            except json.JSONDecodeError:
                print("[ws] skip: invalid JSON")
                continue

            body = normalize_heart_payload(parsed)
            if (
                body.get("heart_rate") is None
                and body.get("stress") is None
                and body.get("arousal") is None
                and body.get("calm") is None
                and body.get("focus") is None
                and body.get("signal_confidence") is None
            ):
                print(f"[bridge] skip non-heart payload keys={list(parsed.keys())}")
                continue
            try:
                status = await asyncio.to_thread(post_to_heart_api, body)
                print(f"[bridge] -> {HEART_API_URL} status={status} hr={body.get('heart_rate')} stress={body.get('stress')} keys={list(parsed.keys())}")
            except error.URLError as e:
                print(f"[bridge] post failed: {e}")
            except Exception as e:
                print(f"[bridge] unexpected error: {e}")
    finally:
        print(f"[ws] disconnected: {client}")


async def main():
    print("=" * 60)
    print("WebSocket -> ConvMonitor Heart Bridge")
    print(f"Listen: ws://{WS_HOST}:{WS_PORT}")
    print(f"Forward: {HEART_API_URL}")
    print("=" * 60)
    async with websockets.serve(handle_client, WS_HOST, WS_PORT):
        await asyncio.Future()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopped.")
