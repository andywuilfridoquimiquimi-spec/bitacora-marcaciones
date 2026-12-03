# Bitácora de marcaciones

Convierte un PDF de **REPORTE GENERAL MARCACIONES** en un grid diario con:

| Entrada jornada | Salida almuerzo | Entrada almuerzo | Salida jornada | Tiempo almuerzo | Horas trabajadas | Atraso | Horas suplementarias | Observaciones |
|---|---|---|---|---|---|---|---|---|

Incluye interfaz gráfica (Tkinter), modo consola y exportación a Excel/CSV.

## Reglas de negocio

- **Jornada oficial:** entrada 08:00, salida 16:30 (configurable).
- **Una marcación por evento:** si se marca dos veces el mismo evento se toma la primera.
- **Solo marcaciones válidas (`OK`)**. Los intentos `Fallido` / `No puso Ded` se ignoran
  (opción para usarlos cuando el evento no tiene ninguna marcación válida).
- **Horas suplementarias:** tiempo trabajado después de la hora oficial de salida (16:30).
  El tiempo antes de las 08:00 no cuenta (opción `contar_antes_entrada` en `config.py`).
- **Sábado/domingo:** todo el tiempo trabajado se marca como suplementario.
- **Atraso:** minutos de entrada posteriores a las 08:00 (con tolerancia opcional).
- **Etiquetas mal registradas por el reloj** (p. ej. dos `BREAK-OUT` y ningún `BREAK-IN`)
  se corrigen por orden cronológico y se anota en *Observaciones*.
- `PERMISO` se registra solo como observación.

## Instalación

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
```

En Linux, Tkinter puede requerir `sudo apt install python3-tk`.

## Uso

```bash
python main.py                                   # interfaz gráfica
python main.py reporte.pdf                       # imprime el grid en consola
python main.py reporte.pdf -o salida.xlsx        # exporta a Excel
python main.py reporte.pdf -o salida.csv --entrada 07:30 --salida-jornada 16:00
```

## Estructura

```
main.py                 punto de entrada (GUI o consola)
bitacora/config.py      parámetros de la jornada
bitacora/parser.py      lectura del PDF y marcaciones
bitacora/procesador.py  reglas: una fila por día, atrasos, suplementarias
bitacora/exportador.py  Excel (con colores y hoja Resumen) y CSV
bitacora/gui.py         interfaz Tkinter
bitacora/cli.py         interfaz de consola
assets/                 ícono de la aplicación (icono.png / icono.ico)
tests/                  pruebas con pytest
docs/                   manual de usuario (versión digital del manual impreso)
```

## Pruebas

```bash
python -m pytest -q
```

## Privacidad

Los PDF de marcaciones contienen datos personales. El `.gitignore` excluye `*.pdf`, `*.xlsx` y `*.csv`
(salvo los PDF dentro de `docs/`, como el manual); no subas reportes reales al repositorio.
