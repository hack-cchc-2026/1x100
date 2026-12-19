"""Catálogo normativo offline (111 reglas SQL en borrador + criterios CDT 3ª ed. 2018)."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

CDT_SOURCE_ID = "CDT-2018-ED3"

# Aviso único del examen normativo de referencia (modo demo). Lo usan el endpoint
# GET /api/v1/normativa/reglas y las citas del copiloto, para que backend y PWA
# muestren el mismo texto.
ETIQUETA_EXAMEN_NORMATIVO = "Examen normativo de referencia"
AVISO_EXAMEN_NORMATIVO = (
    "EXAMEN NORMATIVO DE REFERENCIA (demo): reglas en borrador de OGUC, RIC "
    "(electricidad), RIDAA (sanitarias) y accesibilidad DS 50, no validadas por "
    "un profesional. Son solo referencia: no constituyen dictamen ni certifican "
    "cumplimiento."
)

# Expansión determinista de sinónimos y jerga de obra chilena (normalizada sin tildes).
CHILEAN_SYNONYMS: dict[str, tuple[str, ...]] = {
    "ceramica": ("CDT-CER-01", "ceramica", "revestimiento"),
    "porcelanato": ("CDT-CER-01", "ceramica", "ceja"),
    "palmeta": ("CDT-CER-01", "ceramica", "soplada"),
    "soplada": ("CDT-CER-01", "oquedad", "ceramica"),
    "soplado": ("CDT-CER-01", "oquedad", "ceramica"),
    "hueco": ("CDT-CER-01", "oquedad", "ceramica"),
    "hueca": ("CDT-CER-01", "oquedad", "ceramica"),
    "oquedad": ("CDT-CER-01", "ceramica"),
    "ceja": ("CDT-CER-01", "desnivel", "ceramica"),
    "fragua": ("CDT-CER-01", "ceramica"),
    "sello": ("CDT-SEL-01", "silicona", "pileta_piso", "sifon"),
    "silicona": ("CDT-SEL-01", "sello", "tina"),
    "tina": ("CDT-SEL-01", "ducha", "pileta_piso", "sifon"),
    "filtracion": ("CDT-SEL-01", "pileta_piso", "sifon"),
    "humedad": ("CDT-SEL-01", "equipo_electrico_zona_humeda"),
    "pintura": ("CDT-PIN-01", "pintura"),
    "muro": ("CDT-PIN-01", "CDT-CER-01"),
    "bano": (
        "bano_accesible",
        "lavamanos",
        "inodoro",
        "griferia",
        "enchufe_interruptor",
        "sifon",
        "pileta_piso",
    ),
    "sshh": ("bano_accesible", "lavamanos", "inodoro", "griferia"),
    "ducha": ("enchufe_interruptor", "equipo_electrico_zona_humeda", "sello_silicona"),
    "enchufe": ("enchufe_interruptor", "equipo_electrico_zona_humeda"),
    "interruptor": ("enchufe_interruptor", "equipo_electrico_zona_humeda"),
    "diferencial": ("enchufe_interruptor", "RIC-E03"),
    "tablero": ("tablero_electrico", "RIC-E04"),
    "cable": ("canalizacion_electrica", "caja_electrica"),
    "caja": ("caja_electrica", "RIC-E06", "RIC-E07"),
    "electrico": (
        "seguridad_electrica",
        "enchufe_interruptor",
        "tablero_electrico",
        "caja_electrica",
    ),
    "electricidad": ("seguridad_electrica", "enchufe_interruptor", "tablero_electrico"),
    "ric": ("seguridad_electrica", "RIC-E01", "RIC-E04"),
    "luminaria": ("luminaria", "luminaria_bano", "centro_iluminacion"),
    "lampara": ("luminaria", "luminaria_bano", "centro_iluminacion"),
    "foco": ("luminaria", "luminaria_bano", "centro_iluminacion"),
    "iluminacion": ("centro_iluminacion", "nivel_iluminacion", "luminaria"),
    "lux": ("nivel_iluminacion", "lux_emergencia_evacuacion", "lux_emergencia_antipanico"),
    "emergencia": ("alumbrado_emergencia", "luminaria_emergencia", "autonomia_emergencia"),
    "presion": ("manometro", "RIDAA-R03", "hidraulica"),
    "manometro": ("manometro", "RIDAA-R03"),
    "hidraulica": ("manometro", "RIDAA-R03"),
    "desague": ("sifon", "tuberia_alcantarillado", "pileta_piso"),
    "alcantarillado": ("tuberia_alcantarillado", "registro_alcantarillado", "sifon"),
    "sifon": ("sifon", "RIDAA-R09"),
    "pileta": ("pileta_piso", "RIDAA-R10"),
    "ridaa": ("instalaciones_sanitarias", "manometro", "sifon", "pileta_piso"),
    "agua": ("tuberia_agua_potable", "tuberia_agua_caliente", "manometro"),
    "puerta": ("puerta_acceso", "puerta_giratoria"),
    "rampa": ("rampa", "OGUC-A06", "OGUC-A08"),
    "escalera": ("escalera", "OGUC-A04", "OGUC-A05"),
    "baranda": ("rampa", "escalera"),
    "pasamanos": ("rampa", "escalera"),
    "pasillo": ("pasillo", "ruta_accesible"),
    "altura": ("recinto_habitable", "pasada_peatonal", "lavamanos"),
    "ventana": ("ventana", "OGUC-H03"),
    "lavamanos": ("lavamanos", "OGUC-A15", "griferia"),
    "inodoro": ("inodoro", "OGUC-A17", "OGUC-A18"),
    "wc": ("inodoro", "OGUC-A17"),
    "incendio": ("resistencia_fuego", "seguridad_contra_incendios"),
    "fuego": ("resistencia_fuego", "seguridad_contra_incendios"),
    "evacuacion": ("ruta_accesible", "escalera"),
    "oguc": ("accesibilidad", "habitabilidad", "bano_accesible"),
}

STOPWORDS = {
    "el",
    "la",
    "los",
    "las",
    "de",
    "del",
    "en",
    "con",
    "por",
    "para",
    "que",
    "una",
    "uno",
    "un",
    "si",
    "es",
    "se",
    "me",
    "mi",
    "su",
    "lo",
    "al",
    "y",
    "o",
    "a",
    "dice",
    "pide",
    "exige",
    "norma",
    "tolerancia",
    "cuanto",
    "cuanta",
    "cual",
    "hay",
    "este",
    "esta",
    "esta",
    "sobre",
    "como",
}

INSERT_RE = re.compile(
    r"INSERT\s+INTO\s+normativa\.reglas\s*\([^)]+\)\s*VALUES\s*(.+?)\s*ON\s+CONFLICT",
    re.IGNORECASE | re.DOTALL,
)


@dataclass(frozen=True)
class NormativeRule:
    """Regla normativa inmutable usada como contexto acotado para el agente."""

    rule_id: str
    source_id: str
    article: str
    category: str
    objeto: str
    metodo: str
    aplica_si: str
    requisito: str
    evidencia_requerida: str
    is_draft: bool = True
    revision: int = 1


def _normalize(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.lower())
    without_accents = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9_]+", " ", without_accents).strip()


def _tokenize(text: str) -> set[str]:
    return {
        tok
        for tok in _normalize(text).split()
        if len(tok) >= 2 and tok not in STOPWORDS
    }


def _parse_sql_tuples(values_block: str) -> list[list[str]]:
    """Parser léxico seguro de tuplas SQL VALUES sin ejecutar SQL."""
    rows: list[list[str]] = []
    i = 0
    n = len(values_block)
    while i < n:
        ch = values_block[i]
        # Ignorar comentarios SQL de línea
        if ch == "-" and i + 1 < n and values_block[i + 1] == "-":
            newline = values_block.find("\n", i)
            i = n if newline == -1 else newline + 1
            continue
        if ch != "(":
            i += 1
            continue
        i += 1
        fields: list[str] = []
        while i < n:
            while i < n and values_block[i] in " \t\r\n,":
                i += 1
            if i < n and values_block[i] == ")":
                i += 1
                break
            if i < n and values_block[i] == "'":
                i += 1
                buf: list[str] = []
                while i < n:
                    if values_block[i] == "'":
                        if i + 1 < n and values_block[i + 1] == "'":
                            buf.append("'")
                            i += 2
                            continue
                        i += 1
                        break
                    buf.append(values_block[i])
                    i += 1
                fields.append("".join(buf))
            else:
                start = i
                while i < n and values_block[i] not in ",)":
                    i += 1
                raw = values_block[start:i].strip()
                fields.append("" if raw.upper() == "NULL" else raw)
        if fields:
            rows.append(fields)
    return rows


def _cdt_baseline_rules() -> list[NormativeRule]:
    """Criterios base del Manual de Tolerancias CDT / CChC (3ª ed., mayo 2018 — Doc. Nº 42)."""
    return [
        NormativeRule(
            rule_id="CDT-CER-01",
            source_id=CDT_SOURCE_ID,
            article="Revestimientos cerámicos y porcelanatos",
            category="terminaciones",
            objeto="ceramica",
            metodo="mixta",
            aplica_si="Revestimientos cerámicos o porcelanatos en muros y pisos de vivienda.",
            requisito=(
                "Palmetas sopladas o con oquedad tienen tolerancia 0 (rechazo total por "
                "riesgo de desprendimiento). Desnivel o ceja máxima entre palmetas contiguas: "
                "1 mm en pavimentos."
            ),
            evidencia_requerida="Prueba de golpe acústico de 3 s y fotografía nítida del paño.",
            is_draft=True,
        ),
        NormativeRule(
            rule_id="CDT-SEL-01",
            source_id=CDT_SOURCE_ID,
            article="Sellos elásticos en recintos húmedos",
            category="terminaciones",
            objeto="sello_silicona",
            metodo="visual",
            aplica_si="Encuentros de tina, ducha, lavamanos y cubiertas en baños y cocinas.",
            requisito=(
                "Cordón de sello elástico continuo, adherido en ambos bordes, sin fisuras, "
                "discontinuidades ni desprendimientos que permitan filtraciones."
            ),
            evidencia_requerida="Fotografía cercana bien iluminada del encuentro sellado.",
            is_draft=True,
        ),
        NormativeRule(
            rule_id="CDT-PIN-01",
            source_id=CDT_SOURCE_ID,
            article="Pinturas interiores lisas",
            category="terminaciones",
            objeto="pintura",
            metodo="visual",
            aplica_si="Superficies pintadas interiores en etapa de terminaciones.",
            requisito=(
                "Sin defectos superiores a 1 mm de espesor o 5 mm de largo observados "
                "perpendicularmente a mínimo 1 metro con luz definitiva."
            ),
            evidencia_requerida="Fotografía perpendicular a 1 m con iluminación uniforme.",
            is_draft=True,
        ),
    ]


class NormativeCatalog:
    """Índice determinista en memoria sobre las migraciones SQL normativas + Manual CDT."""

    def __init__(self, rules: list[NormativeRule]) -> None:
        self.rules = tuple(rules)
        self._by_id = {r.rule_id: r for r in self.rules}
        self._search_index = [
            (
                r,
                _normalize(r.rule_id),
                _normalize(r.objeto),
                _normalize(r.category),
                _tokenize(
                    " ".join(
                        [
                            r.rule_id,
                            r.article,
                            r.category,
                            r.objeto,
                            r.aplica_si,
                            r.requisito,
                        ]
                    )
                ),
            )
            for r in self.rules
        ]

    @classmethod
    def from_migrations_dir(cls, migrations_dir: Path) -> "NormativeCatalog":
        """Carga todas las reglas de `*_normativa_*.sql` en modo solo lectura más reglas CDT."""
        loaded: list[NormativeRule] = []
        if migrations_dir.exists():
            for sql_file in sorted(migrations_dir.glob("*_normativa_*.sql")):
                content = sql_file.read_text(encoding="utf-8")
                for match in INSERT_RE.finditer(content):
                    for fields in _parse_sql_tuples(match.group(1)):
                        if len(fields) < 10:
                            continue
                        # Columnas: id, revision, fuente_id, articulo, categoria, objeto,
                        # metodo, aplica_si, requisito, evidencia_requerida
                        rule_id = fields[0].strip()
                        try:
                            revision = int(fields[1].strip())
                        except ValueError:
                            revision = 1
                        loaded.append(
                            NormativeRule(
                                rule_id=rule_id,
                                source_id=fields[2].strip(),
                                article=fields[3].strip(),
                                category=fields[4].strip(),
                                objeto=fields[5].strip(),
                                metodo=fields[6].strip(),
                                aplica_si=fields[7].strip(),
                                requisito=fields[8].strip(),
                                evidencia_requerida=fields[9].strip(),
                                is_draft=True,
                                revision=revision,
                            )
                        )
        # Si una migración posterior agrega una revisión nueva de la misma regla,
        # vale solo la revisión más alta (la anterior queda 'retirada' en Postgres).
        ultima: dict[str, int] = {}
        for rule in loaded:
            ultima[rule.rule_id] = max(ultima.get(rule.rule_id, 0), rule.revision)
        loaded = [r for r in loaded if r.revision == ultima[r.rule_id]]
        # Deduplicar conservando orden (CDT al frente para priorizar criterios de terminaciones).
        seen: set[str] = set()
        unique: list[NormativeRule] = []
        for rule in [*_cdt_baseline_rules(), *loaded]:
            if rule.rule_id not in seen:
                seen.add(rule.rule_id)
                unique.append(rule)
        return cls(unique)

    def get(self, rule_id: str) -> NormativeRule | None:
        return self._by_id.get(rule_id)

    def search(
        self,
        query: str,
        room_code: str | None = None,
        step_code: str | None = None,
        limit: int = 3,
    ) -> list[NormativeRule]:
        """Devuelve hasta `limit` reglas relevantes usando coincidencia léxica y sinónimos."""
        query_tokens = _tokenize(query)
        context_tokens = _tokenize(" ".join(filter(None, [room_code, step_code])))
        expanded: set[str] = set()
        for tok in query_tokens:
            for key, targets in CHILEAN_SYNONYMS.items():
                if tok == key or tok.startswith(key) or key.startswith(tok):
                    expanded.update(_normalize(t) for t in targets)

        scored: list[tuple[int, int, NormativeRule]] = []
        for idx, (rule, norm_id, norm_obj, norm_cat, full_tokens) in enumerate(
            self._search_index
        ):
            score = 0
            for exp in expanded:
                if exp == norm_id:
                    score += 18
                elif exp == norm_obj:
                    score += 10
                elif exp == norm_cat:
                    score += 6
                elif exp in full_tokens:
                    score += 4
            for tok in query_tokens:
                if tok == norm_id:
                    score += 20
                elif tok in norm_obj:
                    score += 8
                elif tok in norm_cat:
                    score += 5
                elif tok in full_tokens:
                    score += 3
            for ctok in context_tokens:
                if ctok in norm_obj or ctok in norm_cat:
                    score += 2
                elif ctok in full_tokens:
                    score += 1
            if score > 0 and (query_tokens or expanded):
                # Preferir coincidencia real con la consulta sobre solo contexto de recinto
                query_hit = any(
                    tok in full_tokens or tok in norm_id or tok in norm_obj
                    for tok in query_tokens
                ) or any(
                    exp == norm_id or exp == norm_obj or exp == norm_cat or exp in full_tokens
                    for exp in expanded
                )
                if query_hit:
                    scored.append((score, -idx, rule))

        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [item[2] for item in scored[: max(1, limit)]]
