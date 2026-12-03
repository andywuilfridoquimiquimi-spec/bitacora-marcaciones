"""Reglas de negocio: de marcaciones sueltas a una fila por día."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from .config import Config
from .parser import Marcacion, Reporte

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]

# Los 4 eventos que forman el grid
EVENTOS = ("INGRESO", "BREAK-OUT", "BREAK-IN", "SALIDA")

COLUMNAS = [
    "Fecha",
    "Día",
    "Entrada jornada",
    "Salida almuerzo",
    "Entrada almuerzo",
    "Salida jornada",
    "Tiempo almuerzo",
    "Horas trabajadas",
    "Atraso (min)",
    "Horas suplementarias",
    "Observaciones",
]


@dataclass
class DiaLaboral:
    fecha: date
    entrada: datetime | None = None
    salida_almuerzo: datetime | None = None
    entrada_almuerzo: datetime | None = None
    salida: datetime | None = None
    almuerzo: timedelta | None = None
    trabajado: timedelta | None = None
    atraso_min: int = 0
    suplementarias: timedelta = timedelta(0)
    observaciones: list[str] = field(default_factory=list)

    @property
    def dia_semana(self) -> str:
        return DIAS[self.fecha.weekday()]

    def fila(self) -> list[str]:
        return [
            self.fecha.strftime("%d/%m/%Y"),
            self.dia_semana,
            _hm(self.entrada),
            _hm(self.salida_almuerzo),
            _hm(self.entrada_almuerzo),
            _hm(self.salida),
            fmt_duracion(self.almuerzo),
            fmt_duracion(self.trabajado),
            str(self.atraso_min) if self.atraso_min else "",
            fmt_duracion(self.suplementarias) if self.suplementarias else "",
            "; ".join(self.observaciones),
        ]


# ---------- utilidades de formato ----------

def _hm(dt: datetime | None) -> str:
    return dt.strftime("%H:%M") if dt else ""


def fmt_duracion(td: timedelta | None) -> str:
    """timedelta -> 'H:MM' (cadena vacía si es None)."""
    if td is None:
        return ""
    minutos = int(round(td.total_seconds() / 60))
    return f"{minutos // 60}:{minutos % 60:02d}"


# ---------- limpieza de marcaciones de un día ----------

def _colapsar_duplicados(marcs: list[Marcacion], ventana_min: int) -> list[Marcacion]:
    """Quita dobles marcaciones: mismo tipo y separadas por menos de la ventana."""
    resultado: list[Marcacion] = []
    for m in sorted(marcs, key=lambda x: x.momento):
        previa = next((p for p in reversed(resultado) if p.tipo == m.tipo), None)
        if previa and (m.momento - previa.momento) <= timedelta(minutes=ventana_min):
            continue
        resultado.append(m)
    return resultado


def _asignar_eventos(
    marcs: list[Marcacion], obs: list[str]
) -> dict[str, datetime]:
    """Asigna una sola marcación por evento (INGRESO, BREAK-OUT, BREAK-IN, SALIDA).

    - Si un evento se marca varias veces se toma la PRIMERA.
    - Si el equipo registró mal el tipo (p. ej. dos BREAK-OUT y ningún BREAK-IN)
      se corrige usando el orden cronológico y se deja constancia en observaciones.
    """
    slots: dict[str, datetime] = {}
    extras: dict[str, list[datetime]] = {e: [] for e in EVENTOS}
    for m in sorted(marcs, key=lambda x: x.momento):
        if m.tipo not in EVENTOS:
            continue
        if m.tipo in slots:
            extras[m.tipo].append(m.momento)
        else:
            slots[m.tipo] = m.momento

    # a) Primer BREAK-OUT de la mañana sin INGRESO -> en realidad es el ingreso
    if (
        "INGRESO" not in slots
        and "BREAK-OUT" in slots
        and extras["BREAK-OUT"]
        and slots["BREAK-OUT"].time() < time(10, 30)
    ):
        slots["INGRESO"] = slots["BREAK-OUT"]
        slots["BREAK-OUT"] = extras["BREAK-OUT"].pop(0)
        obs.append("Ingreso inferido de marcación BREAK-OUT")

    # b) Dos BREAK-OUT y ningún BREAK-IN -> el segundo es el regreso
    if "BREAK-IN" not in slots and extras["BREAK-OUT"]:
        slots["BREAK-IN"] = extras["BREAK-OUT"].pop(0)
        obs.append("Entrada almuerzo inferida de segundo BREAK-OUT")

    # c) Dos BREAK-IN y ningún BREAK-OUT -> el primero es la salida
    if "BREAK-OUT" not in slots and "BREAK-IN" in slots and extras["BREAK-IN"]:
        slots["BREAK-OUT"] = slots["BREAK-IN"]
        slots["BREAK-IN"] = extras["BREAK-IN"].pop(0)
        obs.append("Salida almuerzo inferida de primer BREAK-IN")

    # d) SALIDA a medio día + otra SALIDA tarde, sin BREAK-IN -> la primera es el regreso
    if (
        "BREAK-IN" not in slots
        and "SALIDA" in slots
        and extras["SALIDA"]
        and slots["SALIDA"].time() < time(13, 0)
    ):
        slots["BREAK-IN"] = slots["SALIDA"]
        slots["SALIDA"] = extras["SALIDA"][-1]
        obs.append("Entrada almuerzo inferida de SALIDA a medio día")

    return slots


# ---------- cálculo por día ----------

def _procesar_dia(dia: date, marcs: list[Marcacion], cfg: Config) -> DiaLaboral:
    d = DiaLaboral(fecha=dia)
    obs = d.observaciones

    validas = [m for m in marcs if m.valida]
    fallidas = [m for m in marcs if not m.valida]

    permisos = [m for m in validas if m.tipo == "PERMISO"]
    for p in permisos:
        obs.append(f"PERMISO registrado {p.momento:%H:%M}")

    validas = _colapsar_duplicados(
        [m for m in validas if m.tipo in EVENTOS], cfg.ventana_duplicado_min
    )
    slots = _asignar_eventos(validas, obs)

    # Opcional: completar con marcaciones fallidas del mismo evento
    if cfg.usar_fallidos:
        for ev in EVENTOS:
            if ev not in slots:
                candidatas = sorted(
                    (m for m in fallidas if m.tipo == ev), key=lambda x: x.momento
                )
                if candidatas:
                    slots[ev] = candidatas[0].momento
                    obs.append(f"{_NOMBRE[ev]} tomada de marcación fallida")

    if not slots and not permisos:
        obs.append("Sin marcaciones válidas (solo intentos fallidos)")

    d.entrada = slots.get("INGRESO")
    d.salida_almuerzo = slots.get("BREAK-OUT")
    d.entrada_almuerzo = slots.get("BREAK-IN")
    d.salida = slots.get("SALIDA")

    faltan = [
        _NOMBRE[e]
        for e, v in zip(EVENTOS, (d.entrada, d.salida_almuerzo, d.entrada_almuerzo, d.salida))
        if v is None
    ]
    if faltan and slots:
        obs.append("Falta: " + ", ".join(faltan))

    # Tiempo de almuerzo
    if d.salida_almuerzo and d.entrada_almuerzo and d.entrada_almuerzo >= d.salida_almuerzo:
        d.almuerzo = d.entrada_almuerzo - d.salida_almuerzo

    # Horas trabajadas (solo si el día está completo)
    if d.entrada and d.salida and d.salida > d.entrada:
        bruto = d.salida - d.entrada
        d.trabajado = bruto - (d.almuerzo or timedelta(0))

    # Atraso
    if d.entrada:
        limite = datetime.combine(dia, cfg.hora_entrada) + timedelta(
            minutes=cfg.tolerancia_atraso_min
        )
        if d.entrada > limite:
            d.atraso_min = int(
                (d.entrada - datetime.combine(dia, cfg.hora_entrada)).total_seconds() // 60
            )

    # Horas suplementarias
    d.suplementarias = _suplementarias(d, cfg)
    return d


_NOMBRE = {
    "INGRESO": "entrada jornada",
    "BREAK-OUT": "salida almuerzo",
    "BREAK-IN": "entrada almuerzo",
    "SALIDA": "salida jornada",
}


def _suplementarias(d: DiaLaboral, cfg: Config) -> timedelta:
    total = timedelta(0)
    fin_oficial = datetime.combine(d.fecha, cfg.hora_salida)
    if d.salida and d.salida > fin_oficial:
        exceso = d.salida - fin_oficial
        if exceso >= timedelta(minutes=cfg.minimo_suplementaria_min):
            total += exceso
    if cfg.contar_antes_entrada and d.entrada:
        ini_oficial = datetime.combine(d.fecha, cfg.hora_entrada)
        if d.entrada < ini_oficial:
            total += ini_oficial - d.entrada

    # Sábado/domingo: todo el tiempo trabajado cuenta como suplementario
    if d.fecha.weekday() >= 5 and d.trabajado:
        d.observaciones.append("Fin de semana: todo el tiempo es suplementario")
        return d.trabajado
    return total


# ---------- API pública ----------

def procesar(reporte: Reporte, cfg: Config | None = None) -> list[DiaLaboral]:
    """Devuelve una DiaLaboral por cada fecha con al menos una marcación."""
    cfg = cfg or Config()
    por_dia: dict[date, list[Marcacion]] = {}
    for m in reporte.marcaciones:
        por_dia.setdefault(m.momento.date(), []).append(m)
    return [_procesar_dia(dia, marcs, cfg) for dia, marcs in sorted(por_dia.items())]


def resumen(dias: list[DiaLaboral]) -> dict[str, str]:
    """Totales para mostrar debajo del grid."""
    total_sup = sum((d.suplementarias for d in dias), timedelta(0))
    total_trab = sum((d.trabajado or timedelta(0) for d in dias), timedelta(0))
    return {
        "Días con marcación": str(len(dias)),
        "Días completos (4 marcaciones)": str(
            sum(1 for d in dias if d.entrada and d.salida_almuerzo and d.entrada_almuerzo and d.salida)
        ),
        "Días con atraso": str(sum(1 for d in dias if d.atraso_min)),
        "Atraso total (min)": str(sum(d.atraso_min for d in dias)),
        "Días con suplementarias": str(sum(1 for d in dias if d.suplementarias)),
        "Total horas suplementarias": fmt_duracion(total_sup) or "0:00",
        "Total horas trabajadas": fmt_duracion(total_trab) or "0:00",
    }
