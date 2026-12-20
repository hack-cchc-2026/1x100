"""Bounded HTTP requests and security headers for the API and PWA."""
from fastapi import HTTPException, UploadFile
from starlette.responses import JSONResponse

MAX_AUDIO_BYTES = 4 * 1024 * 1024
MAX_REQUEST_BYTES = 8 * 1024 * 1024
SECURITY_HEADERS = {
    b"x-content-type-options": b"nosniff",
    b"x-frame-options": b"DENY",
    b"referrer-policy": b"no-referrer",
    b"permissions-policy": b"camera=(self), microphone=(self), geolocation=()",
}


async def read_upload(upload: UploadFile, limit: int) -> bytes:
    data = await upload.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, "Archivo excede el tamaño permitido.")
    return data


async def read_photo(upload: UploadFile, limit: int) -> bytes:
    # Image dependencies belong to the evidence API, not the separate inference node.
    from PIL import Image
    from aguila.domain.evidence import open_jpeg

    data = await read_upload(upload, limit)
    try:
        with open_jpeg(data) as image:
            image.verify()
    except (ValueError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "Se requiere una foto JPEG válida.") from exc
    return data


class SecurityMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def secure_send(message):
            if message["type"] == "http.response.start":
                headers = dict(message.get("headers", []))
                headers.update(SECURITY_HEADERS)
                if scope["path"].startswith("/api/"):
                    headers[b"cache-control"] = b"no-store"
                # Keep repeated headers (especially Set-Cookie).
                replaced = SECURITY_HEADERS.keys() | ({b"cache-control"} if scope["path"].startswith("/api/") else set())
                message["headers"] = [
                    (key, value) for key, value in message.get("headers", []) if key not in replaced
                ] + [(key, headers[key]) for key in replaced]
            await send(message)

        if scope["method"] in {"POST", "PUT", "PATCH", "DELETE"}:
            length = dict(scope["headers"]).get(b"content-length")
            if length is not None:
                try:
                    size = int(length)
                    if size < 0:
                        raise ValueError
                except ValueError:
                    await JSONResponse({"detail": "Content-Length inválido."}, 400)(scope, receive, secure_send)
                    return
                if size > MAX_REQUEST_BYTES:
                    await JSONResponse({"detail": "Solicitud demasiado grande."}, 413)(scope, receive, secure_send)
                    return

            # Bound chunked uploads before multipart/JSON parsing, too.
            messages = []
            total = 0
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                total += len(message.get("body", b""))
                if total > MAX_REQUEST_BYTES:
                    await JSONResponse({"detail": "Solicitud demasiado grande."}, 413)(scope, receive, secure_send)
                    return
                messages.append(message)
                if not message.get("more_body", False):
                    break
            pending = iter(messages)

            async def replay():
                message = next(pending, None)
                return message if message is not None else await receive()

            await self.app(scope, replay, secure_send)
            return

        await self.app(scope, receive, secure_send)
