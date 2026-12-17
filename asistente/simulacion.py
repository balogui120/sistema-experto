"""Simulación del riego y métricas.

Modelo sencillo de la humedad del suelo, paso de una hora. El controlador
decide UNA vez al día (a las 7:00) cuántos minutos regar, que es lo que pide
el enunciado («minutos de riego al día»). Todos los controladores se prueban
con el mismo clima, para que la comparación sea justa.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import numpy as np

from asistente.difuso import calcular_minutos_riego

# ---- parámetros del modelo (decisiones del grupo, ver README) ----
HORA_RIEGO = 7              # hora a la que se decide y se riega
INFILTRACION = 0.5          # % de humedad que sube por cada minuto de riego
LLUVIA_A_HUMEDAD = 1.0      # % de humedad que sube por cada mm de lluvia
EVAPORACION = 0.02          # % que baja por hora y por grado de temperatura
ABSORCION = 0.03            # % que consumen las plantas por hora
UMBRAL_DRENAJE = 80.0       # por encima de esto el suelo drena (se encharca)
TASA_DRENAJE = 0.08         # fracción del exceso que drena cada hora
ENCHARCADO = 80.0           # % a partir del cual se cuenta «suelo encharcado»
SECO = 30.0                 # % por debajo del cual se cuenta «suelo seco»


@dataclass
class Clima:
    temp_dia: list[float]      # temperatura media de cada día (°C)
    lluvia: list[float]        # mm de lluvia en cada hora


@dataclass
class ResultadoSimulacion:
    nombre: str
    temperatura: list[float]
    humedad: list[float]
    riego: list[float]         # minutos regados en cada hora (casi todas 0)
    metricas: dict[str, float]


def generar_clima(dias: int, temp_media: float = 14.0, semilla: int = 42) -> Clima:
    """Clima fresco (10-17 °C es la franja del mildiu) con algunos días de lluvia."""
    rng = np.random.default_rng(semilla)
    temp_dia = [temp_media + 3 * math.sin(2 * math.pi * d / 7) + rng.normal(0, 1.5) for d in range(dias)]
    lluvia = [0.0] * (dias * 24)
    for d in range(dias):
        if rng.random() < 0.25:                       # 25 % de días con lluvia
            mm = rng.uniform(10, 30)
            for h in range(3, 9):                     # cae de 3:00 a 8:00
                lluvia[d * 24 + h] = mm / 6
    return Clima(temp_dia, lluvia)


def temperatura_horaria(hora_del_dia: int, media_dia: float, amplitud: float = 5.0) -> float:
    """Ciclo diario: mínimo de madrugada, máximo a las 15:00."""
    return media_dia + amplitud * math.cos((hora_del_dia - 15) * 2 * math.pi / 24)


# ---- controladores: (humedad %, temperatura °C) -> minutos de riego ----

def controlador_on_off(humedad: float, temperatura: float) -> float:
    """Referencia por umbrales: 20 min si está seco, 8 min si medio, nada si húmedo."""
    if humedad < 35:
        return 20.0
    if humedad < 55:
        return 8.0
    return 0.0


def controlador_temporizador(humedad: float, temperatura: float) -> float:
    """Referencia de jardín real: 10 minutos cada día, llueva o no."""
    return 10.0


CONTROLADORES: dict[str, Callable[[float, float], float]] = {
    "difuso": calcular_minutos_riego,
    "on_off": controlador_on_off,
    "temporizador": controlador_temporizador,
}


def simular(nombre: str, controlador: Callable[[float, float], float], clima: Clima,
            humedad_inicial: float = 50.0) -> ResultadoSimulacion:
    humedad = humedad_inicial
    temps, humedades, riegos = [], [], []
    for hora in range(len(clima.lluvia)):
        dia, hora_del_dia = divmod(hora, 24)
        temp = temperatura_horaria(hora_del_dia, clima.temp_dia[dia])

        riego = 0.0
        if hora_del_dia == HORA_RIEGO:
            riego = min(30.0, max(0.0, controlador(humedad, clima.temp_dia[dia])))

        humedad += riego * INFILTRACION + clima.lluvia[hora] * LLUVIA_A_HUMEDAD
        humedad -= max(0.0, temp) * EVAPORACION + ABSORCION
        if humedad > UMBRAL_DRENAJE:
            humedad -= (humedad - UMBRAL_DRENAJE) * TASA_DRENAJE
        humedad = min(100.0, max(0.0, humedad))

        temps.append(temp)
        humedades.append(humedad)
        riegos.append(riego)
    return ResultadoSimulacion(nombre, temps, humedades, riegos, calcular_metricas(temps, humedades, riegos))


def calcular_metricas(temps: list[float], humedades: list[float], riegos: list[float]) -> dict[str, float]:
    t, h = np.array(temps), np.array(humedades)
    encharcado = h >= ENCHARCADO
    return {
        "horas_encharcado": int(encharcado.sum()),
        # la métrica que pide el dosier: suelo encharcado con 10-17 °C (condición del mildiu)
        "horas_encharcado_10_17": int((encharcado & (t >= 10) & (t <= 17)).sum()),
        "horas_secas": int((h < SECO).sum()),
        "humedad_media": float(h.mean()),
        "riego_total_min": float(sum(riegos)),
    }


def comparar_controladores(dias: int = 14, humedad_inicial: float = 50.0, semilla: int = 42) -> list[ResultadoSimulacion]:
    clima = generar_clima(dias, semilla=semilla)
    return [simular(nombre, ctrl, clima, humedad_inicial) for nombre, ctrl in CONTROLADORES.items()]


def resumen_metricas(resultados: list[ResultadoSimulacion]) -> str:
    etiquetas = {
        "horas_encharcado": "Horas con suelo encharcado (>=80%)",
        "horas_encharcado_10_17": "Horas encharcado y 10-17 °C (riesgo mildiu)",
        "horas_secas": "Horas con suelo seco (<30%)",
        "humedad_media": "Humedad media (%)",
        "riego_total_min": "Riego total (min)",
    }
    lineas = ["Comparación de controladores", "=" * 28, ""]
    for r in resultados:
        lineas.append(f"[{r.nombre}]")
        for clave, texto in etiquetas.items():
            valor = r.metricas[clave]
            lineas.append(f"  - {texto}: {valor:.1f}" if isinstance(valor, float) else f"  - {texto}: {valor}")
        lineas.append("")
    return "\n".join(lineas)
