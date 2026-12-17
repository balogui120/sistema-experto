"""Punto de entrada único: diagnosticar, simular, validar, probar."""

from __future__ import annotations

import argparse
import unicodedata
from pathlib import Path

from asistente.explicacion import explicar_como, explicar_por_que, formatear_resultado
from asistente.motor import (
    Consulta,
    Salir,
    cargar_base,
    cargar_casos,
    ejecutar_caso,
    ejecutar_caso_atras,
)
from asistente.validador import formatear_hallazgos, validar_base

ESTRATEGIAS = ["prioridad", "especificidad"]


def sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


# ------------------------------------------------------------ diagnosticar

def preguntar_por_consola(base):
    """Devuelve la función que el motor usa para preguntar (aquí vive el teclado)."""

    def preguntar(hecho: str, consulta: Consulta) -> bool:
        while True:
            try:
                resp = sin_tildes(input(f"\n{base.preguntas[hecho]} (si/no/porque/como/salir) > ")).strip().lower()
            except EOFError:
                raise Salir
            if resp in ("si", "s"):
                return True
            if resp in ("no", "n"):
                return False
            if resp in ("porque", "por que", "?"):
                print(explicar_por_que(base, hecho, consulta))
            elif resp == "como":
                print(explicar_como(base, consulta.traza, consulta.hechos))
            elif resp in ("salir", "q"):
                raise Salir
            else:
                print("Responde si, no, porque, como o salir.")

    return preguntar


def cmd_diagnosticar(estrategia: str) -> int:
    base = cargar_base()
    print("Diagnóstico del huerto (lechuga). Responde si/no; también «porque», «como» o «salir».")
    consulta = Consulta(base, preguntar_por_consola(base), estrategia)
    resultado = consulta.diagnosticar()
    print("\n" + formatear_resultado(base, resultado))
    print(f"\nPreguntas hechas: {resultado.preguntas_hechas} de {len(base.preguntas)} posibles.")
    if resultado.traza:
        try:
            resp = sin_tildes(input("¿Quieres ver cómo se ha llegado a las conclusiones? (si/no) > ")).strip().lower()
        except EOFError:
            resp = "no"
        if resp in ("si", "s"):
            print("\n" + explicar_como(base, resultado.traza, resultado.hechos))
    return 0


# ------------------------------------------------------------------ probar

def cmd_probar(estrategia: str) -> int:
    """Pasa cada caso hacia delante Y hacia atrás: los dos deben cumplirlo."""
    base = cargar_base()
    casos = cargar_casos()
    fallos = []
    for caso in casos:
        cid, desc = caso.get("id", "?"), caso.get("descripcion", "")
        esperadas = set(caso.get("espera") or [])
        prohibidas = set(caso.get("no_espera") or [])
        problemas = []
        for sentido, ejecutar in (("adelante", ejecutar_caso), ("atrás", ejecutar_caso_atras)):
            res = ejecutar(base, caso, estrategia)
            ciertos = {h for h, v in res.hechos.items() if v}
            # hacia atrás solo se demuestra lo necesario para llegar a una acción, así que
            # los hechos intermedios que sobran (p. ej. trips_1_a_3...) no se le exigen
            exigidas = esperadas if sentido == "adelante" else esperadas & set(base.acciones)
            if exigidas - ciertos:
                problemas.append(f"{sentido}: faltan {', '.join(sorted(exigidas - ciertos))}")
            if prohibidas & ciertos:
                problemas.append(f"{sentido}: sobran {', '.join(sorted(prohibidas & ciertos))}")
        if problemas:
            fallos.append(cid)
            print(f"[FALLO] {cid}: {desc}")
            for p in problemas:
                print(f"    {p}")
        else:
            print(f"[OK]    {cid}: {desc}")
    print(f"\nResultado: {len(casos) - len(fallos)}/{len(casos)} casos correctos.")
    if fallos:
        print(f"Fallos: {', '.join(fallos)}")
    return 1 if fallos else 0


# ------------------------------------------------------------------ validar

def cmd_validar() -> int:
    hallazgos = validar_base(cargar_base())
    print(formatear_hallazgos(hallazgos))
    return 1 if any(h.tipo == "error" for h in hallazgos) else 0


# ------------------------------------------------------------------ simular

def cmd_simular(dias: int, humedad_inicial: float, salida: str) -> int:
    from asistente.graficas import graficar_simulacion   # matplotlib solo si hace falta
    from asistente.simulacion import comparar_controladores, resumen_metricas

    resultados = comparar_controladores(dias=dias, humedad_inicial=humedad_inicial)
    texto = resumen_metricas(resultados)
    print(texto)
    carpeta = Path(salida)
    rutas = graficar_simulacion(resultados, carpeta)
    (carpeta / "metricas.txt").write_text(texto, encoding="utf-8")
    for ruta in [carpeta / "metricas.txt", *rutas]:
        print(f"Guardado: {ruta}")
    return 0


# --------------------------------------------------------------------- main

def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cli.py", description="Sistema experto y control difuso: huerto (lechuga).")
    sub = parser.add_subparsers(dest="orden", required=True)

    for nombre, ayuda in (("diagnosticar", "Diagnóstico interactivo (encadenamiento hacia atrás)."),
                          ("probar", "Pasa los casos de casos.yaml (hacia delante y hacia atrás).")):
        p = sub.add_parser(nombre, help=ayuda)
        p.add_argument("--estrategia", choices=ESTRATEGIAS, default="prioridad",
                       help="Resolución de conflictos (por defecto: prioridad).")

    sub.add_parser("validar", help="Valida la base: ciclos, reglas muertas, incompatibles.")

    p = sub.add_parser("simular", help="Simula el riego y compara controladores.")
    p.add_argument("--dias", type=int, default=14, help="Días a simular (por defecto: 14).")
    p.add_argument("--humedad-inicial", type=float, default=50.0, help="Humedad inicial en %% (por defecto: 50).")
    p.add_argument("--salida", default="resultados", help="Carpeta de salida (por defecto: resultados).")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    if args.orden == "diagnosticar":
        return cmd_diagnosticar(args.estrategia)
    if args.orden == "probar":
        return cmd_probar(args.estrategia)
    if args.orden == "validar":
        return cmd_validar()
    return cmd_simular(args.dias, args.humedad_inicial, args.salida)


if __name__ == "__main__":
    raise SystemExit(main())
