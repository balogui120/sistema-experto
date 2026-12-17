"""Validador de la base de conocimiento.

Detecta: ids duplicados, premisas sin origen, ciclos, hechos incompatibles
mal definidos y reglas muertas (que no se pueden disparar nunca).
Solo mira la estructura del YAML, no el tema.
"""

from __future__ import annotations

from dataclasses import dataclass

from asistente.motor import BaseConocimiento, cargar_base


@dataclass
class Hallazgo:
    tipo: str      # "error" | "aviso"
    mensaje: str


def _choca(base: BaseConocimiento, hechos: list[str]) -> bool:
    """¿Hay dos hechos de la lista que sean incompatibles entre sí?"""
    return any(a in hechos and b in hechos for a, b in base.incompatibles)


def detectar_ciclos(base: BaseConocimiento) -> list[list[str]]:
    """Ciclos en el grafo premisa -> conclusión (búsqueda en profundidad)."""
    grafo: dict[str, set[str]] = {}
    for r in base.reglas:
        for p in r.si:
            grafo.setdefault(p, set()).add(r.entonces)
    ciclos: list[list[str]] = []

    def visitar(nodo: str, camino: list[str]) -> None:
        if nodo in camino:
            ciclos.append(camino[camino.index(nodo):] + [nodo])
            return
        for vecino in grafo.get(nodo, ()):
            visitar(vecino, camino + [nodo])

    for nodo in list(grafo):
        visitar(nodo, [])
    unicos = {tuple(sorted(set(c))): c for c in ciclos}   # un ciclo por cada conjunto de nodos
    return list(unicos.values())


def reglas_muertas(base: BaseConocimiento) -> list[str]:
    """Reglas que nunca se disparan.

    Se calcula qué hechos pueden llegar a ser ciertos: las preguntas, más la
    conclusión de toda regla cuyas premisas ya sean alcanzables y no choquen.
    Lo que no entra en ese cálculo es una regla muerta.
    """
    alcanzables = set(base.preguntas)
    disparables: set[str] = set()
    cambio = True
    while cambio:
        cambio = False
        for r in base.reglas:
            if r.id not in disparables and all(p in alcanzables for p in r.si) and not _choca(base, r.si):
                disparables.add(r.id)
                alcanzables.add(r.entonces)
                cambio = True
    return [r.id for r in base.reglas if r.id not in disparables]


def validar_base(base: BaseConocimiento | None = None) -> list[Hallazgo]:
    base = base or cargar_base()
    h: list[Hallazgo] = []
    error = lambda m: h.append(Hallazgo("error", m))
    aviso = lambda m: h.append(Hallazgo("aviso", m))

    ids = [r.id for r in base.reglas]
    for i in sorted({i for i in ids if ids.count(i) > 1}):
        error(f"Id de regla duplicado: {i}")

    concluidos = {r.entonces for r in base.reglas}
    usados = {p for r in base.reglas for p in r.si}

    for r in base.reglas:
        for p in r.si:
            if p not in base.preguntas and p not in concluidos:
                error(f"Premisa huérfana en {r.id}: '{p}' no tiene pregunta ni regla que la concluya")

    for ciclo in detectar_ciclos(base):
        error("Ciclo: " + " -> ".join(ciclo))

    for par in base.incompatibles:
        if len(par) != 2 or par[0] == par[1]:
            error(f"Par incompatible mal formado: {par}")
            continue
        for hecho in par:
            if hecho not in base.preguntas and hecho not in concluidos:
                error(f"Incompatible desconocido en la base: '{hecho}'")

    for r in base.reglas:
        if _choca(base, r.si):
            error(f"Regla {r.id}: sus premisas son incompatibles entre sí")
        if any(r.entonces in par and otro in r.si for par in base.incompatibles for otro in par if otro != r.entonces):
            error(f"Regla {r.id}: la conclusión es incompatible con una de sus premisas")

    for rid in reglas_muertas(base):
        error(f"Regla muerta (nunca se dispara): {rid}")

    for c in sorted(concluidos - usados - set(base.acciones)):
        aviso(f"'{c}' es una conclusión final sin texto en 'acciones'")
    for a in sorted(set(base.acciones) - concluidos):
        aviso(f"Acción declarada que ninguna regla concluye: {a}")
    for p in sorted(set(base.preguntas) - usados):
        aviso(f"Pregunta que ninguna regla usa: {p}")
    return h


def formatear_hallazgos(hallazgos: list[Hallazgo]) -> str:
    if not hallazgos:
        return "Base de conocimiento válida: no se encontraron problemas."
    errores = sum(1 for x in hallazgos if x.tipo == "error")
    lineas = [f"Hallazgos: {errores} error(es), {len(hallazgos) - errores} aviso(s)"]
    lineas += [f"- [{x.tipo.upper()}] {x.mensaje}" for x in hallazgos]
    return "\n".join(lineas)
