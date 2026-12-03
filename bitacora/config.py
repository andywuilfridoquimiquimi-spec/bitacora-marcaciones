"""Parámetros de la jornada laboral."""
from dataclasses import dataclass
from datetime import time


@dataclass
class Config:
    # Horario oficial de la jornada
    hora_entrada: time = time(8, 0)
    hora_salida: time = time(16, 30)

    # Minutos de gracia para considerar atraso (0 = estricto)
    tolerancia_atraso_min: int = 0

    # Minutos mínimos después de la hora de salida para contar suplementaria
    minimo_suplementaria_min: int = 0

    # Si es True, el tiempo trabajado antes de la hora de entrada también
    # se cuenta como suplementario (por defecto NO)
    contar_antes_entrada: bool = False

    # Si es True, cuando falta una marcación válida en un evento se usa
    # una marcación "Fallido" (huella no reconocida) de ese mismo evento
    usar_fallidos: bool = False

    # Marcaciones separadas por menos de estos minutos y con el mismo tipo
    # se consideran una doble marcación
    ventana_duplicado_min: int = 5
