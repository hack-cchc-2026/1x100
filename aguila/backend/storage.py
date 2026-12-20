"""Almacenamiento transaccional para sesiones, controles, informes y outbox (Rev. 3)."""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator

if TYPE_CHECKING:
    from aguila.backend.postgres import PostgresConnection

from aguila.domain.models import (
    ControlAttempt,
    ControlInstance,
    DeliveryStatus,
    InspectionReportVersion,
    InspectionSession,
    ObservationRecord,
    ObservationStatus,
    ReviewStatus,
    SessionStatus,
    SiteAssignment,
    UnitStatusSummary,
)


@dataclass(frozen=True)
class OutboxItem:
    """Trabajo pendiente de notificación al encargado de obra."""

    outbox_id: int
    observation_id: str
    status: str
    attempts: int
    expires_at_epoch: float
    payload: ObservationRecord


class AguilaV2Storage:
    """Persistencia en SQLite WAL o PostgreSQL por obra."""

    def __init__(
        self, db_path: Path, *, engine: str = "sqlite", dsn: str = "", scope: str = ""
    ) -> None:
        self.db_path = db_path
        self._postgres = None
        if engine == "postgres":
            if not dsn.strip():
                raise ValueError("Falta AGUILA_DATABASE_URL")
            from aguila.backend.postgres import PostgresBackend

            self._postgres = PostgresBackend(dsn, scope)
            return
        if engine != "sqlite":
            raise ValueError("AGUILA_DB_ENGINE debe ser sqlite o postgres")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self, *, read_only: bool = False) -> Iterator[sqlite3.Connection | PostgresConnection]:
        if self._postgres is not None:
            with self._postgres.connect(read_only=read_only) as conn:
                yield conn
            return
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS units (
                    unit_id TEXT PRIMARY KEY,
                    handover_status TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS unit_inspections (
                    inspection_id TEXT PRIMARY KEY,
                    unit_id TEXT NOT NULL,
                    room_code TEXT NOT NULL,
                    subcontractor_id TEXT NOT NULL,
                    inspected_at TEXT NOT NULL,
                    origin TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS site_assignments (
                    site_id TEXT PRIMARY KEY,
                    site_name TEXT NOT NULL,
                    manager_name TEXT NOT NULL,
                    manager_channel TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS inspection_sessions (
                    session_id TEXT PRIMARY KEY,
                    site_id TEXT NOT NULL,
                    unit_id TEXT NOT NULL,
                    room_codes_json TEXT NOT NULL,
                    protocol_version TEXT NOT NULL,
                    inspector_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    frozen_scope_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS scope_changes (
                    change_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    diff_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES inspection_sessions(session_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS control_instances (
                    instance_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    room_code TEXT NOT NULL,
                    step_code TEXT NOT NULL,
                    is_applicable INTEGER NOT NULL DEFAULT 1,
                    control_state TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES inspection_sessions(session_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS control_attempts (
                    attempt_id TEXT PRIMARY KEY,
                    instance_id TEXT NOT NULL,
                    attempt_no INTEGER NOT NULL,
                    actor_id TEXT NOT NULL,
                    captured_at_local TEXT NOT NULL,
                    evaluation_outcome TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    FOREIGN KEY (instance_id) REFERENCES control_instances(instance_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS evidence_blobs (
                    evidence_id TEXT PRIMARY KEY,
                    instance_id TEXT,
                    observation_id TEXT,
                    kind TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    quality_json TEXT NOT NULL,
                    captured_by TEXT NOT NULL,
                    captured_at_local TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS observations (
                    observation_id TEXT PRIMARY KEY,
                    unit_id TEXT NOT NULL,
                    room_code TEXT NOT NULL,
                    step_code TEXT NOT NULL,
                    specialty TEXT NOT NULL,
                    subcontractor_id TEXT NOT NULL,
                    contract_code TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    closed_at TEXT,
                    delivery_status TEXT NOT NULL,
                    origin TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS inspection_reports (
                    report_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    version_no INTEGER NOT NULL,
                    report_state TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES inspection_sessions(session_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS report_requests (
                    session_id TEXT NOT NULL,
                    operation_id TEXT NOT NULL,
                    request_hash TEXT NOT NULL,
                    report_id TEXT NOT NULL REFERENCES inspection_reports(report_id),
                    PRIMARY KEY(session_id, operation_id)
                );

                CREATE TABLE IF NOT EXISTS idempotency_ops (
                    op_id TEXT PRIMARY KEY,
                    content_sha256 TEXT NOT NULL,
                    response_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS notification_outbox (
                    outbox_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    observation_id TEXT NOT NULL UNIQUE,
                    status TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    created_at_iso TEXT NOT NULL,
                    expires_at_epoch REAL NOT NULL,
                    provider_message_id TEXT,
                    last_error TEXT,
                    latency_ms REAL,
                    FOREIGN KEY (observation_id) REFERENCES observations(observation_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS drone_roadmap_audits (
                    audit_id TEXT PRIMARY KEY,
                    stage TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def _recompute_unit_status(self, conn: sqlite3.Connection | PostgresConnection, unit_id: str) -> None:
        """Actualiza aptitud de entrega según observaciones críticas abiertas o recaptura pendiente."""
        row = conn.execute(
            """
            SELECT COUNT(*) AS open_crit
            FROM observations
            WHERE unit_id = ? AND status != 'VERIFIED_CLOSED' AND severity = 'CRITICAL'
            """,
            (unit_id,),
        ).fetchone()
        open_crit = int(row["open_crit"]) if row is not None else 0
        ctrl_rows = conn.execute(
            """
            SELECT ci.payload_json
            FROM control_instances ci
            JOIN inspection_sessions s ON s.session_id = ci.session_id
            WHERE s.unit_id = ? AND ci.is_applicable = 1
            """,
            (unit_id,),
        ).fetchall()
        recapture_block = any(
            (ci.get("requires_recapture") or ci.get("visual_validation_status") == "rejected_evidence")
            for ci in (json.loads(r["payload_json"]) for r in ctrl_rows)
        )
        handover = "BLOCKED_FOR_HANDOVER" if (open_crit > 0 or recapture_block) else "READY_FOR_HANDOVER"
        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO units (unit_id, handover_status, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(unit_id) DO UPDATE SET
                handover_status = excluded.handover_status,
                updated_at = excluded.updated_at
            """,
            (unit_id, handover, now_iso),
        )

    # --- Asignación de encargado de obra ---

    def upsert_site_assignment(self, assignment: SiteAssignment) -> SiteAssignment:
        """Guarda o actualiza el encargado asignado de una obra."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO site_assignments (site_id, site_name, manager_name, manager_channel, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(site_id) DO UPDATE SET
                    site_name = excluded.site_name,
                    manager_name = excluded.manager_name,
                    manager_channel = excluded.manager_channel,
                    updated_at = excluded.updated_at
                """,
                (
                    assignment.site_id,
                    assignment.site_name,
                    assignment.manager_name,
                    assignment.manager_channel,
                    now_iso,
                ),
            )
        return assignment

    def get_site_assignment(self, site_id: str) -> SiteAssignment | None:
        """Obtiene el encargado asignado de la obra o ``None`` si falta."""
        with self._connect(read_only=True) as conn:
            row = conn.execute(
                "SELECT site_id, site_name, manager_name, manager_channel FROM site_assignments WHERE site_id = ?",
                (site_id,),
            ).fetchone()
        if row is None:
            return None
        return SiteAssignment(
            site_id=row["site_id"],
            site_name=row["site_name"],
            manager_name=row["manager_name"],
            manager_channel=row["manager_channel"],
        )

    def delete_site_assignment(self, site_id: str) -> bool:
        """Elimina la asignación de encargado de una obra."""
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM site_assignments WHERE site_id = ?", (site_id,))
            return cur.rowcount > 0

    def list_site_assignments(self) -> list[SiteAssignment]:
        """Lista todas las asignaciones de obra registradas."""
        with self._connect(read_only=True) as conn:
            rows = conn.execute(
                "SELECT site_id, site_name, manager_name, manager_channel FROM site_assignments ORDER BY site_id ASC"
            ).fetchall()
        return [
            SiteAssignment(
                site_id=r["site_id"],
                site_name=r["site_name"],
                manager_name=r["manager_name"],
                manager_channel=r["manager_channel"],
            )
            for r in rows
        ]

    # --- Idempotencia ---

    def lookup_idempotency(self, op_id: str) -> tuple[str, dict[str, object]] | None:
        """Retorna ``(content_sha256, response_dict)`` si ``op_id`` ya fue procesado."""
        with self._connect(read_only=True) as conn:
            row = conn.execute(
                "SELECT content_sha256, response_json FROM idempotency_ops WHERE op_id = ?",
                (op_id,),
            ).fetchone()
        if row is None:
            return None
        return row["content_sha256"], json.loads(row["response_json"])

    def save_idempotency(self, op_id: str, content_sha256: str, response_dict: dict[str, object]) -> None:
        """Persiste resultado idempotente de una operación cliente."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO idempotency_ops (op_id, content_sha256, response_json, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT DO NOTHING
                """,
                (op_id, content_sha256, json.dumps(response_dict, ensure_ascii=False), now_iso),
            )

    # --- Sesiones y controles esperados ---

    def create_session_with_controls(
        self,
        session: InspectionSession,
        controls: list[ControlInstance],
    ) -> InspectionSession:
        """Crea una sesión congelando todas las instancias esperadas en una transacción."""
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT session_id FROM inspection_sessions WHERE session_id = ?",
                (session.session_id,),
            ).fetchone()
            if existing is not None:
                got = self._fetch_session(conn, session.session_id)
                assert got is not None
                return got

            frozen_scope = {
                "plan": session.plan.model_dump() if session.plan else None,
                "room_codes": session.room_codes,
                "protocol_version": session.protocol_version,
                "instance_ids": [c.instance_id for c in controls],
            }
            conn.execute(
                """
                INSERT INTO inspection_sessions (
                    session_id, site_id, unit_id, room_codes_json, protocol_version,
                    inspector_id, status, frozen_scope_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session.session_id,
                    session.site_id,
                    session.unit_id,
                    json.dumps(session.room_codes, ensure_ascii=False),
                    session.protocol_version,
                    session.inspector_id,
                    session.status,
                    json.dumps(frozen_scope, ensure_ascii=False),
                    session.created_at,
                    session.updated_at,
                ),
            )
            for inst in controls:
                conn.execute(
                    """
                    INSERT INTO control_instances (
                        instance_id, session_id, room_code, step_code,
                        is_applicable, control_state, payload_json, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        inst.instance_id,
                        inst.session_id,
                        inst.room_code,
                        inst.step_code,
                        1 if inst.is_applicable else 0,
                        inst.control_state,
                        inst.model_dump_json(),
                        inst.updated_at,
                    ),
                )
            self._recompute_unit_status(conn, session.unit_id)
        return session

    def _fetch_session(self, conn: sqlite3.Connection | PostgresConnection, session_id: str) -> InspectionSession | None:
        row = conn.execute(
            "SELECT * FROM inspection_sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if row is None:
            return None
        return InspectionSession(
            session_id=row["session_id"],
            site_id=row["site_id"],
            unit_id=row["unit_id"],
            room_codes=json.loads(row["room_codes_json"]),
            plan=json.loads(row["frozen_scope_json"]).get("plan"),
            protocol_version=row["protocol_version"],
            inspector_id=row["inspector_id"],
            status=row["status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def get_session(self, session_id: str) -> InspectionSession | None:
        """Obtiene una sesión de inspección por ID."""
        with self._connect(read_only=True) as conn:
            return self._fetch_session(conn, session_id)

    def list_sessions(self) -> list[InspectionSession]:
        """Lista sesiones de inspección ordenadas de más reciente a más antigua."""
        with self._connect(read_only=True) as conn:
            rows = conn.execute(
                "SELECT * FROM inspection_sessions ORDER BY updated_at DESC"
            ).fetchall()
        return [
            InspectionSession(
                session_id=r["session_id"],
                site_id=r["site_id"],
                unit_id=r["unit_id"],
                room_codes=json.loads(r["room_codes_json"]),
                plan=json.loads(r["frozen_scope_json"]).get("plan"),
                protocol_version=r["protocol_version"],
                inspector_id=r["inspector_id"],
                status=r["status"],
                created_at=r["created_at"],
                updated_at=r["updated_at"],
            )
            for r in rows
        ]

    def update_session_status(self, session_id: str, status: SessionStatus) -> InspectionSession | None:
        """Actualiza estado operativo de la sesión (ej. PAUSED / IN_PROGRESS)."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE inspection_sessions SET status = ?, updated_at = ? WHERE session_id = ?",
                (status, now_iso, session_id),
            )
            if cur.rowcount == 0:
                return None
            return self._fetch_session(conn, session_id)

    def list_control_instances(self, session_id: str) -> list[ControlInstance]:
        """Lista instancias de control pertenecientes a una sesión."""
        with self._connect(read_only=True) as conn:
            rows = conn.execute(
                "SELECT payload_json FROM control_instances WHERE session_id = ? ORDER BY room_code, step_code, instance_id",
                (session_id,),
            ).fetchall()
        controls = [ControlInstance.model_validate_json(r["payload_json"]) for r in rows]
        return sorted(controls, key=lambda c: (c.room_index, c.room_code, c.step_order, c.step_code))

    def get_control_instance(self, instance_id: str) -> ControlInstance | None:
        """Obtiene una instancia de control individual."""
        with self._connect(read_only=True) as conn:
            row = conn.execute(
                "SELECT payload_json FROM control_instances WHERE instance_id = ?",
                (instance_id,),
            ).fetchone()
        return ControlInstance.model_validate_json(row["payload_json"]) if row else None

    def next_attempt_number(self, instance_id: str) -> int:
        """Retorna el siguiente número secuencial de intento para una instancia."""
        with self._connect(read_only=True) as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(attempt_no), 0) AS max_no FROM control_attempts WHERE instance_id = ?",
                (instance_id,),
            ).fetchone()
        return int(row["max_no"]) + 1 if row else 1

    def record_control_attempt_and_update(
        self,
        attempt: ControlAttempt,
        updated_instance: ControlInstance,
    ) -> ControlInstance:
        """Guarda un intento inmutable y actualiza el estado vigente de la instancia."""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO control_attempts (
                    attempt_id, instance_id, attempt_no, actor_id, captured_at_local,
                    evaluation_outcome, content_sha256, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    attempt.attempt_id,
                    attempt.instance_id,
                    attempt.attempt_no,
                    attempt.actor_id,
                    attempt.captured_at_local,
                    attempt.evaluation_outcome,
                    attempt.content_sha256,
                    attempt.model_dump_json(),
                ),
            )
            conn.execute(
                """
                UPDATE control_instances
                SET is_applicable = ?, control_state = ?, payload_json = ?, updated_at = ?
                WHERE instance_id = ?
                """,
                (
                    1 if updated_instance.is_applicable else 0,
                    updated_instance.control_state,
                    updated_instance.model_dump_json(),
                    updated_instance.updated_at,
                    updated_instance.instance_id,
                ),
            )
            conn.execute(
                "UPDATE inspection_sessions SET updated_at = ? WHERE session_id = ?",
                (updated_instance.updated_at, updated_instance.session_id),
            )
            ses_row = conn.execute(
                "SELECT unit_id FROM inspection_sessions WHERE session_id = ?",
                (updated_instance.session_id,),
            ).fetchone()
            if ses_row is not None:
                self._recompute_unit_status(conn, ses_row["unit_id"])
        return updated_instance

    def record_evidence_blob(
        self,
        evidence_id: str,
        kind: str,
        file_path: str,
        sha256: str,
        size_bytes: int,
        quality_dict: dict[str, object],
        captured_by: str,
        captured_at_local: str,
        instance_id: str | None = None,
        observation_id: str | None = None,
    ) -> None:
        """Registra metadatos de integridad de un archivo de evidencia."""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO evidence_blobs (
                    evidence_id, instance_id, observation_id, kind, file_path,
                    sha256, size_bytes, quality_json, captured_by, captured_at_local
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT DO NOTHING
                """,
                (
                    evidence_id,
                    instance_id,
                    observation_id,
                    kind,
                    file_path,
                    sha256,
                    size_bytes,
                    json.dumps(quality_dict, ensure_ascii=False),
                    captured_by,
                    captured_at_local,
                ),
            )

    def lookup_report_request(self, session_id: str, operation_id: str) -> tuple[str, InspectionReportVersion] | None:
        """Recover an emitted version before invoking an external agent on replay."""
        with self._connect(read_only=True) as conn:
            prior = conn.execute(
                """SELECT request_hash, payload_json FROM report_requests
                   JOIN inspection_reports USING(report_id)
                   WHERE report_requests.session_id=? AND operation_id=?""",
                (session_id, operation_id),
            ).fetchone()
        if prior is None:
            return None
        return prior["request_hash"], InspectionReportVersion.model_validate_json(prior["payload_json"])

    def save_report_version(
        self, report: InspectionReportVersion, operation_id: str, request_hash: str
    ) -> tuple[InspectionReportVersion, bool]:
        """La clave del cliente, la versión y el estado de la visita se confirman juntos."""
        with self._connect() as conn:
            if self._postgres is None:
                conn.execute("BEGIN IMMEDIATE")
            prior = conn.execute(
                """SELECT request_hash, payload_json FROM report_requests
                   JOIN inspection_reports USING(report_id)
                   WHERE report_requests.session_id=? AND operation_id=?""",
                (report.session_id, operation_id),
            ).fetchone()
            if prior:
                if prior["request_hash"] != request_hash:
                    raise ValueError("La operación corresponde a otra solicitud.")
                return InspectionReportVersion.model_validate_json(prior["payload_json"]), False
            version = conn.execute(
                "SELECT COALESCE(MAX(version_no),0)+1 AS next_version FROM inspection_reports WHERE session_id=?",
                (report.session_id,),
            ).fetchone()["next_version"]
            report = report.model_copy(update={
                "version_no": version, "report_id": f"rep_{report.session_id}_v{version}"
            })
            conn.execute(
                """
                INSERT INTO inspection_reports (
                    report_id, session_id, version_no, report_state, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    report.report_id,
                    report.session_id,
                    report.version_no,
                    report.report_state,
                    report.model_dump_json(),
                    report.created_at,
                ),
            )
            conn.execute(
                "INSERT INTO report_requests VALUES (?,?,?,?)",
                (report.session_id, operation_id, request_hash, report.report_id),
            )
            new_session_status: SessionStatus = (
                "COMPLETED" if report.report_state == "COMPLETE" else "PARTIAL_SUBMITTED"
            )
            conn.execute(
                "UPDATE inspection_sessions SET status = ?, updated_at = ? WHERE session_id = ?",
                (new_session_status, report.created_at, report.session_id),
            )
        return report, True

    def next_report_version(self, session_id: str) -> int:
        """Retorna el siguiente número de versión de informe para una sesión."""
        with self._connect(read_only=True) as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(version_no), 0) AS max_v FROM inspection_reports WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        return int(row["max_v"]) + 1 if row else 1

    def list_reports(self, session_id: str | None = None) -> list[InspectionReportVersion]:
        """Lista informes versionados emitidos."""
        with self._connect(read_only=True) as conn:
            if session_id:
                rows = conn.execute(
                    "SELECT payload_json FROM inspection_reports WHERE session_id = ? ORDER BY version_no DESC",
                    (session_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT payload_json FROM inspection_reports ORDER BY created_at DESC"
                ).fetchall()
        return [InspectionReportVersion.model_validate_json(r["payload_json"]) for r in rows]

    def get_report(self, report_id: str) -> InspectionReportVersion | None:
        """Obtiene una versión específica de informe por ID."""
        with self._connect(read_only=True) as conn:
            row = conn.execute(
                "SELECT payload_json FROM inspection_reports WHERE report_id = ?",
                (report_id,),
            ).fetchone()
        return InspectionReportVersion.model_validate_json(row["payload_json"]) if row else None

    def update_report_delivery(
        self, report_id: str, delivery_status: DeliveryStatus, destination: str | None = None
    ) -> InspectionReportVersion | None:
        """Actualiza el estado de entrega sin perder solicitudes concurrentes."""
        with self._connect() as conn:
            if self._postgres is None:
                conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT payload_json FROM inspection_reports WHERE report_id = ?"
                + (" FOR UPDATE" if self._postgres else ""),
                (report_id,),
            ).fetchone()
            if row is None:
                return None
            updated = InspectionReportVersion.model_validate_json(row["payload_json"]).model_copy(
                update={"delivery_status": delivery_status, "telegram_destination": destination}
            )
            conn.execute(
                "UPDATE inspection_reports SET payload_json = ? WHERE report_id = ?",
                (updated.model_dump_json(), report_id),
            )
            return updated

    def proposal_delivery(
        self, report_id: str, oid: str, destination: str, result: str | None = None
    ) -> str:
        """Reserva antes de enviar. Un corte deja la entrega pendiente de verificación."""
        with self._connect() as conn:
            if self._postgres is None:
                conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT payload_json FROM inspection_reports WHERE report_id = ?"
                + (" FOR UPDATE" if self._postgres else ""),
                (report_id,),
            ).fetchone()
            if not row:
                return "STALE"
            report = InspectionReportVersion.model_validate_json(row["payload_json"])
            key = destination + "/" + oid
            if result is None:
                if report.delivery_status != "ALERT_SENT" or report.telegram_destination != destination:
                    return "STALE"
                previous = report.proposal_deliveries.get(key)
                if previous and previous not in ("FAILED", "OFFLINE_LOCAL"):
                    return previous
            report.proposal_deliveries[key] = result or "TIMEOUT_UNCERTAIN"
            conn.execute(
                "UPDATE inspection_reports SET payload_json = ? WHERE report_id = ?",
                (report.model_dump_json(), report_id),
            )
            return result or "RESERVED"

    # --- Observaciones e inspecciones existentes ---

    def record_unit_inspection(
        self,
        inspection_id: str,
        unit_id: str,
        room_code: str,
        subcontractor_id: str,
        inspected_at: str,
        origin: str = "FIELD_INSPECTION",
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO unit_inspections (
                    inspection_id, unit_id, room_code, subcontractor_id, inspected_at, origin
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT DO NOTHING
                """,
                (inspection_id, unit_id, room_code, subcontractor_id, inspected_at, origin),
            )
            self._recompute_unit_status(conn, unit_id)

    def insert_observation_atomic(
        self,
        record: ObservationRecord,
        outbox_ttl_s: float,
        enqueue_outbox: bool = True,
        outbox_initial_status: str = "PENDING",
        outbox_last_error: str | None = None,
        now_epoch: float | None = None,
        *,
        retry_pending: bool = False,
    ) -> tuple[ObservationRecord, bool]:
        ts_epoch = now_epoch if now_epoch is not None else time.time()
        created_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            if retry_pending and record.session_id and record.instance_id:
                # Serializar la búsqueda y la inserción del mismo control, también entre pestañas.
                if self._postgres is None:
                    conn.execute("BEGIN IMMEDIATE")
                else:
                    conn.execute("SELECT instance_id FROM control_instances WHERE instance_id = ? FOR UPDATE",
                                 (record.instance_id,))
                rows = conn.execute(
                    "SELECT payload_json FROM observations WHERE unit_id = ? AND step_code = ? AND status = 'OPEN'",
                    (record.unit_id, record.step_code),
                ).fetchall()
                for row in rows:
                    prior = ObservationRecord.model_validate_json(row["payload_json"])
                    if (prior.session_id != record.session_id or prior.instance_id != record.instance_id
                            or not prior.evidence_pending or prior.review_status != "PENDING_REVIEW"
                            or prior.inspector_note.casefold() != record.inspector_note.casefold()):
                        continue
                    # Completar el hallazgo original sin reiniciar el SLA ni emitir otra alerta.
                    if not record.evidence_pending or (record.evidence_before_url and not prior.evidence_before_url):
                        prior = prior.model_copy(update={
                            "evidence_before_url": record.evidence_before_url or prior.evidence_before_url,
                            "evidence_pending": record.evidence_pending,
                            "normative_checks": record.normative_checks or prior.normative_checks,
                            "acoustic_classification": record.acoustic_classification or prior.acoustic_classification,
                            "local_comparison": record.local_comparison or prior.local_comparison,
                            "reference_id": record.reference_id or prior.reference_id,
                            "tap_decision": record.tap_decision or prior.tap_decision,
                        })
                        conn.execute(
                            "UPDATE observations SET payload_json = ? WHERE observation_id = ?",
                            (prior.model_dump_json(), prior.observation_id),
                        )
                    return prior, False
            existing = conn.execute(
                "SELECT payload_json FROM observations WHERE observation_id = ?",
                (record.observation_id,),
            ).fetchone()
            if existing is not None:
                return ObservationRecord.model_validate_json(existing["payload_json"]), False

            conn.execute(
                """
                INSERT INTO observations (
                    observation_id, unit_id, room_code, step_code, specialty,
                    subcontractor_id, contract_code, severity, status,
                    created_at, closed_at, delivery_status, origin, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.observation_id,
                    record.unit_id,
                    record.room_code,
                    record.step_code,
                    record.specialty,
                    record.subcontractor_id,
                    record.contract_code,
                    record.severity,
                    record.status,
                    record.created_at,
                    record.closed_at,
                    record.delivery_status,
                    record.origin,
                    record.model_dump_json(),
                ),
            )
            if enqueue_outbox:
                conn.execute(
                    """
                    INSERT INTO notification_outbox (
                        observation_id, status, attempts, created_at_iso, expires_at_epoch, last_error
                    ) VALUES (?, ?, 0, ?, ?, ?)
                    """,
                    (
                        record.observation_id,
                        outbox_initial_status,
                        created_iso,
                        ts_epoch + outbox_ttl_s,
                        outbox_last_error,
                    ),
                )
            if record.subcontractor_id:
                insp_id = f"insp_{record.subcontractor_id}_{record.unit_id}"
                conn.execute(
                    """
                    INSERT INTO unit_inspections (
                        inspection_id, unit_id, room_code, subcontractor_id, inspected_at, origin
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT DO NOTHING
                    """,
                    (
                        insp_id,
                        record.unit_id,
                        record.room_code,
                        record.subcontractor_id,
                        record.created_at,
                        record.origin,
                    ),
                )
            self._recompute_unit_status(conn, record.unit_id)
            return record, True

    def get_observation(self, observation_id: str) -> ObservationRecord | None:
        with self._connect(read_only=True) as conn:
            row = conn.execute(
                "SELECT payload_json FROM observations WHERE observation_id = ?",
                (observation_id,),
            ).fetchone()
        return ObservationRecord.model_validate_json(row["payload_json"]) if row else None

    def list_observations(
        self,
        unit_id: str | None = None,
        subcontractor_id: str | None = None,
        status: ObservationStatus | None = None,
        session_id: str | None = None,
        include_seed: bool = True,
    ) -> list[ObservationRecord]:
        clauses: list[str] = []
        params: list[object] = []
        if unit_id:
            clauses.append("unit_id = ?")
            params.append(unit_id)
        if subcontractor_id:
            clauses.append("subcontractor_id = ?")
            params.append(subcontractor_id)
        if status:
            clauses.append("status = ?")
            params.append(status)
        if not include_seed:
            clauses.append("origin = 'FIELD_INSPECTION'")
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect(read_only=True) as conn:
            rows = conn.execute(
                f"SELECT payload_json FROM observations {where_sql} ORDER BY created_at DESC",
                tuple(params),
            ).fetchall()
        items = [ObservationRecord.model_validate_json(row["payload_json"]) for row in rows]
        if session_id:
            items = [i for i in items if i.session_id == session_id]
        return items

    def update_observation_closure(
        self,
        observation_id: str,
        new_status: ObservationStatus,
        review_status: ReviewStatus,
        evidence_after_url: str,
        closure_note: str,
        closed_at: str | None,
        visual_validation_status: str | None = None,
    ) -> ObservationRecord | None:
        """Adjunta evidencia posterior sin cerrar automáticamente la observación."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM observations WHERE observation_id = ?",
                (observation_id,),
            ).fetchone()
            if row is None:
                return None
            rec = ObservationRecord.model_validate_json(row["payload_json"])
            updates: dict[str, Any] = {
                "status": new_status,
                "review_status": review_status,
                "evidence_after_url": evidence_after_url,
                "closure_note": closure_note,
                "closed_at": closed_at,
            }
            if visual_validation_status is not None:
                updates["visual_validation_status"] = visual_validation_status
            updated = rec.model_copy(update=updates)
            conn.execute(
                """
                UPDATE observations
                SET status = ?, closed_at = ?, payload_json = ?
                WHERE observation_id = ?
                """,
                (new_status, closed_at, updated.model_dump_json(), observation_id),
            )
            self._recompute_unit_status(conn, updated.unit_id)
            return updated

    def resolve_observation_recapture(
        self, session_id: str, instance_id: str, evidence_before_url: str, *, attempt_id: str | None = None
    ) -> None:
        """Desbloquea observaciones abiertas cuando el control recibe nueva foto alineada."""
        if attempt_id is None:
            return
        with self._connect() as conn:
            control_row = conn.execute(
                "SELECT payload_json FROM control_instances WHERE instance_id = ? AND session_id = ?",
                (instance_id, session_id),
            ).fetchone()
            if control_row is None:
                return
            control = ControlInstance.model_validate_json(control_row["payload_json"])
            if (control.latest_attempt_id != attempt_id or control.requires_recapture
                    or control.visual_validation_status != "aligned"
                    or not set(control.required_evidence).issubset(control.provided_evidence)
                    or control.evidence_urls.get("PHOTO") != evidence_before_url):
                return
            attempt_row = conn.execute(
                "SELECT payload_json FROM control_attempts WHERE attempt_id = ? AND instance_id = ?",
                (attempt_id, instance_id),
            ).fetchone()
            if attempt_row is None:
                return
            attempt = ControlAttempt.model_validate_json(attempt_row["payload_json"])
            if not any(evidence_before_url == f"/api/v1/evidence/{eid}.jpg" for eid in attempt.evidence_ids):
                return
            rows = conn.execute(
                "SELECT payload_json FROM observations WHERE status != 'VERIFIED_CLOSED'"
            ).fetchall()
            for r in rows:
                rec = ObservationRecord.model_validate_json(r["payload_json"])
                if (rec.session_id == session_id and rec.instance_id == instance_id
                        and (rec.evidence_pending or rec.requires_recapture
                             or rec.visual_validation_status in ("rejected_evidence", "pending_visual_verification"))):
                    updated = rec.model_copy(
                        update={
                            "evidence_before_url": evidence_before_url,
                            "evidence_pending": False,
                            "requires_recapture": False,
                            "visual_validation_status": "aligned",
                        }
                    )
                    conn.execute(
                        "UPDATE observations SET payload_json = ? WHERE observation_id = ?",
                        (updated.model_dump_json(), rec.observation_id),
                    )
                    self._recompute_unit_status(conn, rec.unit_id)

    def record_human_review(
        self,
        observation_id: str,
        decision: str,
        actor_id: str,
        rationale: str,
    ) -> ObservationRecord | None:
        """Registra decisión humana autorizada de cierre o reapertura con guardas HITL."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM observations WHERE observation_id = ?",
                (observation_id,),
            ).fetchone()
            if row is None:
                return None
            rec = ObservationRecord.model_validate_json(row["payload_json"])
            if decision == "APPROVE_CLOSE":
                if rec.evidence_pending:
                    raise ValueError("Existe evidencia obligatoria pendiente.")
                if not (rec.evidence_after_url or "").strip():
                    raise ValueError(
                        "Se requiere evidencia fotográfica posterior de reparación antes de aprobar el cierre."
                    )
                if rec.status == "REJECTED_CLOSURE":
                    raise ValueError(
                        "La evidencia posterior fue rechazada; adjunta una captura válida antes de cerrar."
                    )
                if rec.requires_recapture or rec.visual_validation_status in (
                    "rejected_evidence",
                    "pending_visual_verification",
                ):
                    raise ValueError(
                        "El hallazgo requiere recaptura o verificación visual de evidencia antes del cierre HITL."
                    )
                if rec.instance_id:
                    inst_row = conn.execute(
                        "SELECT payload_json FROM control_instances WHERE instance_id = ?",
                        (rec.instance_id,),
                    ).fetchone()
                    if inst_row is not None:
                        inst = ControlInstance.model_validate_json(inst_row["payload_json"])
                        if inst.requires_recapture or inst.visual_validation_status in (
                            "rejected_evidence",
                            "pending_visual_verification",
                        ):
                            raise ValueError(
                                "El control asociado tiene evidencia rechazada o sin validar; recaptura antes de cerrar."
                            )
                new_status: ObservationStatus = "VERIFIED_CLOSED"
                new_review: ReviewStatus = "CLOSED_BY_HUMAN"
                closed_at: str | None = now_iso
            else:
                new_status = "OPEN"
                new_review = "REOPENED"
                closed_at = None

            updated = rec.model_copy(
                update={
                    "status": new_status,
                    "review_status": new_review,
                    "closed_at": closed_at,
                    "reviewed_by": actor_id,
                    "reviewed_at": now_iso,
                    "review_decision_note": rationale,
                    "requires_recapture": False if decision == "APPROVE_CLOSE" else rec.requires_recapture,
                }
            )
            conn.execute(
                """
                UPDATE observations
                SET status = ?, closed_at = ?, payload_json = ?
                WHERE observation_id = ?
                """,
                (new_status, closed_at, updated.model_dump_json(), observation_id),
            )
            self._recompute_unit_status(conn, updated.unit_id)
            return updated

    def record_remediation_decision(
        self, observation_id: str, decision: dict[str, Any]
    ) -> ObservationRecord | None:
        """Guarda la opción elegida por una persona y su plan. No cambia el estado."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM observations WHERE observation_id = ?",
                (observation_id,),
            ).fetchone()
            if row is None:
                return None
            rec = ObservationRecord.model_validate_json(row["payload_json"])
            updated = rec.model_copy(update={"remediation_decision": decision})
            conn.execute(
                "UPDATE observations SET payload_json = ? WHERE observation_id = ?",
                (updated.model_dump_json(), observation_id),
            )
            return updated

    def record_normative_review(
        self,
        observation_id: str,
        decision: str,
        actor_id: str,
        rationale: str,
    ) -> ObservationRecord | None:
        """Guarda la decisión humana sobre la sugerencia normativa (no cambia el estado del hallazgo)."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM observations WHERE observation_id = ?",
                (observation_id,),
            ).fetchone()
            if row is None:
                return None
            rec = ObservationRecord.model_validate_json(row["payload_json"])
            updated = rec.model_copy(
                update={
                    "normative_review": {
                        "decision": decision,
                        "actor_id": actor_id,
                        "rationale": rationale,
                        "reviewed_at": now_iso,
                    }
                }
            )
            conn.execute(
                "UPDATE observations SET payload_json = ? WHERE observation_id = ?",
                (updated.model_dump_json(), observation_id),
            )
            return updated

    def list_pending_outbox(self) -> list[OutboxItem]:
        with self._connect(read_only=True) as conn:
            rows = conn.execute(
                """
                SELECT o.outbox_id, o.observation_id, o.status, o.attempts,
                       o.expires_at_epoch, obs.payload_json
                FROM notification_outbox o
                JOIN observations obs ON obs.observation_id = o.observation_id
                WHERE o.status IN ('PENDING', 'DELIVERY_FAILED')
                ORDER BY o.outbox_id ASC
                """
            ).fetchall()
        return [
            OutboxItem(
                outbox_id=row["outbox_id"],
                observation_id=row["observation_id"],
                status=row["status"],
                attempts=row["attempts"],
                expires_at_epoch=row["expires_at_epoch"],
                payload=ObservationRecord.model_validate_json(row["payload_json"]),
            )
            for row in rows
        ]

    def update_outbox_result(
        self,
        observation_id: str,
        outbox_status: str,
        delivery_status: DeliveryStatus,
        provider_message_id: str | None = None,
        last_error: str | None = None,
        latency_ms: float | None = None,
    ) -> ObservationRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM observations WHERE observation_id = ?",
                (observation_id,),
            ).fetchone()
            if row is None:
                return None
            rec = ObservationRecord.model_validate_json(row["payload_json"]).model_copy(
                update={"delivery_status": delivery_status}
            )
            conn.execute(
                """
                UPDATE notification_outbox
                SET status = ?,
                    attempts = attempts + 1,
                    provider_message_id = COALESCE(?, provider_message_id),
                    last_error = ?,
                    latency_ms = COALESCE(?, latency_ms)
                WHERE observation_id = ?
                """,
                (outbox_status, provider_message_id, last_error, latency_ms, observation_id),
            )
            conn.execute(
                """
                UPDATE observations
                SET delivery_status = ?, payload_json = ?
                WHERE observation_id = ?
                """,
                (delivery_status, rec.model_dump_json(), observation_id),
            )
            return rec

    def outbox_depth(self) -> dict[str, int]:
        with self._connect(read_only=True) as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM notification_outbox GROUP BY status"
            ).fetchall()
        return {row["status"]: int(row["cnt"]) for row in rows}

    def list_inspected_units_by_subcontractor(self) -> dict[str, set[str]]:
        with self._connect(read_only=True) as conn:
            rows = conn.execute(
                "SELECT subcontractor_id, unit_id FROM unit_inspections"
            ).fetchall()
        grouped: dict[str, set[str]] = {}
        for row in rows:
            grouped.setdefault(row["subcontractor_id"], set()).add(row["unit_id"])
        return grouped

    def list_unit_summaries(self, unit_filter: str | None = None) -> list[UnitStatusSummary]:
        with self._connect(read_only=True) as conn:
            if unit_filter:
                unit_rows = conn.execute(
                    "SELECT unit_id, handover_status FROM units WHERE unit_id = ?",
                    (unit_filter,),
                ).fetchall()
            else:
                unit_rows = conn.execute(
                    "SELECT unit_id, handover_status FROM units ORDER BY unit_id ASC"
                ).fetchall()
            summaries: list[UnitStatusSummary] = []
            for u in unit_rows:
                uid = u["unit_id"]
                obs_rows = conn.execute(
                    "SELECT observation_id, severity, status FROM observations WHERE unit_id = ?",
                    (uid,),
                ).fetchall()
                open_obs = [r for r in obs_rows if r["status"] != "VERIFIED_CLOSED"]
                open_crit = [r for r in open_obs if r["severity"] == "CRITICAL"]
                summaries.append(
                    UnitStatusSummary(
                        unit_id=uid,
                        handover_status=u["handover_status"],
                        total_observations=len(obs_rows),
                        open_observations=len(open_obs),
                        open_critical_observations=len(open_crit),
                        blocking_observation_ids=[r["observation_id"] for r in open_crit],
                    )
                )
        return summaries

    def seed_from_fixture(self, fixture_path: Path) -> tuple[int, int]:
        if not fixture_path.exists():
            return 0, 0
        raw = json.loads(fixture_path.read_text(encoding="utf-8"))
        insp_count = 0
        obs_count = 0
        for item in raw.get("unit_inspections", []):
            self.record_unit_inspection(
                inspection_id=item["inspection_id"],
                unit_id=item["unit_id"],
                room_code=item["room_code"],
                subcontractor_id=item["subcontractor_id"],
                inspected_at=item["inspected_at"],
                origin=item.get("origin", "SEED_SYNTHETIC"),
            )
            insp_count += 1
        for item in raw.get("observations", []):
            rec = ObservationRecord.model_validate(item)
            _, created = self.insert_observation_atomic(
                record=rec,
                outbox_ttl_s=0.0,
                enqueue_outbox=False,
            )
            if created:
                obs_count += 1
        return insp_count, obs_count
