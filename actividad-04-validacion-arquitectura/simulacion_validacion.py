"""
Simulación de validación de la arquitectura NoSQL propuesta (Actividad 4).
Todos los parámetros son SUPUESTOS de modelado (no datos reales de Mercado Libre).

1. Disponibilidad (Monte Carlo, 1 año, resolución 1 min, 200 réplicas)
2. Latencia p99 bajo pico de Black Friday vs. número de shards (M/M/c muestreado)
3. Balance de carga según la shard key (Zipf sobre categorías)
"""
import json
import math
import numpy as np
from pathlib import Path

SALIDA = Path(__file__).resolve().parent / "resultados"
SALIDA.mkdir(exist_ok=True)

rng = np.random.default_rng(42)
MIN_YEAR = 365 * 24 * 60

# ---------------------------------------------------------------- 1. Disponibilidad
MTBF_NODE_H, MTTR_NODE_H = 720, 4          # fallo de nodo: ~1/mes, 4 h de reparación
MTBF_ZONE_H, MTTR_ZONE_H = 4380, 2         # caída de zona: ~2/año, 2 h
ELECTION_S = 12                            # elección de nuevo primario (s)
RUNS = 200


def updown(mtbf_h, mttr_h):
    """Vector booleano (True = arriba) de 1 año a resolución de minuto."""
    up = np.ones(MIN_YEAR, dtype=bool)
    t = 0.0
    fails = 0
    while True:
        t += rng.exponential(mtbf_h * 60)
        if t >= MIN_YEAR:
            break
        d = rng.exponential(mttr_h * 60)
        up[int(t):int(min(t + d, MIN_YEAR))] = False
        fails += 1
        t += d
    return up, fails


def simulate(n_nodes, zones):
    """zones: lista con la zona de cada nodo (None = sin fallos zonales)."""
    w_av, r_av = [], []
    for _ in range(RUNS):
        states, fails = [], 0
        zone_up = {}
        if zones is not None:
            for z in sorted(set(zones)):
                zone_up[z], _ = updown(MTBF_ZONE_H, MTTR_ZONE_H)
        for i in range(n_nodes):
            s, f = updown(MTBF_NODE_H, MTTR_NODE_H)
            if zones is not None:
                s = s & zone_up[zones[i]]
            states.append(s)
            fails += f
        up_count = np.sum(states, axis=0)
        majority = n_nodes // 2 + 1
        writes_ok = up_count >= majority
        reads_ok = up_count >= 1
        # penalización por elecciones: ~1/n de los fallos afectan al primario
        election_min = (fails / max(n_nodes, 1)) * ELECTION_S / 60 if n_nodes > 1 else 0
        w = (writes_ok.sum() - election_min) / MIN_YEAR
        w_av.append(w)
        r_av.append(reads_ok.mean())
    return float(np.mean(w_av)), float(np.mean(r_av))


configs = {
    "Nodo único (sin réplica)": (1, None),
    "Replica set 3 nodos, 1 zona": (3, ["A", "A", "A"]),
    "Replica set 3 nodos, 3 zonas": (3, ["A", "B", "C"]),
    "Replica set 5 nodos, 3 zonas": (5, ["A", "A", "B", "B", "C"]),
}
avail = {}
for name, (n, z) in configs.items():
    if n == 1:
        w, r = simulate(1, ["A"])
    else:
        w, r = simulate(n, z)
    avail[name] = {"escritura": w, "lectura": r,
                   "downtime_escritura_min_anio": (1 - w) * MIN_YEAR}
    print(f"{name:32s} escritura={w*100:.4f}%  lectura={r*100:.4f}%  "
          f"caída escritura={(1-w)*MIN_YEAR:.0f} min/año")

# ---------------------------------------------------------------- 2. Latencia vs shards
PEAK_OPS = 150_000        # ops/s pico (catálogo + carrito) en Black Friday
READ_RATIO = 0.85
THREADS = 16              # hilos de trabajo por nodo
SERVICE_MS = 1.5          # tiempo medio de servicio por operación
OVERHEAD_MS = 3.0         # red + router mongos
SAMPLES = 200_000


def erlang_c(c, a):
    """Probabilidad de espera en M/M/c (a = λ/μ)."""
    s = sum(a**k / math.factorial(k) for k in range(c))
    top = a**c / math.factorial(c) * (c / (c - a))
    return top / (s + top)


def p99_latency(lam):
    mu = 1000 / SERVICE_MS
    if lam >= THREADS * mu:
        return float("inf")
    pw = erlang_c(THREADS, lam / mu)
    wait = np.where(rng.random(SAMPLES) < pw,
                    rng.exponential(1 / (THREADS * mu - lam), SAMPLES), 0.0)
    serv = rng.exponential(1 / mu, SAMPLES)
    total_ms = (wait + serv) * 1000 + OVERHEAD_MS
    return float(np.percentile(total_ms, 99))


def primary_load(n_shards, imbalance):
    reads = PEAK_OPS * READ_RATIO / n_shards * imbalance
    writes = PEAK_OPS * (1 - READ_RATIO) / n_shards * imbalance
    return writes + reads / 3          # lecturas repartidas en 3 miembros


# ---------------------------------------------------------------- 3. Balance shard key
N_CAT = 40
REQ = 1_000_000
zipf_w = 1 / np.arange(1, N_CAT + 1) ** 1.1
zipf_w /= zipf_w.sum()


def imbalance_ranged(n_shards):
    # Cada categoría queda completa en un shard (asignación voraz balanceada)
    loads = np.zeros(n_shards)
    for w in sorted(zipf_w, reverse=True):
        loads[np.argmin(loads)] += w
    return loads.max() / loads.mean()


def imbalance_hashed(n_shards):
    shard = rng.integers(0, n_shards, REQ)
    counts = np.bincount(shard, minlength=n_shards)
    return counts.max() / counts.mean()


shards_range = list(range(2, 13))
lat = {"hashed": [], "categoria": []}
imb = {"hashed": [], "categoria": []}
for n in shards_range:
    ih, ir = imbalance_hashed(n), imbalance_ranged(n)
    imb["hashed"].append(ih)
    imb["categoria"].append(ir)
    lat["hashed"].append(p99_latency(primary_load(n, ih)))
    lat["categoria"].append(p99_latency(primary_load(n, ir)))
    print(f"shards={n:2d}  desbalance hashed={ih:.3f} categoría={ir:.3f}  "
          f"p99 hashed={lat['hashed'][-1]:.1f} ms  categoría={lat['categoria'][-1]:.1f} ms")

# JSON no admite infinito: una latencia saturada se guarda como null
lat_json = {k: [None if math.isinf(v) else v for v in vals] for k, vals in lat.items()}
out = {"disponibilidad": avail, "shards": shards_range, "latencia_p99": lat_json,
       "desbalance": imb,
       "supuestos": {"MTBF_nodo_h": MTBF_NODE_H, "MTTR_nodo_h": MTTR_NODE_H,
                     "MTBF_zona_h": MTBF_ZONE_H, "MTTR_zona_h": MTTR_ZONE_H,
                     "eleccion_s": ELECTION_S, "pico_ops_s": PEAK_OPS,
                     "lecturas": READ_RATIO, "hilos": THREADS,
                     "servicio_ms": SERVICE_MS, "overhead_ms": OVERHEAD_MS}}
json.dump(out, open(SALIDA / "resultados.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
