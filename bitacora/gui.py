"""Interfaz gráfica (Tkinter) con el grid de marcaciones."""
from __future__ import annotations

import sys
import tkinter as tk
from datetime import datetime, time
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .config import Config
from .exportador import exportar_csv, exportar_excel
from .parser import Reporte, leer_pdf
from .procesador import COLUMNAS, DiaLaboral, procesar, resumen

ASSETS = Path(__file__).resolve().parent.parent / "assets"


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Bitácora de marcaciones")
        self.geometry("1250x680")
        self.minsize(1000, 500)

        self.reporte: Reporte | None = None
        self.dias: list[DiaLaboral] = []

        self.var_entrada = tk.StringVar(value="08:00")
        self.var_salida = tk.StringVar(value="16:30")
        self.var_tolerancia = tk.StringVar(value="0")
        self.var_fallidos = tk.BooleanVar(value=False)
        self.var_filtro = tk.StringVar(value="Todos")
        self.var_empleado = tk.StringVar(value="Sin archivo cargado")

        self._poner_icono()
        self._construir()

    # ---------------- interfaz ----------------
    def _poner_icono(self) -> None:
        """Reemplaza el ícono por defecto de Tk por el logo del proyecto."""
        # En Windows, sin esto la barra de tareas agrupa la ventana bajo el
        # ícono de python.exe en lugar del ícono propio.
        if sys.platform == "win32":
            try:
                import ctypes

                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                    "upse.bitacora.marcaciones"
                )
            except Exception:  # noqa: BLE001
                pass
        ruta = ASSETS / "icono.png"
        try:
            self._icono = tk.PhotoImage(file=str(ruta))
            self.iconphoto(True, self._icono)
        except tk.TclError as e:
            print(f"Aviso: no se pudo cargar el ícono ({ruta}): {e}", file=sys.stderr)

    def _construir(self) -> None:
        barra = ttk.Frame(self, padding=8)
        barra.pack(fill="x")
        ttk.Button(barra, text="Abrir PDF…", command=self.abrir_pdf).pack(side="left")
        ttk.Button(barra, text="Exportar Excel", command=lambda: self.exportar("xlsx")).pack(side="left", padx=4)
        ttk.Button(barra, text="Exportar CSV", command=lambda: self.exportar("csv")).pack(side="left")
        ttk.Label(barra, textvariable=self.var_empleado, font=("Segoe UI", 10, "bold")).pack(side="right")

        cfg = ttk.LabelFrame(self, text="Jornada y opciones", padding=8)
        cfg.pack(fill="x", padx=8)
        ttk.Label(cfg, text="Entrada (HH:MM):").grid(row=0, column=0, sticky="w")
        ttk.Entry(cfg, textvariable=self.var_entrada, width=7).grid(row=0, column=1, padx=(4, 14))
        ttk.Label(cfg, text="Salida (HH:MM):").grid(row=0, column=2, sticky="w")
        ttk.Entry(cfg, textvariable=self.var_salida, width=7).grid(row=0, column=3, padx=(4, 14))
        ttk.Label(cfg, text="Tolerancia atraso (min):").grid(row=0, column=4, sticky="w")
        ttk.Entry(cfg, textvariable=self.var_tolerancia, width=5).grid(row=0, column=5, padx=(4, 14))
        ttk.Checkbutton(
            cfg, text="Completar con marcaciones fallidas", variable=self.var_fallidos
        ).grid(row=0, column=6, padx=(0, 14))
        ttk.Button(cfg, text="Recalcular", command=self.recalcular).grid(row=0, column=7)

        filtro = ttk.Frame(self, padding=(8, 6))
        filtro.pack(fill="x")
        ttk.Label(filtro, text="Mostrar:").pack(side="left")
        cb = ttk.Combobox(
            filtro,
            textvariable=self.var_filtro,
            state="readonly",
            width=28,
            values=["Todos", "Solo con suplementarias", "Solo con atraso", "Solo con observaciones"],
        )
        cb.pack(side="left", padx=6)
        cb.bind("<<ComboboxSelected>>", lambda _e: self.refrescar_grid())

        marco = ttk.Frame(self)
        marco.pack(fill="both", expand=True, padx=8)
        self.tree = ttk.Treeview(marco, columns=COLUMNAS, show="headings", selectmode="browse")
        anchos = [90, 90, 105, 105, 110, 100, 100, 110, 85, 125, 360]
        for col, ancho in zip(COLUMNAS, anchos):
            self.tree.heading(col, text=col)
            self.tree.column(col, width=ancho, anchor="w" if col in ("Día", "Observaciones") else "center")
        sy = ttk.Scrollbar(marco, orient="vertical", command=self.tree.yview)
        sx = ttk.Scrollbar(marco, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sy.grid(row=0, column=1, sticky="ns")
        sx.grid(row=1, column=0, sticky="ew")
        marco.rowconfigure(0, weight=1)
        marco.columnconfigure(0, weight=1)
        self.tree.tag_configure("sup", background="#FFF2CC")
        self.tree.tag_configure("atraso", background="#FCE4D6")
        self.tree.tag_configure("obs", background="#EDEDED")

        self.var_resumen = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.var_resumen, padding=8, wraplength=1200).pack(fill="x")

    # ---------------- acciones ----------------
    def _config(self) -> Config | None:
        try:
            ent = datetime.strptime(self.var_entrada.get().strip(), "%H:%M").time()
            sal = datetime.strptime(self.var_salida.get().strip(), "%H:%M").time()
            tol = int(self.var_tolerancia.get().strip() or 0)
        except ValueError:
            messagebox.showerror("Datos inválidos", "Use el formato HH:MM para las horas y un número entero para la tolerancia.")
            return None
        if sal <= ent:
            messagebox.showerror("Datos inválidos", "La hora de salida debe ser posterior a la de entrada.")
            return None
        return Config(
            hora_entrada=ent,
            hora_salida=sal,
            tolerancia_atraso_min=max(tol, 0),
            usar_fallidos=self.var_fallidos.get(),
        )

    def abrir_pdf(self) -> None:
        ruta = filedialog.askopenfilename(
            title="Seleccione el PDF de marcaciones",
            filetypes=[("Archivos PDF", "*.pdf")],
        )
        if not ruta:
            return
        try:
            self.config(cursor="watch")
            self.update_idletasks()
            self.reporte = leer_pdf(ruta)
        except Exception as e:  # noqa: BLE001 - se muestra al usuario
            messagebox.showerror("No se pudo leer el PDF", str(e))
            return
        finally:
            self.config(cursor="")
        etiqueta = f"{self.reporte.codigo} {self.reporte.nombre}".strip() or Path(ruta).name
        self.var_empleado.set(etiqueta)
        self.recalcular()

    def recalcular(self) -> None:
        if not self.reporte:
            messagebox.showinfo("Sin datos", "Primero abra un PDF.")
            return
        cfg = self._config()
        if cfg is None:
            return
        self.dias = procesar(self.reporte, cfg)
        self.refrescar_grid()

    def refrescar_grid(self) -> None:
        self.tree.delete(*self.tree.get_children())
        modo = self.var_filtro.get()
        for d in self.dias:
            if modo == "Solo con suplementarias" and not d.suplementarias:
                continue
            if modo == "Solo con atraso" and not d.atraso_min:
                continue
            if modo == "Solo con observaciones" and not d.observaciones:
                continue
            tags = []
            if d.observaciones:
                tags.append("obs")
            if d.atraso_min:
                tags.append("atraso")
            if d.suplementarias:
                tags.append("sup")
            self.tree.insert("", "end", values=d.fila(), tags=tags)
        r = resumen(self.dias)
        self.var_resumen.set("   |   ".join(f"{k}: {v}" for k, v in r.items()))

    def exportar(self, formato: str) -> None:
        if not self.dias:
            messagebox.showinfo("Sin datos", "No hay datos para exportar.")
            return
        ext = ".xlsx" if formato == "xlsx" else ".csv"
        ruta = filedialog.asksaveasfilename(
            defaultextension=ext,
            initialfile=f"marcaciones{ext}",
            filetypes=[("Excel", "*.xlsx")] if formato == "xlsx" else [("CSV", "*.csv")],
        )
        if not ruta:
            return
        try:
            if formato == "xlsx":
                exportar_excel(self.dias, ruta, self.reporte.nombre, self.reporte.codigo)
            else:
                exportar_csv(self.dias, ruta)
        except OSError as e:
            messagebox.showerror("No se pudo guardar", f"{e}\n\nSi el archivo está abierto en Excel, ciérrelo e intente de nuevo.")
            return
        messagebox.showinfo("Listo", f"Archivo guardado en:\n{ruta}")


def main() -> None:
    App().mainloop()


if __name__ == "__main__":
    main()
