"""Exercise legitimate two-user chat and whiteboard traffic over Socket.IO."""
import asyncio
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

import requests
import socketio


def test_two_members_exchange_chat_and_whiteboard_updates(tmp_path):
    asyncio.run(exchange_messages(tmp_path))


async def exchange_messages(tmp_path):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "src.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=Path(__file__).resolve().parents[1],
        env={**os.environ, "DATABASE_URL": f"sqlite:///{tmp_path / 'test.db'}"},
    )
    clients = []
    try:
        deadline = time.monotonic() + 30
        while True:
            try:
                requests.get(f"{url}/health", timeout=0.5).raise_for_status()
                break
            except requests.RequestException:
                if process.poll() is not None or time.monotonic() >= deadline:
                    raise
                time.sleep(0.1)

        def api_post(path, body=None, token=None):
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            response = requests.post(f"{url}{path}", json=body, headers=headers, timeout=5)
            response.raise_for_status()
            return response.json()

        def register(name):
            credentials = {"email": f"{name}@example.test", "password": "example-password"}
            api_post("/auth/register", {**credentials, "name": name, "role": "student"})
            return api_post("/auth/login", credentials)["access_token"]

        alice = register("alice")
        bob = register("bob")
        room = api_post("/rooms", {"name": "Test study room"}, alice)
        api_post(f"/rooms/join/{room['code']}", token=bob)
        messages, strokes = asyncio.Queue(), asyncio.Queue()
        for token in (alice, bob):
            client = socketio.AsyncClient(reconnection=False)
            clients.append(client)
            if token == bob:
                client.on("chatmessage", messages.put_nowait)
                client.on("whiteboard_update", strokes.put_nowait)
            await client.connect(url, auth={"token": token}, transports=["websocket"])
            assert await client.call("joinroom", {"room_id": room["id"]}, timeout=3) is True

        await clients[0].emit("chatmessage", {"message": "Study starts now."})
        assert (await asyncio.wait_for(messages.get(), timeout=3))["message"] == "Study starts now."
        await clients[0].emit("whiteboard_update", {"x0": 10, "y0": 10, "x1": 30, "y1": 40, "color": "#ffffff"})
        assert (await asyncio.wait_for(strokes.get(), timeout=3))["x1"] == 30
    finally:
        for client in clients:
            if client.connected:
                await client.disconnect()
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
