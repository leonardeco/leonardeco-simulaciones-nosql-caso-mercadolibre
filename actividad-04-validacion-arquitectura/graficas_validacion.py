"""Genera las gráficas de la Actividad 4 a partir de resultados/resultados.json.

Ejecutar después de simulacion_validacion.py.
"""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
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
NAVY, AMBER, TEAL, GREY = "#14213D", "#E59500", "#1F8A70", "#CBD5E1"

r = json.load(open(SALIDA / "resultados.json", encoding="utf-8"))

# --- 1. Minutos de caída de escritura por año
names = list(r["disponibilidad"].keys())
down = [r["disponibilidad"][n]["downtime_escritura_min_anio"] for n in names]
fig, ax = plt.subplots(figsize=(7.2, 4.7), dpi=200)
colors = [GREY, GREY, AMBER, TEAL]
bars = ax.barh(names[::-1], down[::-1], color=colors[::-1], height=0.62)
ax.axvline(52.6, color=NAVY, ls="--", lw=1.4)
ax.text(60, -0.62, "Meta 99,99 % = 52,6 min/año", color=NAVY, fontsize=11, va="center")
ax.set_xscale("log")
for b, v in zip(bars, down[::-1]):
    ax.text(b.get_width() * 1.12, b.get_y() + b.get_height() / 2,
            f"{v:,.0f} min".replace(",", "."), va="center", fontsize=12,
            color="#0F172A", fontweight="semibold")
ax.set_xlim(5, max(down) * 3)
ax.set_ylim(-0.9, 3.5)
ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, p: f"{v:,.0f}".replace(",", ".")))
ax.set_xlabel("Minutos sin escrituras por año (escala logarítmica)")
ax.tick_params(axis="y", length=0)
fig.tight_layout()
fig.savefig(SALIDA / "disponibilidad.png", facecolor="white")

# --- 2. Utilización del primario vs. número de shards
PEAK, RR, CAP = 150_000, 0.85, 16 / 0.0015
sh = r["shards"]
util = {k: [min(PEAK * ((1 - RR) + RR / 3) / n * i / CAP, 2.2) for n, i in zip(sh, r["desbalance"][k])]
        for k in ("hashed", "categoria")}
fig, ax = plt.subplots(figsize=(7.2, 4.7), dpi=200)
ax.axhspan(1.0, 2.2, color="#FDE2E1", zorder=0)
ax.text(6.4, 2.05, "Saturado: la cola crece sin límite", color="#B42318", fontsize=11)
ax.axhline(0.7, color=NAVY, ls="--", lw=1.2)
ax.text(10.1, 0.73, "Holgura objetivo 70 %", color=NAVY, fontsize=11)
ax.plot(sh, util["categoria"], marker="o", color=AMBER, lw=2.4,
        label="Shard key por rango de categoría")
ax.plot(sh, util["hashed"], marker="o", color=TEAL, lw=2.4,
        label="Shard key compuesta con item_id hasheado")
ax.set_ylim(0, 2.2)
ax.set_xticks(sh)
ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
ax.set_xlabel("Número de shards (replica sets)")
ax.set_ylabel("Uso del nodo primario más cargado")
ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0.0, 0.0), fontsize=11)
fig.tight_layout()
fig.savefig(SALIDA / "uso_primario_por_shards.png", facecolor="white")

for n, u1, u2, l in zip(sh, util["hashed"], util["categoria"], r["latencia_p99"]["hashed"]):
    print(n, f"hashed {u1:.2f}", f"cat {u2:.2f}", l)
