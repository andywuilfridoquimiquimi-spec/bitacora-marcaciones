"""Punto de entrada.

  python main.py                      -> abre la interfaz gráfica
  python main.py reporte.pdf -o x.xlsx -> modo consola
"""
import sys

if len(sys.argv) > 1:
    from bitacora.cli import main as cli_main

    raise SystemExit(cli_main())
else:
    from bitacora.gui import main as gui_main

    gui_main()
