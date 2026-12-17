"""Motor de inferencia del sistema experto.

Dos encadenamientos sobre la misma base de reglas:

- HACIA DELANTE (``encadenar_adelante``): parte de los hechos conocidos y
  dispara reglas hasta que no queda ninguna. Lo usa la orden ``probar``.
- HACIA ATRÁS (``Consulta``): parte de una meta (una acción) y baja a sus
  premisas; solo pregunta al usuario lo que necesita para demostrarla. Lo usa
  la orden ``diagnosticar``.

El motor no sabe nada del huerto: síntomas, umbrales y diagnósticos viven en
``conocimiento/reglas.yaml``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import yaml

CARPETA = Path(__file__).resolve().parent.parent / "conocimiento"
RUTA_BASE = CARPETA / "reglas.yaml"
RUTA_CASOS = CARPETA / "casos.yaml"


# ---------------------------------------------------------------- datos

@dataclass
class Regla:
    id: str
    si: list[str]          # premisas (todas deben cumplirse)
    entonces: str          # conclusión
    prioridad: int


@dataclass
class BaseConocimiento:
    preguntas: dict[str, str]        # hecho primitivo -> texto de la pregunta
    incompatibles: list[list[str]]   # pares de hechos que no pueden ser ciertos a la vez
    acciones: dict[str, str]         # conclusión final -> texto de la medida
    reglas: list[Regla]


@dataclass
class Disparo:
    """Una regla que se ha disparado (queda en la traza para explicar el «cómo»)."""
    regla: Regla


@dataclass
class Resultado:
    hechos: dict[str, bool]
    traza: list[Disparo]
    conflicto: str | None = None
    preguntas_hechas: int = 0


class Salir(Exception):
    """El usuario ha escrito «salir» durante el diagnóstico."""


def cargar_base(ruta: str | Path | None = None) -> BaseConocimiento:
    with open(ruta or RUTA_BASE, encoding="utf-8") as f:
        datos = yaml.safe_load(f) or {}
    reglas = [
        Regla(str(r["id"]), list(r["si"]), str(r["entonces"]), int(r.get("prioridad", 0)))
        for r in datos.get("reglas", [])
    ]
    return BaseConocimiento(
        preguntas=dict(datos.get("preguntas", {})),
        incompatibles=[list(p) for p in datos.get("incompatibles", [])],
        acciones=dict(datos.get("acciones", {})),
        reglas=reglas,
    )


def cargar_casos(ruta: str | Path | None = None) -> list[dict[str, Any]]:
    with open(ruta or RUTA_CASOS, encoding="utf-8") as f:
        return list((yaml.safe_load(f) or {}).get("casos", []))


def texto_hecho(base: BaseConocimiento, hecho: str) -> str:
    return base.acciones.get(hecho) or base.preguntas.get(hecho) or hecho


def a_booleano(valor: Any) -> bool:
    """«si»/«sí»/true -> True; cualquier otra cosa -> False."""
    if isinstance(valor, bool):
        return valor
    return str(valor).strip().lower() in ("si", "sí", "s", "true", "1")


# ------------------------------------------------- estrategias e incompatibles

def clave(regla: Regla, estrategia: str) -> tuple:
    """Orden de preferencia entre reglas (menor = antes).

    - prioridad: primero la de mayor ``prioridad``; empata la más específica.
    - especificidad: primero la de más premisas; empata la de mayor prioridad.
    """
    if estrategia == "especificidad":
        return (-len(regla.si), -regla.prioridad, regla.id)
    return (-regla.prioridad, -len(regla.si), regla.id)


def establecer(base: BaseConocimiento, hechos: dict[str, bool], hecho: str, valor: bool) -> str | None:
    """Anota un hecho. Si es cierto, sus incompatibles desconocidos pasan a falsos.

    Devuelve un texto de error si contradice un incompatible ya cierto.
    """
    if valor:
        for par in base.incompatibles:
            if hecho in par:
                for otro in par:
                    if otro != hecho and hechos.get(otro) is True:
                        return f"'{hecho}' es incompatible con '{otro}'"
        for par in base.incompatibles:
            if hecho in par:
                for otro in par:
                    if otro != hecho:
                        hechos.setdefault(otro, False)
    hechos[hecho] = valor
    return None


# ------------------------------------------------------ hacia delante

def encadenar_adelante(
    base: BaseConocimiento,
    respuestas: dict[str, bool] | None = None,
    estrategia: str = "prioridad",
) -> Resultado:
    """Dispara reglas hasta saturar. Lo que no está en ``respuestas`` es falso."""
    hechos: dict[str, bool] = {}
    traza: list[Disparo] = []
    conflicto: str | None = None
    disparadas: set[str] = set()

    for hecho, valor in (respuestas or {}).items():
        error = establecer(base, hechos, hecho, valor)
        conflicto = conflicto or error

    while True:
        # conjunto conflicto: reglas con todas las premisas ciertas y aún útiles
        aplicables = [
            r for r in base.reglas
            if r.id not in disparadas
            and hechos.get(r.entonces) is not True
            and all(hechos.get(p) is True for p in r.si)
        ]
        if not aplicables:
            break
        regla = min(aplicables, key=lambda r: clave(r, estrategia))  # resolución del conflicto
        disparadas.add(regla.id)
        error = establecer(base, hechos, regla.entonces, True)
        if error:
            conflicto = conflicto or f"Regla {regla.id}: {error}"
            continue
        traza.append(Disparo(regla))
    return Resultado(hechos, traza, conflicto)


# ------------------------------------------------------- hacia atrás

class Consulta:
    """Diagnóstico dirigido por metas.

    ``preguntar(hecho, consulta)`` es una función que le da el CLI y devuelve
    True/False; el motor no sabe de pantallas ni de teclado.
    """

    def __init__(
        self,
        base: BaseConocimiento,
        preguntar: Callable[[str, "Consulta"], bool],
        estrategia: str = "prioridad",
    ):
        self.base = base
        self.preguntar = preguntar
        self.estrategia = estrategia
        self.hechos: dict[str, bool] = {}
        self.traza: list[Disparo] = []
        self.pila: list[Regla] = []      # reglas que se están intentando demostrar (para el «por qué»)
        self.preguntas_hechas = 0
        self.conflicto: str | None = None

    def reglas_de(self, hecho: str) -> list[Regla]:
        reglas = [r for r in self.base.reglas if r.entonces == hecho]
        return sorted(reglas, key=lambda r: clave(r, self.estrategia))

    def demostrar(self, hecho: str) -> bool:
        """¿Es cierto ``hecho``? Primero por reglas; si no, preguntando."""
        if hecho in self.hechos:                       # ya sabido: no se vuelve a preguntar
            return self.hechos[hecho]

        for regla in self.reglas_de(hecho):
            self.pila.append(regla)
            # all() para en cuanto una premisa falla: no se pregunta el resto
            demostrada = all(self.demostrar(p) for p in regla.si)
            self.pila.pop()
            if demostrada:
                self.traza.append(Disparo(regla))
                self._anotar(hecho, True)
                return True

        if hecho in self.base.preguntas and hecho not in self.hechos:
            self.preguntas_hechas += 1
            self._anotar(hecho, self.preguntar(hecho, self))
        else:
            self.hechos.setdefault(hecho, False)
        return self.hechos[hecho]

    def _anotar(self, hecho: str, valor: bool) -> None:
        error = establecer(self.base, self.hechos, hecho, valor)
        if error:
            self.conflicto = self.conflicto or error
            self.hechos[hecho] = False

    def diagnosticar(self) -> Resultado:
        """Intenta demostrar cada acción posible, empezando por la más prioritaria."""
        def mejor_regla(accion: str):
            reglas = self.reglas_de(accion)
            return clave(reglas[0], self.estrategia) if reglas else (0, 0, accion)

        metas = sorted(self.base.acciones, key=mejor_regla)
        try:
            for meta in metas:
                self.demostrar(meta)
        except Salir:
            pass
        return Resultado(self.hechos, self.traza, self.conflicto, self.preguntas_hechas)


# --------------------------------------------------------- casos de prueba

def ejecutar_caso(base: BaseConocimiento, caso: dict[str, Any], estrategia: str = "prioridad") -> Resultado:
    """Caso de prueba hacia delante (lo no indicado es «no»)."""
    respuestas = {h: a_booleano(v) for h, v in (caso.get("respuestas") or {}).items()}
    return encadenar_adelante(base, respuestas, estrategia)


def ejecutar_caso_atras(base: BaseConocimiento, caso: dict[str, Any], estrategia: str = "prioridad") -> Resultado:
    """Mismo caso, pero hacia atrás: las preguntas se contestan con ``respuestas``."""
    respuestas = {h: a_booleano(v) for h, v in (caso.get("respuestas") or {}).items()}
    consulta = Consulta(base, lambda hecho, _c: respuestas.get(hecho, False), estrategia)
    return consulta.diagnosticar()
