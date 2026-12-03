"""Exportación del grid a Excel y CSV."""
from __future__ import annotations

import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .procesador import COLUMNAS, DiaLaboral, resumen


def exportar_csv(dias: list[DiaLaboral], ruta: str | Path) -> Path:
    ruta = Path(ruta)
    # utf-8-sig y ';' para que Excel en español lo abra bien
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(COLUMNAS)
        for d in dias:
            w.writerow(d.fila())
    return ruta


def exportar_excel(
    dias: list[DiaLaboral],
    ruta: str | Path,
    nombre: str = "",
    codigo: str = "",
) -> Path:
    ruta = Path(ruta)
    wb = Workbook()
    ws = wb.active
    ws.title = "Marcaciones"

    fila0 = 1
    if nombre or codigo:
        ws.cell(row=1, column=1, value=f"Empleado: {codigo} {nombre}".strip()).font = Font(
            bold=True, size=12
        )
        fila0 = 3

    borde = Side(style="thin", color="BBBBBB")
    caja = Border(left=borde, right=borde, top=borde, bottom=borde)
    cab_fill = PatternFill("solid", fgColor="1F4E78")
    sup_fill = PatternFill("solid", fgColor="FFF2CC")
    atr_fill = PatternFill("solid", fgColor="FCE4D6")
    obs_fill = PatternFill("solid", fgColor="EDEDED")

    for c, titulo in enumerate(COLUMNAS, start=1):
        cel = ws.cell(row=fila0, column=c, value=titulo)
        cel.font = Font(bold=True, color="FFFFFF")
        cel.fill = cab_fill
        cel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cel.border = caja

    for i, d in enumerate(dias, start=fila0 + 1):
        for c, valor in enumerate(d.fila(), start=1):
            cel = ws.cell(row=i, column=c, value=valor)
            cel.border = caja
            cel.alignment = Alignment(
                horizontal="left" if c in (2, 11) else "center", vertical="center"
            )
        if d.suplementarias:
            ws.cell(row=i, column=10).fill = sup_fill
        if d.atraso_min:
            ws.cell(row=i, column=9).fill = atr_fill
        if d.observaciones:
            ws.cell(row=i, column=11).fill = obs_fill

    anchos = [12, 12, 15, 15, 16, 14, 14, 15, 12, 16, 55]
    for c, a in enumerate(anchos, start=1):
        ws.column_dimensions[get_column_letter(c)].width = a
    ws.freeze_panes = ws.cell(row=fila0 + 1, column=1)
    ws.auto_filter.ref = f"A{fila0}:{get_column_letter(len(COLUMNAS))}{fila0 + len(dias)}"

    # Hoja de resumen
    rs = wb.create_sheet("Resumen")
    rs.append(["Indicador", "Valor"])
    for cel in rs[1]:
        cel.font = Font(bold=True, color="FFFFFF")
        cel.fill = cab_fill
    for k, v in resumen(dias).items():
        rs.append([k, v])
    rs.column_dimensions["A"].width = 34
    rs.column_dimensions["B"].width = 14

    wb.save(ruta)
    return ruta
