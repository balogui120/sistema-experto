"""Gráficas de la simulación: humedad del suelo y minutos de riego por día."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")           # sin ventana: solo guarda archivos
import matplotlib.pyplot as plt  # noqa: E402

from asistente.simulacion import ENCHARCADO, SECO, ResultadoSimulacion


def graficar_simulacion(resultados: list[ResultadoSimulacion], directorio: str | Path) -> list[Path]:
    carpeta = Path(directorio)
    carpeta.mkdir(parents=True, exist_ok=True)
    return [
        _humedad(resultados, carpeta / "humedad.png"),
        _riego(resultados, carpeta / "riego.png"),
    ]


def _humedad(resultados: list[ResultadoSimulacion], ruta: Path) -> Path:
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for r in resultados:
        ax.plot(r.humedad, label=r.nombre, linewidth=1.6)
    ax.axhline(ENCHARCADO, color="tab:red", linestyle="--", linewidth=1, label=f"encharcado ({ENCHARCADO:.0f}%)")
    ax.axhline(SECO, color="tab:orange", linestyle=":", linewidth=1, label=f"seco ({SECO:.0f}%)")
    ax.set(title="Humedad del suelo", xlabel="Hora", ylabel="Humedad (%)", ylim=(0, 100))
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(ruta, dpi=150)
    plt.close(fig)
    return ruta


def _riego(resultados: list[ResultadoSimulacion], ruta: Path) -> Path:
    dias = len(resultados[0].riego) // 24
    ancho = 0.8 / len(resultados)
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for i, r in enumerate(resultados):
        por_dia = [sum(r.riego[d * 24:(d + 1) * 24]) for d in range(dias)]
        ax.bar([d + i * ancho for d in range(dias)], por_dia, width=ancho, label=r.nombre)
    ax.set(title="Minutos de riego por día", xlabel="Día", ylabel="Minutos")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(ruta, dpi=150)
    plt.close(fig)
    return ruta
