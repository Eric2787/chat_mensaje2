import asyncio
import json

import websockets


async def main():
    async with websockets.connect("ws://localhost:8000/ws") as ws:
        await ws.send(json.dumps({"token": "dev-ana"}))
        print(await ws.recv())
        await ws.send("hola")
        print(await ws.recv())


asyncio.run(main())