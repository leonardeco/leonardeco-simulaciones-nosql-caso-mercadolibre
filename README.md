# Simulaciones NoSQL: caso de estudio Mercado Libre

Simulaciones en Python que respaldan el diseño de una arquitectura de bases de datos NoSQL con **replicación** y **particionamiento (sharding)**. Se hicieron para el curso **Bases de datos avanzadas** de la Corporación Universitaria Iberoamericana y usan a Mercado Libre como caso de estudio académico.

> **Importante:** todos los parámetros (tráfico, fallas, tamaños de datos, capacidad de los servidores) son **supuestos de modelado** definidos para el ejercicio. No son datos reales de Mercado Libre ni mediciones de su infraestructura. Este repositorio no tiene relación oficial con la compañía.

## Contexto académico

| | |
|---|---|
| **Curso** | Bases de datos avanzadas |
| **Institución** | Corporación Universitaria Iberoamericana, Facultad de Ingeniería, Ingeniería de Software |
| **Docente** | Campo Castillo |
| **Autores** | José Leonardo Guzmán Tobón y Saleth Tatiana Ibarra Martínez |
| **Año** | 2026 |

## Estructura del repositorio

```
leonardeco-simulaciones-nosql-caso-mercadolibre/
├── actividad-04-validacion-arquitectura/
│   ├── simulacion_validacion.py   # disponibilidad y latencia del diseño
│   ├── graficas_validacion.py     # genera las gráficas a partir de los resultados
│   └── resultados/                # resultados.json y gráficas PNG
├── actividad-06-plan-sharding/
│   ├── simulacion_sharding.py     # plan de capacidad y rebalanceo de shards
│   ├── graficas_sharding.py       # genera las gráficas a partir de los resultados
│   └── resultados/                # resultados.json y gráficas PNG
├── requirements.txt
└── README.md
```

Cada carpeta corresponde a una actividad del curso. Los resultados ya generados se incluyen en `resultados/` para poder consultarlos sin ejecutar nada.

## Requisitos e instalación

- Python 3.10 o superior.
- Las bibliotecas de `requirements.txt` (NumPy y Matplotlib).

```bash
git clone https://github.com/leonardeco/leonardeco-simulaciones-nosql-caso-mercadolibre.git
cd leonardeco-simulaciones-nosql-caso-mercadolibre
python -m venv .venv
source .venv/bin/activate        # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Cómo ejecutar

Primero se ejecuta la simulación y después el script de gráficas, porque este lee el archivo `resultados.json` que produce la simulación. Los scripts se pueden ejecutar desde cualquier carpeta: siempre escriben en el `resultados/` de su actividad.

```bash
# Actividad 4
python actividad-04-validacion-arquitectura/simulacion_validacion.py
python actividad-04-validacion-arquitectura/graficas_validacion.py

# Actividad 6
python actividad-06-plan-sharding/simulacion_sharding.py
python actividad-06-plan-sharding/graficas_sharding.py
```

Las simulaciones usan semillas fijas, así que cada ejecución produce exactamente los mismos resultados. Las gráficas usan la fuente Inter si está instalada; si no, la fuente por defecto de Matplotlib.

---

## Actividad 4: validación de la arquitectura

**Pregunta:** ¿el diseño de replicación y sharding cumple las metas de disponibilidad (99,99 %) y de latencia (p99 menor a 50 ms) en el pico de Black Friday?

### Qué simula

1. **Disponibilidad (Monte Carlo).** Simula 200 años de operación, minuto a minuto, con fallas aleatorias de servidores y de zonas de disponibilidad completas. Cuenta el tiempo en que cada configuración no tiene mayoría de miembros para aceptar escrituras.
2. **Latencia en el pico (modelo de colas M/M/c).** Para cada número de shards calcula la carga del nodo primario más ocupado y muestrea la distribución de tiempos de respuesta.
3. **Balance según la clave de partición.** Reparte las solicitudes con una popularidad de categorías tipo Zipf y compara una clave por rango de categoría con una clave que incluye el `item_id` hasheado.

### Supuestos principales

| Parámetro | Valor |
|---|---|
| Falla de un servidor | 1 cada 720 h en promedio, 4 h de reparación |
| Caída de una zona | 2 al año, 2 h cada una |
| Elección de nuevo primario | 12 s |
| Tráfico pico | 150.000 operaciones/s, 85 % lecturas |
| Capacidad por nodo | 16 hilos, 1,5 ms de servicio por operación |
| Red y router `mongos` | 3 ms |

### Resultados

| Configuración | Minutos sin escrituras al año | Disponibilidad |
|---|---:|---:|
| Nodo único | 3.187 | 99,39 % |
| Replica set de 3 nodos en 1 zona | 282 | 99,946 % |
| Replica set de 3 nodos en 3 zonas | 69 | 99,987 % |
| **Replica set de 5 nodos en 3 zonas** | **11** | **99,998 %** |

Solo la configuración de 5 miembros repartidos en 3 zonas cumple la meta de 99,99 %. Con 10 shards y clave hasheada, la latencia p99 simulada es de unos 10 ms; con la clave por categoría, el shard de la categoría más popular se satura sin importar cuántos shards se agreguen.

![Minutos sin escrituras por configuración](actividad-04-validacion-arquitectura/resultados/disponibilidad.png)

![Uso del primario según el número de shards](actividad-04-validacion-arquitectura/resultados/uso_primario_por_shards.png)

---

## Actividad 6: plan de implementación del sharding

**Pregunta:** ¿cuántos shards se necesitan a medida que crecen el tráfico y los datos, y cuántos datos se mueven al agregar shards?

### Qué simula

1. **Planeación de capacidad a 24 meses.** Calcula por separado los shards necesarios para atender el tráfico pico con un uso del primario de máximo 70 % y los necesarios para guardar los datos con una ocupación de disco de máximo 60 %. Con eso arma un plan que agrega shards de dos en dos, con tres meses de anticipación.
2. **Rebalanceo al agregar shards.** Reparte dos millones de documentos en rangos sobre el valor hasheado de la clave (como hace MongoDB) y aplica un algoritmo de balanceo al pasar de 10 a 12, 14 y 16 shards. Lo compara con una asignación ingenua por residuo (`hash % N`).

### Supuestos principales

| Parámetro | Valor |
|---|---|
| Tráfico pico inicial | 150.000 operaciones/s, crecimiento de 2,5 % mensual |
| Datos iniciales | 6 TB (con índices, comprimidos), crecimiento de 4 % mensual |
| Disco por miembro | 4 TB, ocupación máxima de 60 % |
| Archivado en el data lake | 45 % de los datos desde el mes 6 |
| Migración del balanceador | 100 MB/s por migración simultánea |

### Resultados

- El número de shards lo define el **rendimiento**, no el almacenamiento: el tráfico pasa de 150.000 a unas 271.000 operaciones/s y los shards necesarios suben de 9 a 16. El almacenamiento solo exigiría 7 shards sin archivar y 4 con archivado.
- Plan resultante: arrancar con **10 shards** y agregar dos en los **meses 3, 10 y 17**.
- Al pasar de 10 a 12 shards, el balanceo por rangos mueve el **16 %** de los datos (el mínimo teórico es 16,7 %). La asignación por residuo movería el **83 %**.

![Plan de capacidad a 24 meses](actividad-06-plan-sharding/resultados/plan_capacidad.png)

![Datos que cambian de shard al ampliar el clúster](actividad-06-plan-sharding/resultados/rebalanceo.png)

---

## Limitaciones

- Los modelos simplifican el comportamiento real: suponen fallas independientes y tiempos exponenciales, ignoran la variación del tráfico dentro del día y no modelan el costo de las consultas dispersas entre shards.
- Los resultados sirven para comparar alternativas de diseño, no para dimensionar una infraestructura real. Ese paso requiere pruebas de carga sobre un clúster de prueba.

## Cómo citar

Guzmán Tobón, J. L., & Ibarra Martínez, S. T. (2026). *Simulaciones NoSQL: caso de estudio Mercado Libre* [Software]. GitHub. https://github.com/leonardeco/leonardeco-simulaciones-nosql-caso-mercadolibre
