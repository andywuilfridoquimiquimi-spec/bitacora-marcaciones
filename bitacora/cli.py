"""Interfaz de línea de comandos."""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, time
from pathlib import Path

from .config import Config
from .exportador import exportar_csv, exportar_excel
from .parser import leer_pdf
from .procesador import COLUMNAS, procesar, resumen


def _hora(texto: str) -> time:
    try:
        return datetime.strptime(texto, "%H:%M").time()
    except ValueError:
        raise argparse.ArgumentTypeError(f"Hora inválida '{texto}', use HH:MM")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="bitacora",
        description="Convierte un PDF de marcaciones en un grid diario con horas suplementarias.",
    )
    p.add_argument("pdf", help="Ruta del PDF de marcaciones")
    p.add_argument("-o", "--salida", help="Archivo de salida (.xlsx o .csv). Sin esto se imprime en pantalla")
    p.add_argument("--entrada", type=_hora, default=time(8, 0), help="Hora oficial de entrada (HH:MM). Por defecto 08:00")
    p.add_argument("--salida-jornada", type=_hora, default=time(16, 30), help="Hora oficial de salida (HH:MM). Por defecto 16:30")
    p.add_argument("--tolerancia", type=int, default=0, help="Minutos de gracia para el atraso")
    p.add_argument("--usar-fallidos", action="store_true", help="Completar eventos faltantes con marcaciones fallidas")
    args = p.parse_args(argv)

    cfg = Config(
        hora_entrada=args.entrada,
        hora_salida=args.salida_jornada,
        tolerancia_atraso_min=args.tolerancia,
        usar_fallidos=args.usar_fallidos,
    )
    try:
        reporte = leer_pdf(args.pdf)
    except (FileNotFoundError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    dias = procesar(reporte, cfg)

    if args.salida:
        destino = Path(args.salida)
        if destino.suffix.lower() == ".csv":
            exportar_csv(dias, destino)
        else:
            exportar_excel(dias, destino.with_suffix(".xlsx"), reporte.nombre, reporte.codigo)
        print(f"Archivo generado: {destino}")
    else:
        print(" | ".join(COLUMNAS))
        for d in dias:
            print(" | ".join(d.fila()))

    print()
    for k, v in resumen(dias).items():
        print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
