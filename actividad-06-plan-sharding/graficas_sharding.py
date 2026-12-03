"""Genera las gráficas de la Actividad 6 a partir de resultados/resultados.json.

Ejecutar después de simulacion_sharding.py.
"""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager as fm
from pathlib import Path

SALIDA = Path(__file__).resolve().parent / "resultados"
SALIDA.mkdir(exist_ok=True)

# Usa la fuente Inter si está instalada; si no, la fuente por defecto de matplotlib
_inter = [f for f in fm.findSystemFonts() if "Inter" in Path(f).name]
for f in _inter:
    fm.fontManager.addfont(f)
if _inter:
    plt.rcParams["font.family"] = "Inter"
plt.rcParams.update({"font.size": 13,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#9AA3B2", "axes.labelcolor": "#334155",
                     "xtick.color": "#475569", "ytick.color": "#475569"})
NAVY, AMBER, TEAL, GREY, RED = "#14213D", "#E59500", "#1F8A70", "#94A3B8", "#B42318"
r = json.load(open(SALIDA / "resultados.json", encoding="utf-8"))

# --- 1. Plan de capacidad
m = r["meses"]
fig, ax = plt.subplots(figsize=(8.2, 5.2), dpi=200)
ax.step(m, r["plan"], where="post", color=NAVY, lw=2.8, label="Shards planificados")
ax.plot(m, r["req_rend"], color=TEAL, lw=2.2, marker="o", ms=4, label="Requeridos por rendimiento (uso ≤ 70 %)")
ax.plot(m, r["req_alm"], color=GREY, lw=1.8, ls="--", label="Requeridos por almacenamiento, sin archivar")
ax.plot(m, r["req_alm_arch"], color=AMBER, lw=2.2, label="Requeridos por almacenamiento, con archivado")
for mi, tot in r["ampliaciones"]:
    ax.annotate(f"+2 → {tot}", (mi, tot), xytext=(mi + 0.3, tot + 0.5), fontsize=11, color=NAVY, fontweight="semibold")
for bf in (11, 23):
    ax.axvspan(bf - 0.5, bf + 0.5, color="#FDE2E1", zorder=0)
ax.text(11, 0.6, "Pico\nanual", ha="center", fontsize=10, color=RED)
ax.text(23, 0.6, "Pico\nanual", ha="center", fontsize=10, color=RED)
ax.set_xticks(m[::2]); ax.set_xlabel("Meses desde la puesta en producción")
ax.set_ylim(0, 18); ax.set_xlim(-0.5, 24.5)
ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(2))
ax.set_ylabel("Número de shards")
ax.legend(frameon=False, fontsize=10.5, loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=2)
fig.tight_layout(); fig.savefig(SALIDA / "plan_capacidad.png", facecolor="white")

# --- 2. Datos movidos al agregar shards
reb = r["rebalanceo"]
lbl = [f"{x['de']} → {x['a']} shards" for x in reb]
x = np.arange(len(reb)); w = 0.36
fig, ax = plt.subplots(figsize=(8.2, 5.2), dpi=200)
b1 = ax.bar(x - w / 2, [e["rangos"] for e in reb], w, color=TEAL, label="Rangos sobre el hash (balanceador de MongoDB)")
b2 = ax.bar(x + w / 2, [e["modulo"] for e in reb], w, color=GREY, label="Asignación ingenua: hash % N")
for bars in (b1, b2):
    for b in bars:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.03, f"{b.get_height()*100:.0f} %".replace(".", ","),
                ha="center", fontsize=12, fontweight="semibold", color="#0F172A")
for i, e in enumerate(reb):
    ax.plot([i - w, i], [e["ideal"], e["ideal"]], color=NAVY, ls=":", lw=1.6)
ax.plot([], [], color=NAVY, ls=":", lw=1.6, label="Mínimo teórico (1 − N inicial / N final)")
ax.set_xticks(x); ax.set_xticklabels(lbl)
ax.set_ylim(0, 1.0)
ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
ax.set_ylabel("Datos que cambian de shard")
ax.legend(frameon=False, fontsize=10.5, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
fig.tight_layout(); fig.savefig(SALIDA / "rebalanceo.png", facecolor="white")
