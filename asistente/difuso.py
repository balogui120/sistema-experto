"""Controlador difuso para los minutos de riego.

Implementa fuzzificación, inferencia Mamdani y desfuzzificación por centroide.
Las variables/etiquetas/rangos siguen la propuesta del README; las funciones de
pertenencia son decisiones de modelado documentadas en el README.
"""

from __future__ import annotations

from dataclasses import dataclass


def _recortar(x: float, minimo: float, maximo: float) -> float:
    return max(minimo, min(maximo, x))


def trapecio(x: float, a: float, b: float, c: float, d: float) -> float:
    """Función de pertenencia trapezoidal (a<=b<=c<=d)."""
    if x <= a or x >= d:
        return 0.0
    if b <= x <= c:
        return 1.0
    if a < x < b:
        return (x - a) / (b - a) if b != a else 1.0
    # c < x < d
    return (d - x) / (d - c) if d != c else 1.0


def triangular(x: float, a: float, b: float, c: float) -> float:
    """Función de pertenencia triangular (a<=b<=c)."""
    if x <= a or x >= c:
        return 0.0
    if x == b:
        return 1.0
    if x < b:
        return (x - a) / (b - a) if b != a else 1.0
    return (c - x) / (c - b) if c != b else 1.0


@dataclass
class ResultadoDifuso:
    humedad: float
    temperatura: float
    minutos: float
    pertenencias_humedad: dict[str, float]
    pertenencias_temperatura: dict[str, float]
    activaciones: dict[str, float]


# Universos
HUMEDAD_MIN, HUMEDAD_MAX = 0.0, 100.0
TEMP_MIN, TEMP_MAX = 0.0, 40.0
RIEGO_MIN, RIEGO_MAX = 0.0, 30.0


def fuzzificar_humedad(humedad: float) -> dict[str, float]:
    h = _recortar(float(humedad), HUMEDAD_MIN, HUMEDAD_MAX)
    return {
        "seca": trapecio(h, -1, 0, 20, 40),
        "humeda": triangular(h, 25, 50, 75),
        "encharcada": trapecio(h, 60, 80, 100, 101),
    }


def fuzzificar_temperatura(temperatura: float) -> dict[str, float]:
    t = _recortar(float(temperatura), TEMP_MIN, TEMP_MAX)
    return {
        "fria": trapecio(t, -1, 0, 8, 15),
        "templada": triangular(t, 10, 20, 28),
        "calurosa": trapecio(t, 24, 32, 40, 41),
    }


# Salida: conjuntos difusos para tiempo de riego (minutos)
def pertenencia_salida(etiqueta: str, x: float) -> float:
    if etiqueta == "nada":
        # Singleton en 0: "nada" debe desborrosificar a 0 min. Un trapecio con
        # soporte a la derecha desplazaba el centroide y provocaba riego espurio.
        return 1.0 if x == 0.0 else 0.0
    if etiqueta == "poco":
        return triangular(x, 2, 7, 12)
    if etiqueta == "medio":
        return triangular(x, 8, 15, 22)
    if etiqueta == "mucho":
        return trapecio(x, 18, 24, 30, 31)
    raise ValueError(f"Etiqueta de salida desconocida: {etiqueta}")


# Reglas difusas (Mamdani): (humedad, temperatura) -> etiqueta de riego
# Decisión de modelado: si el suelo ya está húmedo/encharcado no se riega;
# con suelo seco se riega más cuanto más calor hace.
REGLAS_DIFUSAS: list[tuple[str, str, str]] = [
    ("seca", "fria", "poco"),
    ("seca", "templada", "medio"),
    ("seca", "calurosa", "mucho"),
    ("humeda", "fria", "nada"),
    ("humeda", "templada", "nada"),
    ("humeda", "calurosa", "poco"),
    ("encharcada", "fria", "nada"),
    ("encharcada", "templada", "nada"),
    ("encharcada", "calurosa", "nada"),
]


def inferir(humedad: float, temperatura: float) -> ResultadoDifuso:
    ph = fuzzificar_humedad(humedad)
    pt = fuzzificar_temperatura(temperatura)

    # activación por regla (min) y agregación por salida (max)
    activaciones: dict[str, float] = {"nada": 0.0, "poco": 0.0, "medio": 0.0, "mucho": 0.0}
    for et_h, et_t, et_r in REGLAS_DIFUSAS:
        grado = min(ph[et_h], pt[et_t])
        if grado > activaciones[et_r]:
            activaciones[et_r] = grado

    minutos = desfuzzificar_centroide(activaciones)
    return ResultadoDifuso(
        humedad=float(_recortar(humedad, HUMEDAD_MIN, HUMEDAD_MAX)),
        temperatura=float(_recortar(temperatura, TEMP_MIN, TEMP_MAX)),
        minutos=minutos,
        pertenencias_humedad=ph,
        pertenencias_temperatura=pt,
        activaciones=activaciones,
    )


def desfuzzificar_centroide(activaciones: dict[str, float], paso: float = 0.1) -> float:
    """Centroide discreto sobre 0-30 min."""
    if all(v <= 0.0 for v in activaciones.values()):
        return 0.0
    num = 0.0
    den = 0.0
    x = RIEGO_MIN
    # incluir extremo superior
    while x <= RIEGO_MAX + 1e-9:
        mu = 0.0
        for etiqueta, activacion in activaciones.items():
            if activacion <= 0.0:
                continue
            mu = max(mu, min(activacion, pertenencia_salida(etiqueta, x)))
        num += x * mu
        den += mu
        x += paso
    if den == 0.0:
        return 0.0
    return num / den


def calcular_minutos_riego(humedad_suelo: float, temperatura_aire: float) -> float:
    """Función de conveniencia pedida por la práctica."""
    return inferir(humedad_suelo, temperatura_aire).minutos
