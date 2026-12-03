"""
Simulación de apoyo para la Actividad 6 (plan de implementación del sharding).
Todos los parámetros son SUPUESTOS de modelado, no datos reales de Mercado Libre.

A. Planeación de capacidad a 24 meses: shards requeridos por rendimiento y por almacenamiento.
B. Rebalanceo al agregar shards: datos que se mueven con rangos hasheados (MongoDB)
   frente a una asignación ingenua hash % N.
"""
import json
import math
import numpy as np
from pathlib import Path

SALIDA = Path(__file__).resolve().parent / "resultados"
SALIDA.mkdir(exist_ok=True)

rng = np.random.default_rng(7)

# ------------------------------------------------------------------ A. Capacidad
MESES = 25                       # mes 0 = diciembre de 2026
PICO_OPS_0 = 150_000             # ops/s en el pico (igual que la Actividad 4)
CREC_TRAFICO = 0.025             # crecimiento mensual del tráfico pico
FACTOR_PRIMARIO = 0.15 + 0.85 / 3  # escrituras + lecturas repartidas en 3 miembros
CAP_NODO = 16 / 0.0015           # ops/s por nodo (16 hilos, 1,5 ms)
UTIL_OBJ = 0.70                  # uso máximo deseado del primario

DATOS_0_TB = 6.0                 # datos + índices comprimidos (catálogo, órdenes, reseñas)
CREC_DATOS = 0.04                # crecimiento mensual de datos
DISCO_TB = 4.0                   # disco por miembro
OCUP_MAX = 0.60                  # ocupación máxima por disco
ARCHIVO_DESDE = 6                # mes en que entra el archivado al data lake
FRACCION_ARCHIVABLE = 0.45       # parte de los datos con más de 18 meses (órdenes cerradas)
LEAD = 3                         # meses de anticipación para agregar shards

m = np.arange(MESES)
pico = PICO_OPS_0 * (1 + CREC_TRAFICO) ** m
req_rend = np.ceil(pico * FACTOR_PRIMARIO / (UTIL_OBJ * CAP_NODO)).astype(int)
datos = DATOS_0_TB * (1 + CREC_DATOS) ** m
datos_arch = datos.copy()
datos_arch[m >= ARCHIVO_DESDE] *= (1 - FRACCION_ARCHIVABLE)
req_alm = np.ceil(datos / (DISCO_TB * OCUP_MAX)).astype(int)
req_alm_arch = np.ceil(datos_arch / (DISCO_TB * OCUP_MAX)).astype(int)

# Plan: arrancar con 10 shards y agregar de a 2 con LEAD meses de anticipación
plan, actual = [], 10
for i in range(MESES):
    futuro = max(req_rend[min(i + LEAD, MESES - 1)], req_alm_arch[min(i + LEAD, MESES - 1)])
    while actual < futuro:
        actual += 2
    plan.append(actual)
plan = np.array(plan)
ampliaciones = [(int(i), int(plan[i])) for i in range(1, MESES) if plan[i] != plan[i - 1]]

print("Pico mes 0/24:", int(pico[0]), int(pico[-1]))
print("Shards por rendimiento mes 0/24:", req_rend[0], req_rend[-1])
print("Shards por almacenamiento (sin/con archivado) mes 24:", req_alm[-1], req_alm_arch[-1])
print("Datos mes 24 (sin/con archivado) TB:", round(datos[-1], 1), round(datos_arch[-1], 1))
print("Ampliaciones (mes, total shards):", ampliaciones)

# ------------------------------------------------------------------ B. Rebalanceo
DOCS = 2_000_000
CHUNKS_POR_SHARD = 24
h = rng.integers(0, 2**63, DOCS, dtype=np.int64)   # valor hasheado de item_id


def rangos_hasheados(n_ini, n_fin):
    """MongoDB: rangos contiguos del espacio hash (chunks). Al agregar shards,
    el balanceador mueve chunks completos desde los shards más cargados."""
    n_chunks = n_ini * CHUNKS_POR_SHARD
    limites = np.linspace(0, 2**63, n_chunks + 1)
    chunk = np.clip(np.searchsorted(limites, h, side="right") - 1, 0, n_chunks - 1)
    duenio = np.repeat(np.arange(n_ini), CHUNKS_POR_SHARD)        # chunk -> shard
    tam = np.bincount(chunk, minlength=n_chunks)
    carga = np.bincount(duenio, weights=tam, minlength=n_fin).astype(float)
    movidos = 0
    objetivo = DOCS / n_fin
    while True:
        orig = int(np.argmax(carga)); dest = int(np.argmin(carga))
        cand = np.where(duenio == orig)[0]
        c = cand[np.argmin(tam[cand])]
        if carga[orig] - carga[dest] <= tam[c] or carga[dest] >= objetivo:
            break
        duenio[c] = dest
        carga[orig] -= tam[c]; carga[dest] += tam[c]; movidos += tam[c]
    desbalance = carga.max() / carga.mean()
    return movidos / DOCS, desbalance


def modulo(n_ini, n_fin):
    return float(np.mean((h % n_ini) != (h % n_fin)))


escenarios = [(10, 12), (10, 14), (10, 16)]
reb = []
for a, b in escenarios:
    fr, des = rangos_hasheados(a, b)
    fm = modulo(a, b)
    ideal = 1 - a / b
    reb.append({"de": a, "a": b, "rangos": fr, "modulo": fm, "ideal": ideal, "desbalance": des})
    print(f"{a}->{b}: rangos={fr*100:.1f}%  ideal={ideal*100:.1f}%  módulo={fm*100:.1f}%  desbalance final={des:.3f}")

MIGRACION_MB_S = 100   # por migración concurrente
for r in reb:
    tb = r["rangos"] * datos_arch[0]
    concurrentes = r["a"] - r["de"]
    r["horas_rangos"] = tb * 1e6 / (MIGRACION_MB_S * concurrentes) / 3600
    r["horas_modulo"] = r["modulo"] * datos_arch[0] * 1e6 / (MIGRACION_MB_S * concurrentes) / 3600
    print(f"  tiempo estimado {r['de']}->{r['a']}: rangos {r['horas_rangos']:.1f} h, módulo {r['horas_modulo']:.1f} h")

json.dump({"meses": m.tolist(), "pico": pico.tolist(), "req_rend": req_rend.tolist(),
           "req_alm": req_alm.tolist(), "req_alm_arch": req_alm_arch.tolist(),
           "datos": datos.tolist(), "datos_arch": datos_arch.tolist(), "plan": plan.tolist(),
           "ampliaciones": ampliaciones, "rebalanceo": reb},
          open(SALIDA / "resultados.json", "w", encoding="utf-8"), indent=1)
