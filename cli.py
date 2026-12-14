"""Punto de entrada único del proyecto.

Órdenes:
- diagnosticar: ejecutar el sistema experto.
- simular: ejecutar la simulación del controlador difuso.
- validar: revisar la base de conocimiento.
- probar: pasar los casos de ``conocimiento/casos.yaml``.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from asistente.explicacion import explicar_como, formatear_resultado
from asistente.motor import (
    cargar_base,
    cargar_casos,
    diagnosticar_interactivo,
    ejecutar_caso,
)
from asistente.validador import formatear_hallazgos, validar_base


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="Sistema experto y control difuso para el huerto (lechuga).",
    )
    subparsers = parser.add_subparsers(dest="orden", required=True)

    p_diag = subparsers.add_parser(
        "diagnosticar",
        help="Ejecuta el sistema experto sobre un caso.",
    )
    p_diag.add_argument(
        "--estrategia",
        choices=["prioridad", "especificidad"],
        default="prioridad",
        help="Estrategia de resolución de conflictos (por defecto: prioridad).",
    )

    p_sim = subparsers.add_parser(
        "simular",
        help="Ejecuta la simulación y la comparación de controladores.",
    )
    p_sim.add_argument("--dias", type=int, default=7, help="Días a simular (por defecto: 7).")
    p_sim.add_argument(
        "--humedad-inicial",
        type=float,
        default=45.0,
        help="Humedad inicial del suelo en %% (por defecto: 45).",
    )
    p_sim.add_argument(
        "--salida",
        default="resultados",
        help="Directorio donde guardar gráficas y métricas (por defecto: resultados).",
    )

    subparsers.add_parser(
        "validar",
        help="Valida reglas, ciclos e incompatibilidades.",
    )
    p_probar = subparsers.add_parser(
        "probar",
        help="Ejecuta todos los casos de conocimiento/casos.yaml.",
    )
    p_probar.add_argument(
        "--estrategia",
        choices=["prioridad", "especificidad"],
        default="prioridad",
        help="Estrategia de resolución de conflictos (por defecto: prioridad).",
    )

    return parser


def cmd_validar() -> int:
    base = cargar_base()
    hallazgos = validar_base(base)
    print(formatear_hallazgos(hallazgos))
    errores = [h for h in hallazgos if h.tipo == "error"]
    return 1 if errores else 0


def cmd_probar(estrategia: str = "prioridad") -> int:
    base = cargar_base()
    casos = cargar_casos()
    total = 0
    ok = 0
    fallos: list[str] = []

    for caso in casos:
        total += 1
        cid = caso.get("id", f"caso_{total}")
        descripcion = caso.get("descripcion", "")
        resultado = ejecutar_caso(base, caso, estrategia=estrategia)
        hechos = {h for h, v in resultado.hechos.items() if v is True}

        esperados = set(caso.get("espera", []) or [])
        no_esperados = set(caso.get("no_espera", []) or [])

        faltan = sorted(esperados - hechos)
        sobran = sorted(no_esperados & hechos)

        if not faltan and not sobran:
            ok += 1
            print(f"[OK]   {cid}: {descripcion}")
        else:
            print(f"[FALLO] {cid}: {descripcion}")
            if faltan:
                print(f"  faltan: {', '.join(faltan)}")
            if sobran:
                print(f"  sobran: {', '.join(sobran)}")
            fallos.append(cid)

    print("")
    print(f"Resultado: {ok}/{total} casos correctos.")
    if fallos:
        print(f"Fallos: {', '.join(fallos)}")
        return 1
    return 0


def cmd_diagnosticar(estrategia: str = "prioridad") -> int:
    base = cargar_base()
    print("Diagnóstico del huerto (lechuga). Responde si/no. Comandos: porque, como, salir.")
    print(f"Estrategia: {estrategia}")
    resultado = diagnosticar_interactivo(base, estrategia=estrategia, entrada=input, salida=print)
    print("")
    print(formatear_resultado(base, resultado, mostrar_como=False))

    # ofrecer explicación detallada
    if resultado.traza:
        try:
            resp = input("\n¿Quieres ver cómo se llegó a las conclusiones? (si/no) > ").strip().lower()
        except EOFError:
            resp = "no"
        if resp in ("si", "sí", "s", "y", "yes"):
            print("")
            print(explicar_como(base, resultado.traza, resultado.hechos))
    return 0


def cmd_simular(dias: int = 7, humedad_inicial: float = 45.0, salida: str = "resultados") -> int:
    from asistente.difuso import calcular_minutos_riego
    from asistente.graficas import graficar_simulacion
    from asistente.simulacion import comparar_controladores, resumen_metricas

    resultados = comparar_controladores(dias=dias, humedad_inicial=humedad_inicial)
    texto = resumen_metricas(resultados)
    print(texto)

    dir_salida = Path(salida)
    dir_salida.mkdir(parents=True, exist_ok=True)
    rutas = graficar_simulacion(resultados, dir_salida)

    metricas_path = dir_salida / "metricas.txt"
    metricas_path.write_text(texto, encoding="utf-8")

    print(f"Métricas guardadas en: {metricas_path}")
    for ruta in rutas:
        print(f"Gráfica guardada en: {ruta}")

    # mostrar también un ejemplo de salida del controlador difuso
    ejemplo = calcular_minutos_riego(humedad_inicial, 18.0)
    print(f"Ejemplo difuso (humedad={humedad_inicial}%, temp=18C): {ejemplo:.2f} min")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = construir_parser()
    args = parser.parse_args(argv)

    if args.orden == "validar":
        return cmd_validar()
    if args.orden == "probar":
        return cmd_probar(estrategia=args.estrategia)
    if args.orden == "diagnosticar":
        return cmd_diagnosticar(estrategia=args.estrategia)
    if args.orden == "simular":
        return cmd_simular(dias=args.dias, humedad_inicial=args.humedad_inicial, salida=args.salida)

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
