"""Gráficas de la simulación.

Genera figuras comparando controladores y las guarda en ``resultados/``.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from asistente.simulacion import ResultadoSimulacion


def _asegurar_dir(ruta: Path) -> Path:
    ruta.mkdir(parents=True, exist_ok=True)
    return ruta


def graficar_simulacion(
    resultados: list[ResultadoSimulacion],
    directorio: str | Path = "resultados",
) -> list[Path]:
    """Genera gráficas y devuelve las rutas creadas."""
    dir_salida = _asegurar_dir(Path(directorio))
    rutas: list[Path] = []

    if not resultados:
        return rutas

    rutas.append(_graficar_humedad(resultados, dir_salida / "humedad.png"))
    rutas.append(_graficar_riego(resultados, dir_salida / "riego.png"))
    rutas.append(_graficar_comparacion_metricas(resultados, dir_salida / "comparacion_metricas.png"))
    return rutas


def _horas(resultado: ResultadoSimulacion):
    return [p.hora for p in resultado.pasos]


def _graficar_humedad(resultados: list[ResultadoSimulacion], ruta: Path) -> Path:
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for r in resultados:
        ax.plot(_horas(r), [p.humedad_suelo for p in r.pasos], label=r.nombre, linewidth=1.6)
    ax.axhline(80, color="tab:red", linestyle="--", linewidth=1, label="umbral encharcado (80%)")
    ax.axhline(35, color="tab:orange", linestyle=":", linewidth=1, label="umbral seco (35%)")
    ax.set_title("Evolución de la humedad del suelo")
    ax.set_xlabel("Hora")
    ax.set_ylabel("Humedad del suelo (%)")
    ax.set_ylim(0, 100)
    ax.legend(loc="best", fontsize=8)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(ruta, dpi=150)
    plt.close(fig)
    return ruta


def _graficar_riego(resultados: list[ResultadoSimulacion], ruta: Path) -> Path:
    fig, axes = plt.subplots(len(resultados), 1, figsize=(11, 3.2 * len(resultados)), sharex=True)
    if len(resultados) == 1:
        axes = [axes]
    for ax, r in zip(axes, resultados):
        ax.plot(_horas(r), [p.riego_min for p in r.pasos], label=r.nombre, color="tab:blue", linewidth=1.2)
        ax.set_ylabel("Riego (min)")
        ax.set_ylim(0, 32)
        ax.set_title(f"Minutos de riego: {r.nombre}")
        ax.grid(True, alpha=0.3)
    axes[-1].set_xlabel("Hora")
    fig.tight_layout()
    fig.savefig(ruta, dpi=150)
    plt.close(fig)
    return ruta


def _graficar_comparacion_metricas(resultados: list[ResultadoSimulacion], ruta: Path) -> Path:
    etiquetas = [
        ("horas_encharcado", "Horas\nencharcado"),
        ("horas_encharcado_y_temp_10_17", "Horas encharcado\n+ 10-17C"),
        ("horas_riego", "Horas\ncon riego"),
    ]
    nombres = [r.nombre for r in resultados]
    x = range(len(etiquetas))
    ancho = 0.35
    fig, ax = plt.subplots(figsize=(9, 4.5))

    for i, r in enumerate(resultados):
        valores = [r.metricas.get(k, 0.0) for k, _ in etiquetas]
        posiciones = [p + (i - (len(resultados) - 1) / 2) * ancho for p in x]
        barras = ax.bar(posiciones, valores, width=ancho, label=r.nombre)
        for barra, valor in zip(barras, valores):
            ax.text(barra.get_x() + barra.get_width() / 2, barra.get_height() + 0.5,
                    f"{int(valor)}", ha="center", va="bottom", fontsize=8)

    ax.set_xticks(list(x))
    ax.set_xticklabels([e for _, e in etiquetas])
    ax.set_ylabel("Horas")
    ax.set_title("Comparación de controladores")
    ax.legend()
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(ruta, dpi=150)
    plt.close(fig)
    return ruta
