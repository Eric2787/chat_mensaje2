import asyncio
import json
import sys

import httpx
import websockets


async def recibir(ws):
    async for raw in ws:
        print(f"\n<< {raw}")


def login_token(auth_url: str, identifier: str, password: str) -> str:
    resp = httpx.post(
        f"{auth_url.rstrip('/')}/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
        timeout=5.0,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


async def main(usuario: str, host: str, token: str):
    uri = f"ws://{host}:8000/ws"
    print(f"Conectando a {uri} como {usuario}")

    async with websockets.connect(uri) as ws:
        await ws.send(json.dumps({"token": token}))
        print(await ws.recv())
        tarea = asyncio.create_task(recibir(ws))
        print("'@usuario texto' = mensaje directo. Solo texto = difusión. Ctrl+C sale.")
        while not tarea.done():
            linea = await asyncio.to_thread(input, "> ")
            if linea.startswith("@"):
                destino, _, texto = linea[1:].partition(" ")
                msg = {"type": "send_message", "to": destino, "content": texto}
            else:
                msg = {"type": "send_message", "content": linea}
            await ws.send(json.dumps(msg))


if __name__ == "__main__":
    usuario = sys.argv[1]
    host = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"
    arg3 = sys.argv[3] if len(sys.argv) > 3 else f"dev-{usuario}"
    if len(sys.argv) > 4:
        # Uso: python cliente_chat.py <usuario> <host> --login <password>
        token = login_token(f"http://{host}:8005", usuario, sys.argv[4])
    else:
        token = arg3
    asyncio.run(main(usuario, host, token))
