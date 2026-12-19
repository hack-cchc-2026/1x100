"""Catálogo normativo (OGUC, RIC, RIDAA, DS 50): solo lectura, borradores solo en el
examen normativo de referencia (modo demo)."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from aguila.domain.normativa_catalog import INSERT_RE, NormativeCatalog, _parse_sql_tuples
from aguila.backend.normativa import (
    AVISO_DEMO,
    SQL_REGLAS_BORRADOR_DEMO,
    SQL_REGLAS_OPERATIVAS,
    NormativaSettings,
    build_normativa_router,
    consultar_reglas,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
MIGRACIONES = REPO_ROOT / "supabase/migrations"
MIGRACION = MIGRACIONES / "20261219015400_normativa_oguc_borrador.sql"
# Todas las fuentes del catálogo (OGUC, RIC, RIDAA...) comparten el esquema normativa.
MIGRACIONES_NORMATIVA = sorted(MIGRACIONES.glob("*_normativa_*.sql"))
# Las migraciones de correcciones pueden ajustar metadatos y retirar revisiones; el resto
# solo agrega borradores.
MIGRACIONES_CORRECCIONES = [m for m in MIGRACIONES_NORMATIVA if "_normativa_correcciones_" in m.name]
MIGRACIONES_SOLO_AGREGAN = [
    m for m in MIGRACIONES_NORMATIVA[1:] if m not in MIGRACIONES_CORRECCIONES
]


class _FakeCursor:
    def __init__(self, log: list, filas: list[tuple]) -> None:
        self._log, self._filas = log, filas

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self._log.append((sql, params))

    def fetchall(self):
        return self._filas


class _FakeConn:
    def __init__(self, filas: list[tuple] | None = None) -> None:
        self.log: list = []
        self.closed = False
        self._filas = filas or []

    def cursor(self):
        return _FakeCursor(self.log, self._filas)

    def close(self):
        self.closed = True


def _fila(id_: str = "OGUC-A15", objeto: str = "lavamanos") -> tuple:
    return (id_, 1, "OGUC-2026-10-02", "4.1.7", "accesibilidad", objeto, "mixta", "a", "r", "e")


def test_migracion_no_valida_reglas():
    sql = MIGRACION.read_text(encoding="utf-8")
    assert not re.search(r"UPDATE\s+normativa\.reglas", sql, re.IGNORECASE)
    insert = sql.split("INSERT INTO normativa.reglas", 1)[1].split("ON CONFLICT", 1)[0]
    assert "'validada'" not in insert
    assert "WHERE estado = 'validada'" in sql


def test_migraciones_oguc_en_orden():
    nombres = [m.name for m in MIGRACIONES_NORMATIVA]
    assert nombres[0] == MIGRACION.name
    assert len(nombres) >= 3


@pytest.mark.parametrize("migracion", MIGRACIONES_SOLO_AGREGAN, ids=lambda m: m.name)
def test_migraciones_posteriores_solo_agregan_borradores(migracion: Path):
    sql = migracion.read_text(encoding="utf-8")
    assert not re.search(r"\b(UPDATE|DELETE|DROP|ALTER|TRUNCATE)\b", sql, re.IGNORECASE)
    insert = sql.split("INSERT INTO normativa.reglas", 1)[1].split("ON CONFLICT", 1)[0]
    assert "'validada'" not in insert
    # La vista operativa base solo se define en la 001; las vistas nuevas, si las hay,
    # dependen de ella. Una migración que solo agrega reglas no necesita vistas.
    assert "VIEW normativa.reglas_operativas" not in sql
    vistas = re.findall(r"CREATE OR REPLACE VIEW (normativa\.\w+)", sql)
    if vistas:
        assert sql.count("normativa.reglas_operativas") >= len(vistas)


@pytest.mark.parametrize("migracion", MIGRACIONES_CORRECCIONES, ids=lambda m: m.name)
def test_migraciones_correcciones_no_validan_ni_borran(migracion: Path):
    sql = migracion.read_text(encoding="utf-8")
    sin_comentarios = re.sub(r"--[^\n]*", "", sql)
    assert not re.search(r"\b(DELETE|DROP|ALTER|TRUNCATE)\b", sin_comentarios, re.IGNORECASE)
    assert "'validada'" not in sin_comentarios
    # Los UPDATE sobre reglas solo pueden retirar revisiones en borrador.
    for update in re.findall(r"UPDATE\s+normativa\.reglas\b.*?;", sin_comentarios, re.I | re.S):
        assert "estado = 'retirada'" in update and "estado = 'borrador'" in update


def test_ric11_con_fecha_de_vigencia():
    sql = "\n".join(m.read_text(encoding="utf-8") for m in MIGRACIONES_CORRECCIONES)
    assert "33.877" in sql and "DATE '2021-07-12'" in sql
    assert "WHERE id = 'RIC11-SEC-2026-12-19'" in sql
    ric04 = next(stmt for stmt in sql.split("UPDATE normativa.fuentes")
                 if "WHERE id = 'RIC04-SEC-2026-12-19'" in stmt)
    assert "33.877 de 30-12-2020" in ric04
    assert "resolución pendiente" not in ric04
    assert "RIC10-SEC" not in sql  # RIC N°10 sigue con la fecha de consulta


def test_catalogo_usa_ultima_revision_de_oguc_a21():
    regla = NormativeCatalog.from_migrations_dir(MIGRACIONES).get("OGUC-A21")
    assert regla is not None and regla.revision == 2
    from aguila.backend.agent import _to_citation

    cita = _to_citation(regla)
    assert "pendiente de interpretación profesional" in cita.snippet
    assert "diámetro entre 3,5 cm y de un largo mínimo de 0,60 m" in cita.snippet
    assert "sin máximo" not in regla.requisito
    assert "mínimo 3,5 cm" not in regla.requisito
    assert "incompleto" not in regla.requisito


def test_encabezados_nombran_migraciones_del_repo():
    for migracion in MIGRACIONES_NORMATIVA:
        sql = migracion.read_text(encoding="utf-8")
        assert "_postgres.sql" not in sql, migracion.name


def test_aviso_demo_es_examen_normativo():
    for fuente in ("OGUC", "RIC", "RIDAA", "DS 50"):
        assert fuente in AVISO_DEMO
    assert "referencia" in AVISO_DEMO.lower() and "dictamen" in AVISO_DEMO.lower()


def test_modo_operativo_usa_solo_vista_validada_y_parametros():
    conn = _FakeConn([_fila()])
    out = consultar_reglas(conn, ["lavamanos"], "operativa")
    sql, params = conn.log[0]
    assert sql == SQL_REGLAS_OPERATIVAS
    assert "normativa.reglas_operativas" in sql and "%s" in sql
    assert "lavamanos" not in sql
    assert params == (["lavamanos"],)
    assert out["ficticia"] is False and out["aviso"] is None


def test_modo_demo_marca_ficticia():
    conn = _FakeConn([_fila()])
    out = consultar_reglas(conn, ["lavamanos"], "demo")
    assert conn.log[0][0] == SQL_REGLAS_BORRADOR_DEMO
    assert out["ficticia"] is True and out["aviso"] == AVISO_DEMO
    assert out["etiqueta"] == "Examen normativo de referencia"
    assert out["reglas"][0]["estado"] == "borrador"


def test_sql_sin_escritura():
    for sql in (SQL_REGLAS_OPERATIVAS, SQL_REGLAS_BORRADOR_DEMO):
        assert sql.lstrip().upper().startswith("SELECT")
        assert not re.search(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE)\b", sql, re.I)


def _cliente(settings: NormativaSettings) -> TestClient:
    app = FastAPI()
    app.include_router(build_normativa_router(settings))
    return TestClient(app)


def test_endpoint_sin_dsn_responde_503():
    r = _cliente(NormativaSettings(dsn=None)).get("/api/v1/normativa/reglas?objeto=lavamanos")
    assert r.status_code == 503


def test_endpoint_rechaza_objeto_invalido_sin_tocar_bd():
    conns: list[_FakeConn] = []
    cfg = NormativaSettings(dsn="x", connect=lambda _d: conns.append(_FakeConn()) or conns[-1])
    r = _cliente(cfg).get("/api/v1/normativa/reglas", params={"objeto": "x'; DROP TABLE t;--"})
    assert r.status_code == 422 and conns == []


def test_endpoint_demo_cierra_conexion():
    conn = _FakeConn([_fila()])
    cfg = NormativaSettings(dsn="x", modo="demo", connect=lambda _d: conn)
    r = _cliente(cfg).get("/api/v1/normativa/reglas", params={"objeto": ["lavamanos", "inodoro"]})
    assert r.status_code == 200
    assert r.json()["ficticia"] is True
    assert conn.closed


def test_endpoint_no_expone_escritura():
    router = build_normativa_router(NormativaSettings())
    metodos = {m for ruta in router.routes for m in getattr(ruta, "methods", set())}
    assert metodos == {"GET"}


@pytest.mark.skipif(
    not (os.getenv("AGUILA_NORMATIVA_TEST_DSN") or os.getenv("AGUILA_TEST_POSTGRES_DSN")),
    reason="Requiere Postgres con la migración aplicada (AGUILA_NORMATIVA_TEST_DSN).",
)
def test_integracion_postgres(request):
    from aguila.backend.normativa import _connect_read_only

    dsn = (request.getfixturevalue("postgres_database") if os.getenv("AGUILA_TEST_POSTGRES_DSN")
           else os.environ["AGUILA_NORMATIVA_TEST_DSN"])
    conn = _connect_read_only(dsn)
    try:
        demo = consultar_reglas(conn, ["bano_accesible", "lavamanos", "inodoro"], "demo")
        assert {r["id"] for r in demo["reglas"]} >= {"OGUC-A13", "OGUC-A15", "OGUC-A17"}
        barras = [r for r in demo["reglas"] if r["id"] == "OGUC-A21"]
        assert [r["revision"] for r in barras] == [2]
        assert "pendiente de interpretación profesional" in barras[0]["requisito"]
        operativa = consultar_reglas(conn, ["bano_accesible"], "operativa")
        assert operativa["reglas"] == []  # nada validado todavía
        demo_nuevas = consultar_reglas(conn, ["muro_cortafuego", "puerta_escape"], "demo")
        ids = {r["id"] for r in demo_nuevas["reglas"]}
        assert {"OGUC-I01", "OGUC-I10", "OGUC-S12", "OGUC-S13"} <= ids
        with conn.cursor() as cur:
            for vista in (
                "resistencia_fuego_operativa",
                "factores_ocupacion_operativos",
                "escaleras_evacuacion_operativas",
            ):
                cur.execute(f"SELECT count(*) FROM normativa.{vista}")
                assert cur.fetchone()[0] == 0, vista
        with pytest.raises(Exception):
            with conn.cursor() as cur:
                cur.execute("UPDATE normativa.reglas SET estado = 'retirada'")
    finally:
        conn.rollback()
        conn.close()


def test_reglas_no_se_duplican_entre_migraciones():
    """Ninguna migración vuelve a insertar un (id, revisión) ya cargado (p. ej. RIC-E02, RIC-E04)."""
    vistos: dict[tuple[str, str], str] = {}
    for migracion in MIGRACIONES_NORMATIVA:
        sql = migracion.read_text(encoding="utf-8")
        filas = [f for b in INSERT_RE.finditer(sql) for f in _parse_sql_tuples(b.group(1))]
        for fila in filas:
            clave = (fila[0].strip(), fila[1].strip())
            assert clave not in vistos, f"{clave} en {migracion.name} y {vistos[clave]}"
            vistos[clave] = migracion.name


def test_ric_iluminacion_carga_27_borradores_sin_tocar_ric_e():
    migracion = MIGRACIONES / "20261219223500_normativa_ric_iluminacion_borrador.sql"
    sql = migracion.read_text(encoding="utf-8")
    assert "('RIC-E0" not in sql  # no reinserta RIC-E01..E07
    catalogo = NormativeCatalog.from_migrations_dir(MIGRACIONES)
    nuevas = [r for r in catalogo.rules if r.rule_id.startswith("RIC-L")]
    assert [r.rule_id for r in nuevas] == [f"RIC-L{n:02d}" for n in range(1, 28)]
    assert all(r.is_draft and r.revision == 1 for r in nuevas)
    assert {r.source_id for r in nuevas} == {
        "RIC08-SEC-2026-12-19", "RIC10-SEC-2026-12-19", "RIC11-SEC-2026-12-19", "RIC19-SEC-2026-12-19",
    }
    # Ninguna es de medición pura: el examen nunca puede sugerir "cumple" con ellas.
    assert {r.metodo for r in nuevas} <= {"mixta", "documental", "visual"}


MIGRACION_RLS = MIGRACIONES / "20261219233000_rls_normativa.sql"


def test_rls_cubre_todas_las_tablas_y_vistas_normativa():
    """Toda tabla del esquema normativa activa RLS sin políticas públicas; las vistas son
    security_invoker. Una tabla nueva debe sumarse aquí o en su propia migración."""
    todas = "\n".join(m.read_text(encoding="utf-8") for m in sorted(MIGRACIONES.glob("*.sql")))
    tablas = set(re.findall(r"CREATE TABLE (?:IF NOT EXISTS )?normativa\.(\w+)", todas, re.I))
    vistas = set(re.findall(r"CREATE OR REPLACE VIEW normativa\.(\w+)", todas, re.I))
    con_rls = set(re.findall(r"ALTER TABLE normativa\.(\w+) ENABLE ROW LEVEL SECURITY", todas, re.I))
    invoker = set(re.findall(r"ALTER VIEW normativa\.(\w+) SET \(security_invoker = true\)", todas, re.I))
    assert tablas and tablas <= con_rls, tablas - con_rls
    assert vistas and vistas <= invoker, vistas - invoker
    sql = re.sub(r"--[^\n]*", "", MIGRACION_RLS.read_text(encoding="utf-8"))
    assert "CREATE POLICY" not in sql.upper()
    assert "FORCE ROW LEVEL SECURITY" not in sql.upper()
    assert not re.search(r"\bGRANT\b", sql, re.I)
