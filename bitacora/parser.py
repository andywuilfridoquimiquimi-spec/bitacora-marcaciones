"""Lectura del PDF 'REPORTE GENERAL MARCACIONES' y conversión a marcaciones."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pdfplumber

MESES = {
    "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
    "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12,
}

TIPOS = ("INGRESO", "BREAK-OUT", "BREAK-IN", "SALIDA", "PERMISO")

# Ej.: 02-ene-2024 7:51 172.20.20.41 INGRESO OK
_RE_LINEA = re.compile(
    r"^(?P<d>\d{1,2})-(?P<m>[a-záéíóú]{3})-(?P<y>\d{4})\s+"
    r"(?P<h>\d{1,2}):(?P<mi>\d{2})\s+"
    r"(?P<equipo>\S+)\s+"
    r"(?P<tipo>INGRESO|BREAK-OUT|BREAK-IN|SALIDA|PERMISO)\s+"
    r"(?P<resultado>.+?)\s*$",
    re.IGNORECASE,
)

# Ej.: 4956 ANCHUNDIA GARCIA GONZALO EVARISTO
_RE_EMPLEADO = re.compile(r"^(?P<codigo>\d+)\s+(?P<nombre>[A-ZÁÉÍÓÚÑ ]{5,})$")


@dataclass(frozen=True)
class Marcacion:
    momento: datetime
    equipo: str
    tipo: str          # INGRESO | BREAK-OUT | BREAK-IN | SALIDA | PERMISO
    resultado: str     # OK | Fallido | No puso Ded ...

    @property
    def valida(self) -> bool:
        return self.resultado.strip().upper() == "OK"


@dataclass
class Reporte:
    codigo: str
    nombre: str
    encabezado: str
    marcaciones: list[Marcacion]


def parsear_linea(linea: str) -> Marcacion | None:
    """Devuelve la marcación de una línea de texto, o None si no es una marcación."""
    m = _RE_LINEA.match(linea.strip())
    if not m:
        return None
    mes = MESES.get(m["m"].lower())
    if mes is None:
        return None
    try:
        momento = datetime(
            int(m["y"]), mes, int(m["d"]), int(m["h"]), int(m["mi"])
        )
    except ValueError:
        return None
    return Marcacion(
        momento=momento,
        equipo=m["equipo"],
        tipo=m["tipo"].upper(),
        resultado=m["resultado"].strip(),
    )


def parsear_texto(texto: str) -> Reporte:
    """Convierte el texto completo del reporte en un objeto Reporte."""
    marcaciones: list[Marcacion] = []
    codigo = nombre = ""
    encabezado: list[str] = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea:
            continue
        marc = parsear_linea(linea)
        if marc:
            marcaciones.append(marc)
            continue
        emp = _RE_EMPLEADO.match(linea)
        if emp and not codigo:
            codigo, nombre = emp["codigo"], emp["nombre"].strip()
        elif linea.startswith(("EMPRESA", "LOCALIDAD", "AGENCIA")):
            encabezado.append(linea)
    # Se ordenan cronológicamente (el orden del PDF ya lo es, pero se asegura)
    marcaciones.sort(key=lambda x: x.momento)
    return Reporte(codigo, nombre, " | ".join(encabezado), marcaciones)


def leer_pdf(ruta: str | Path) -> Reporte:
    """Lee un PDF de marcaciones y devuelve el Reporte."""
    ruta = Path(ruta)
    if not ruta.is_file():
        raise FileNotFoundError(f"No existe el archivo: {ruta}")
    partes: list[str] = []
    with pdfplumber.open(ruta) as pdf:
        for pagina in pdf.pages:
            partes.append(pagina.extract_text() or "")
    reporte = parsear_texto("\n".join(partes))
    if not reporte.marcaciones:
        raise ValueError(
            "No se encontraron marcaciones en el PDF. "
            "Verifique que sea un 'REPORTE GENERAL MARCACIONES' con texto seleccionable."
        )
    return reporte
