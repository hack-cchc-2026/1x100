"""Supabase Auth en origen único. Solo development permite seleccionar un rol local."""
import os
from typing import Any
from starlette.requests import HTTPConnection

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, SecretStr

COOKIE = "__Host-aguila"
MANAGERS = {"SITE_MANAGER", "QUALITY_LEAD"}
MANAGER_ROUTES = {
    "/api/v1/manager/inbox",
    "/api/v1/manager/dashboard",
    "/api/v1/reports/reception",
    "/api/v1/reports/{report_id}/send-telegram",
    "/api/v1/reports/{report_id}/proposals/{observation_id}/send-telegram",
    "/api/v1/reports/{report_id}/export",
    "/api/v1/observations/{observation_id}/review",
    "/api/v1/observations/{observation_id}/close",
    "/api/v1/observations/{observation_id}/remediation/plan",
    "/api/v1/observations/{observation_id}/remediation/options",
    "/api/v1/observations/{observation_id}/normative-review",
    "/api/v1/subcontractors/scorecard",
}


class Credentials(BaseModel):
    email: str
    password: SecretStr


async def provider(path: str, token: str = "", body: dict | None = None) -> dict:
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY")
    if not url.startswith("https://") or not key:
        raise HTTPException(503, "Falta configurar Supabase Auth.")
    headers = {"apikey": key}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        async with httpx.AsyncClient(timeout=6) as client:
            res = await client.request("POST" if body else "GET", url + "/auth/v1/" + path,
                                       headers=headers, json=body)
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Servicio de identidad no disponible.") from exc
    if not res.is_success:
        raise HTTPException(401 if res.status_code < 500 else 503, "No se pudo validar la sesión.")
    return res.json()


def install_access(app: FastAPI, development: bool, site_id: str) -> None:
    async def identify(req: Request) -> dict[str, Any]:
        if development:
            return {"development": True, "site_id": site_id}
        token = req.cookies.get(COOKIE)
        if not token:
            raise HTTPException(401, "Inicia sesión.")
        user = await provider("user", token)
        meta = user.get("app_metadata") or {}
        role = meta.get("aguila_role")
        if not user.get("id") or role not in MANAGERS | {"INSPECTOR"} or meta.get("site_id") != site_id:
            raise HTTPException(403, "Acceso no autorizado para esta obra.")
        return {"actor_id": user["id"], "role": role, "site_id": site_id}

    @app.get("/api/v1/auth/me")
    async def me(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        return await identify(request)

    @app.post("/api/v1/auth/login")
    async def login(payload: Credentials, response: Response):
        if development:
            raise HTTPException(404)
        data = await provider("token?grant_type=password", body={
            "email": payload.email, "password": payload.password.get_secret_value()
        })
        response.set_cookie(COOKIE, data["access_token"], secure=True, httponly=True,
                            samesite="strict", max_age=int(data["expires_in"]))
        return {"ok": True}

    @app.post("/api/v1/auth/logout")
    async def logout(response: Response):
        response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
        return {"ok": True}

    async def authorize(request: HTTPConnection):
        path = request.scope["route"].path
        if development or not path.startswith("/api/") or path == "/api/v1/health":
            return
        account = await identify(request)
        request.state.account = account
        if request.path_params.get("site_id", site_id) != site_id:
            raise HTTPException(403, "Obra no autorizada.")
        manager_only = path in MANAGER_ROUTES or request.method in {"PUT", "DELETE"}
        if manager_only and account["role"] not in MANAGERS:
            raise HTTPException(403, "Requiere encargado.")
        if request.method == "POST" and not manager_only and account["role"] != "INSPECTOR":
            raise HTTPException(403, "Requiere inspector.")

    app.router.dependencies.append(Depends(authorize))
