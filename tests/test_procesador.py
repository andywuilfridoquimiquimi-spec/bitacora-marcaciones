from datetime import time, timedelta

from bitacora.config import Config
from bitacora.parser import parsear_linea, parsear_texto
from bitacora.procesador import fmt_duracion, procesar


def _dias(texto: str, cfg: Config | None = None):
    return procesar(parsear_texto(texto), cfg)


def test_parsear_linea_valida():
    m = parsear_linea("03-ene-2024 12:08 172.20.20.41 BREAK-OUT OK")
    assert m is not None
    assert (m.momento.month, m.momento.hour, m.momento.minute) == (1, 12, 8)
    assert m.tipo == "BREAK-OUT" and m.valida


def test_parsear_linea_fallida_y_ruido():
    assert parsear_linea("02-may-2024 7:44 172.20.20.42 INGRESO Fallido").valida is False
    assert parsear_linea("REPORTE GENERAL MARCACIONES") is None
    assert parsear_linea("Fecha Marcacion Zona - Equipo Tipo Registro Resultado") is None


def test_dia_normal_con_suplementarias_y_atraso():
    d = _dias(
        "08-ene-2024 8:05 172.20.20.41 INGRESO OK\n"
        "08-ene-2024 12:09 172.20.20.41 BREAK-OUT OK\n"
        "08-ene-2024 12:28 172.20.20.41 BREAK-IN OK\n"
        "08-ene-2024 17:37 172.20.20.41 SALIDA OK\n"
    )[0]
    assert d.atraso_min == 5
    assert d.suplementarias == timedelta(hours=1, minutes=7)
    assert fmt_duracion(d.almuerzo) == "0:19"
    assert fmt_duracion(d.trabajado) == "9:13"


def test_salida_antes_de_hora_no_genera_suplementarias():
    d = _dias(
        "09-ene-2024 7:52 e INGRESO OK\n09-ene-2024 12:02 e BREAK-OUT OK\n"
        "09-ene-2024 12:19 e BREAK-IN OK\n09-ene-2024 14:50 e SALIDA OK\n"
    )[0]
    assert d.suplementarias == timedelta(0) and d.atraso_min == 0


def test_doble_marcacion_toma_una_sola():
    d = _dias(
        "08-may-2024 7:38 e INGRESO OK\n08-may-2024 12:03 e BREAK-OUT OK\n"
        "08-may-2024 12:18 e BREAK-IN OK\n08-may-2024 18:12 e SALIDA OK\n"
        "08-may-2024 18:13 e SALIDA OK\n"
    )[0]
    assert d.salida.strftime("%H:%M") == "18:12"


def test_doble_marcacion_lejana_con_contraparte_toma_la_primera():
    d = _dias(
        "28-feb-2024 7:35 e INGRESO OK\n28-feb-2024 12:00 e BREAK-OUT OK\n"
        "28-feb-2024 12:18 e BREAK-OUT OK\n28-feb-2024 12:18 e BREAK-IN OK\n"
        "28-feb-2024 17:25 e SALIDA OK\n"
    )[0]
    assert d.salida_almuerzo.strftime("%H:%M") == "12:00"
    assert d.entrada_almuerzo.strftime("%H:%M") == "12:18"


def test_fallidos_se_ignoran_por_defecto_y_se_pueden_usar():
    texto = (
        "02-may-2024 7:44 e INGRESO Fallido\n02-may-2024 17:30 e SALIDA Fallido\n"
    )
    d = _dias(texto)[0]
    assert d.entrada is None and d.salida is None
    assert "Sin marcaciones válidas" in d.observaciones[0]
    d2 = _dias(texto, Config(usar_fallidos=True))[0]
    assert d2.entrada.strftime("%H:%M") == "07:44"
    assert d2.salida.strftime("%H:%M") == "17:30"


def test_correccion_etiquetas_break_out_duplicado():
    d = _dias(
        "25-mar-2024 8:00 e INGRESO OK\n25-mar-2024 12:02 e BREAK-OUT OK\n"
        "25-mar-2024 12:14 e BREAK-OUT OK\n25-mar-2024 18:23 e SALIDA OK\n"
    )[0]
    assert d.entrada_almuerzo.strftime("%H:%M") == "12:14"
    assert any("inferida" in o for o in d.observaciones)


def test_horario_configurable():
    cfg = Config(hora_entrada=time(7, 0), hora_salida=time(15, 0))
    d = _dias(
        "08-ene-2024 7:30 e INGRESO OK\n08-ene-2024 12:00 e BREAK-OUT OK\n"
        "08-ene-2024 12:30 e BREAK-IN OK\n08-ene-2024 16:00 e SALIDA OK\n",
        cfg,
    )[0]
    assert d.atraso_min == 30
    assert d.suplementarias == timedelta(hours=1)


def test_dia_incompleto_marca_faltantes():
    d = _dias("19-ene-2024 7:59 e INGRESO OK\n19-ene-2024 12:02 e BREAK-OUT OK\n")[0]
    assert d.trabajado is None
    assert "Falta" in d.observaciones[-1]
