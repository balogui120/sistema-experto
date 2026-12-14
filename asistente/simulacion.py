"""Simulación del riego y cálculo de métricas.

Modelo discreto por horas. Compara el controlador difuso con un controlador
de referencia on-off. No contiene conocimiento agronómico del YAML; solo
parámetros del modelo físico simulado (documentados en README).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from asistente.difuso import calcular_minutos_riego


@dataclass
class PasoSimulacion:
    hora: int
    dia: int
    hora_del_dia: int
    temperatura: float
    humedad_suelo: float
    lluvia_mm: float
    riego_min: float
    riego_mm: float


@dataclass
class ResultadoSimulacion:
    nombre: str
    pasos: list[PasoSimulacion]
    metricas: dict[str, float]


def temperatura_horaria(hora: int, temp_media: float = 18.0, amplitud: float = 8.0) -> float:
    """Perfil diario sinusoidal simple (mínimo de madrugada, máximo tarde)."""
    # pico a las 15:00
    fase = (hora % 24 - 15) * 2 * np.pi / 24
    return float(temp_media + amplitud * np.cos(fase))


def lluvia_horaria(hora: int, rng: np.random.Generator) -> float:
    """Lluvia ocasional: algunos episodios por simulación."""
    # probabilidad pequeña por hora; intensidad moderada
    if rng.random() < 0.03:
        return float(rng.uniform(0.5, 3.0))
    return 0.0


def controlador_referencia(humedad_suelo: float, temperatura_aire: float) -> float:
    """On-off simple: riega 20 min si está seco, 8 min si medio, nada si húmedo."""
    if humedad_suelo < 35:
        return 20.0
    if humedad_suelo < 55:
        return 8.0
    return 0.0


def simular(
    nombre: str,
    controlador: Callable[[float, float], float],
    dias: int = 7,
    humedad_inicial: float = 45.0,
    temp_media: float = 18.0,
    amplitud_termica: float = 8.0,
    semilla: int = 42,
    capacidad_campo: float = 100.0,
) -> ResultadoSimulacion:
    rng = np.random.default_rng(semilla)
    humedad = float(np.clip(humedad_inicial, 0.0, capacidad_campo))
    pasos: list[PasoSimulacion] = []

    # parámetros del modelo (documentados en README)
    infiltracion_por_min = 0.35     # % humedad por minuto de riego
    drenaje_umbral = 80.0           # % a partir de aquí drena/encharcado
    drenaje_tasa = 0.08             # fracción por hora sobre exceso
    evap_base = 0.03                # % por hora por grado sobre 0
    absorcion_planta = 0.05         # % por hora base

    for hora in range(dias * 24):
        dia = hora // 24
        hora_del_dia = hora % 24
        temp = temperatura_horaria(hora, temp_media=temp_media, amplitud=amplitud_termica)
        lluvia = lluvia_horaria(hora, rng)

        riego_min = float(np.clip(controlador(humedad, temp), 0.0, 30.0))
        riego_mm = riego_min * 0.5  # conversión simple para reporte

        # actualización de humedad
        humedad += riego_min * infiltracion_por_min
        humedad += lluvia * 1.2  # lluvia aporta humedad

        # evapotranspiración depende de temperatura (más con calor)
        evap = max(0.0, temp) * evap_base
        # ligera reducción de evap si ya está muy seco
        if humedad < 20:
            evap *= 0.5
        humedad -= evap
        humedad -= absorcion_planta

        # drenaje si supera umbral de encharcamiento
        if humedad > drenaje_umbral:
            humedad -= (humedad - drenaje_umbral) * drenaje_tasa

        humedad = float(np.clip(humedad, 0.0, capacidad_campo))

        pasos.append(
            PasoSimulacion(
                hora=hora,
                dia=dia,
                hora_del_dia=hora_del_dia,
                temperatura=round(temp, 2),
                humedad_suelo=round(humedad, 2),
                lluvia_mm=round(lluvia, 2),
                riego_min=round(riego_min, 2),
                riego_mm=round(riego_mm, 2),
            )
        )

    metricas = calcular_metricas(pasos)
    return ResultadoSimulacion(nombre=nombre, pasos=pasos, metricas=metricas)


def calcular_metricas(pasos: list[PasoSimulacion]) -> dict[str, float]:
    if not pasos:
        return {}
    humedades = np.array([p.humedad_suelo for p in pasos], dtype=float)
    temps = np.array([p.temperatura for p in pasos], dtype=float)
    riegos = np.array([p.riego_min for p in pasos], dtype=float)

    # Definición operativa documentada: "encharcado" = humedad >= 80%
    encharcado = humedades >= 80.0
    rango_mildiu = (temps >= 10.0) & (temps <= 17.0)
    horas_encharcado = int(np.sum(encharcado))
    horas_riesgo_mildiu = int(np.sum(encharcado & rango_mildiu))

    # también horas en rango de mildiu totales (contexto)
    horas_temp_mildiu = int(np.sum(rango_mildiu))

    return {
        "horas_totales": float(len(pasos)),
        "horas_encharcado": float(horas_encharcado),
        "horas_temp_10_17": float(horas_temp_mildiu),
        "horas_encharcado_y_temp_10_17": float(horas_riesgo_mildiu),
        "humedad_media": float(np.mean(humedades)),
        "humedad_min": float(np.min(humedades)),
        "humedad_max": float(np.max(humedades)),
        "riego_total_min": float(np.sum(riegos)),
        "riego_media_min": float(np.mean(riegos)),
        "horas_riego": float(np.sum(riegos > 0)),
    }


def comparar_controladores(
    dias: int = 7,
    humedad_inicial: float = 45.0,
    temp_media: float = 18.0,
    amplitud_termica: float = 8.0,
    semilla: int = 42,
) -> list[ResultadoSimulacion]:
    """Ejecuta el controlador difuso y el de referencia con el mismo escenario."""
    kwargs = dict(
        dias=dias,
        humedad_inicial=humedad_inicial,
        temp_media=temp_media,
        amplitud_termica=amplitud_termica,
        semilla=semilla,
    )
    difuso = simular("difuso", calcular_minutos_riego, **kwargs)
    referencia = simular("referencia_on_off", controlador_referencia, **kwargs)
    return [difuso, referencia]


def resumen_metricas(resultados: list[ResultadoSimulacion]) -> str:
    lineas = ["Comparación de controladores", "=" * 30, ""]
    claves = [
        ("horas_encharcado", "Horas con suelo encharcado (>=80%)"),
        ("horas_temp_10_17", "Horas con temperatura 10-17 C"),
        ("horas_encharcado_y_temp_10_17", "Horas encharcado y 10-17 C (riesgo mildiu)"),
        ("humedad_media", "Humedad media (%)"),
        ("humedad_min", "Humedad mínima (%)"),
        ("humedad_max", "Humedad máxima (%)"),
        ("riego_total_min", "Riego total (min)"),
        ("riego_media_min", "Riego medio por hora (min)"),
        ("horas_riego", "Horas con riego"),
    ]
    for r in resultados:
        lineas.append(f"[{r.nombre}]")
        for clave, etiqueta in claves:
            valor = r.metricas.get(clave, 0.0)
            if clave.startswith("horas") or clave == "horas_riego":
                lineas.append(f"  - {etiqueta}: {int(valor)}")
            else:
                lineas.append(f"  - {etiqueta}: {valor:.2f}")
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"
