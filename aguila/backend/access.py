"""Supabase Auth en origen único. Solo development permite seleccionar un rol local.

Con AGUILA_DEMO_LOGIN=true (apagado por defecto) se agregan dos atajos solo para la demo:
entrar con una cuenta demo cuya contraseña vive en el servidor, o entrar como invitado
con una sesión firmada, sin cuenta real, que el navegador borra al cerrarse.
"""
import base64
import hashlib
import hmac
import os
import re
import secrets
import time
from typing import Any
from starlette.requests import HTTPConnection

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, SecretStr

COOKIE = "__Host-aguila"
DEMO_COOKIE = "__Host-aguila-demo"
DEMO_DOMAIN = "@aguila-demo.test"
DEMO_GUEST_TTL = 8 * 3600
# El correo no es secreto; la contraseña solo existe en variables del servidor.
DEMO_ACCOUNTS = {
    "inspector": ("Inspector demo", "AGUILA_DEMO_INSPECTOR_EMAIL", "inspector.demo@aguila-demo.test",
                  "AGUILA_DEMO_INSPECTOR_PASSWORD"),
    "encargado": ("Encargado demo", "AGUILA_DEMO_ENCARGADO_EMAIL", "encargado.demo@aguila-demo.test",
                  "AGUILA_DEMO_ENCARGADO_PASSWORD"),
}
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


class DemoAccount(BaseModel):
    account: str


def demo_accounts() -> dict[str, dict[str, str]]:
    """Cuentas demo listas para usar: correo ficticio y contraseña presente en el servidor."""
    ready = {}
    for key, (label, email_var, default_email, password_var) in DEMO_ACCOUNTS.items():
        email = os.getenv(email_var, default_email).strip()
        password = os.getenv(password_var, "")
        # Nunca se usa este atajo con un correo que no sea del dominio ficticio de la demo.
        if password and email.endswith(DEMO_DOMAIN):
            ready[key] = {"label": label, "email": email, "password": password}
    return ready


class GuestTokens:
    """Sesión de invitado firmada con HMAC. La clave nace con el proceso salvo que se fije."""

    def __init__(self, secret: str = "") -> None:
        self._key = (secret or secrets.token_urlsafe(32)).encode()

    def _sign(self, body: str) -> str:
        return hmac.new(self._key, body.encode(), hashlib.sha256).hexdigest()

    def issue(self) -> str:
        body = f"demo-invitado-{secrets.token_hex(4)}.{int(time.time())}"
        raw = f"{body}.{self._sign(body)}"
        return base64.urlsafe_b64encode(raw.encode()).decode()

    def read(self, token: str) -> str | None:
        try:
            body, _, mac = base64.urlsafe_b64decode(token.encode()).decode().rpartition(".")
            actor, _, issued = body.rpartition(".")
            fresh = 0 <= time.time() - int(issued) <= DEMO_GUEST_TTL
        except (ValueError, UnicodeDecodeError):
            return None
        if fresh and actor.startswith("demo-invitado-") and hmac.compare_digest(mac, self._sign(body)):
            return actor
        return None


def install_access(app: FastAPI, development: bool, site_id: str, demo: bool = False) -> None:
    demo = demo and not development
    guests = GuestTokens(os.getenv("AGUILA_DEMO_SECRET", ""))

    async def identify(req: Request) -> dict[str, Any]:
        if development:
            return {"development": True, "site_id": site_id}
        token = req.cookies.get(COOKIE)
        if not token and demo:
            actor = guests.read(req.cookies.get(DEMO_COOKIE, ""))
            if actor:
                # Invitado: solo inspector, solo la obra configurada, sin cuenta en Supabase.
                return {"actor_id": actor, "role": "INSPECTOR", "site_id": site_id, "demo": True}
        if not token:
            raise HTTPException(401, "Inicia sesión.")
        user = await provider("user", token)
        meta = user.get("app_metadata") or {}
        role = meta.get("aguila_role")
        if not user.get("id") or role not in MANAGERS | {"INSPECTOR"} or meta.get("site_id") != site_id:
            raise HTTPException(403, "Acceso no autorizado para esta obra.")
        account = {"actor_id": user["id"], "role": role, "site_id": site_id}
        if demo and str(user.get("email", "")).endswith(DEMO_DOMAIN):
            account["demo"] = True
        return account

    @app.get("/api/v1/auth/me")
    async def me(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        identity = await identify(request)
        version = os.getenv("AGUILA_DEMO_DATA_VERSION", "").strip()
        if (development or identity.get("demo")) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", version):
            return {**identity, "demo_data_version": version}
        return identity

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
        if demo:
            response.delete_cookie(DEMO_COOKIE, secure=True, httponly=True, samesite="strict")
        return {"ok": True}

    if demo:
        @app.get("/api/v1/auth/demo")
        async def demo_options(response: Response):
            response.headers["Cache-Control"] = "no-store"
            accounts = [{"account": key, "label": item["label"], "email": item["email"]}
                        for key, item in demo_accounts().items()]
            return {"enabled": True, "site_id": site_id, "accounts": accounts, "guest": True}

        @app.post("/api/v1/auth/demo-login")
        async def demo_login(payload: DemoAccount, response: Response):
            item = demo_accounts().get(payload.account)
            if not item:
                raise HTTPException(404, "Cuenta demo no configurada.")
            data = await provider("token?grant_type=password", body={
                "email": item["email"], "password": item["password"]
            })
            response.delete_cookie(DEMO_COOKIE, secure=True, httponly=True, samesite="strict")
            response.set_cookie(COOKIE, data["access_token"], secure=True, httponly=True,
                                samesite="strict", max_age=int(data["expires_in"]))
            return {"ok": True}

        @app.post("/api/v1/auth/guest")
        async def guest_login(response: Response):
            response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
            # Sin max_age: cookie de sesión, el navegador la borra al cerrarse.
            response.set_cookie(DEMO_COOKIE, guests.issue(), secure=True, httponly=True,
                                samesite="strict")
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
