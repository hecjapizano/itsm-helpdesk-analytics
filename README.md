# ITSM Helpdesk Analytics — Operación Nivel 1

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-Visualización-3F4F75?logo=plotly&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-ETL-150458?logo=pandas&logoColor=white)

Pipeline de anonimización, ETL reproducible y dashboard interactivo en **Python + Streamlit + Plotly** para analizar el desempeño operativo, la demanda y el cumplimiento de SLA de una mesa de ayuda TI durante 12 meses continuos.

> **Demo en vivo:** 
https://itsm-appdesk-analytics.streamlit.app/
---

## Origen de los datos y privacidad


Los **952 registros** de este repositorio provienen de un dataset operativo de soporte TI Nivel 1 que pasó por un proceso local de **anonimización irreversible y enmascaramiento estadístico (*data masking*)** antes de versionarse:

* **Seudonimización criptográfica:** los 350 solicitantes fueron reemplazados por identificadores `USR_XXXXXXXX` con SHA-256 y *salt*.
* **Descarte total de texto libre (*allowlist*):** asuntos y descripciones se procesaron solo en local para extraer etiquetas técnicas genéricas (99.16% de cobertura) y se eliminaron por completo.
* **Enmascaramiento estadístico:** se aplicó submuestreo aleatorio (93%), desplazamiento temporal preservando el día de la semana (*date shifting*) y ruido controlado sobre horas y ventanas SLA para conservar las tendencias operativas sin exponer cifras ni fechas reales.

---

## Arquitectura del proyecto

El flujo de datos sigue una separación en tres capas (inspirada en la arquitectura Medallion) y desacopla la lógica de cálculo (`src/metrics.py`) de la interfaz gráfica (`app.py`):

```text
data/private/ (Solo local, .gitignore)
      │  scripts/anonymize_local.py  → Hash SHA-256 + Allowlist de etiquetas técnicas
      ▼
data/raw/helpdesk_anonymized.csv     (Capa Bronze pública en GitHub)
      │  src/etl.py                  → Esquema snake_case + Validaciones assert + Features
      ▼
data/processed/tickets_clean.parquet (Capa Silver/Gold optimizada)
      │  src/metrics.py              → Funciones puras (KPIs, Pareto, SLA, Heatmap)
      ▼
app.py                               (Dashboard interactivo en Streamlit + Plotly)

## Caso de negocio

Una operación de soporte no necesita solamente contar tickets. Necesita responder preguntas accionables:

- ¿El volumen está creciendo y cómo evoluciona el cumplimiento del SLA?
- ¿Qué categorías concentran los vencimientos, no solo la demanda?
- ¿Dónde ajustar cobertura, automatización o escalamiento?
- ¿Qué prioridades y canales presentan más riesgo?
- ¿En qué días y horas conviene reforzar la operación?

Este proyecto cubre ese problema con tres productos analíticos:

1. **KPIs ejecutivos** de volumen, backlog, SLA y solicitantes únicos.
![Resumen Ejecutivo del Dashboard](assets/tab_ejecutivo.png)
2. **Diagnóstico de demanda** mediante Pareto y mapa de calor por día/hora.
![Demanda y Pareto](assets/tab_pareto.png)
3. **Gestión de riesgo** por categoría, prioridad y canal.
![Riesgo y SLA](assets/tab_sla.png)

## Arquitectura de datos: Privado → Bronze anonimizado → Silver/Gold Parquet

```text
data/private/Data-helpdesk.csv
          │
          │ scripts/anonymize_local.py
          │  - reemplaza Ticket_ID
          │  - aplica hash a solicitante
          │  - elimina asunto/descripción
          │  - conserva solo etiquetas técnicas seguras
          ▼
data/raw/helpdesk_anonymized.csv                    Bronze
          │
          │ src/etl.py
          │  - valida esquema y fechas
          │  - normaliza columnas
          │  - deriva categoría, SLA y calendario
          ▼
data/processed/tickets_clean.parquet           Silver / Gold
          │
          │ src/metrics.py
          │  - KPIs y agregaciones reutilizables
          ▼
src/app.py                                  Dashboard Streamlit
```

### 1. Capa privada

La exportación original permanece en `data/private/`, excluida por `.gitignore`. Es la única capa que puede contener asuntos, descripciones o nombres originales y nunca debe publicarse.

### 2. Bronze anonimizado

`scripts/anonymize_local.py` genera `data/raw/helpdesk_anonymized.csv`. En esta capa:

- los tickets reciben identificadores secuenciales;
- los solicitantes se sustituyen por identificadores con hash;
- asunto y descripción no se copian;
- solo se conservan etiquetas técnicas generadas por reglas permitidas;
- se mantienen los campos operativos necesarios para medir SLA, prioridad, canal y fechas.

La anonimización reduce el riesgo, pero no equivale a una garantía absoluta de no reidentificación. Esta capa debe manejarse como datos pseudonimizados.

### 3. Silver/Gold en Parquet

`src/etl.py` valida la calidad básica y produce `data/processed/tickets_clean.parquet`. Esta salida:

- usa tipos consistentes y fechas válidas;
- clasifica cada ticket en una categoría técnica;
- calcula `cumplio_sla`, `ventana_sla_horas`, mes, día y hora;
- identifica horario laboral;
- sirve como fuente única del dashboard.

Conceptualmente, la capa Silver contiene el dataset limpio y la Gold se materializa mediante las métricas agregadas de `src/metrics.py` y las visualizaciones de `src/app.py`. No hay duplicación de la lógica de negocio en la capa de presentación.

## Hallazgos observados

Las cifras siguientes proceden del Parquet incluido en el repositorio: **1.024 tickets**, radicados entre **2025-11-20** y **2026-11-20**.

| Indicador | Resultado |
|---|---:|
| Tickets cerrados | 1.011 |
| Backlog al corte | 13 |
| Cumplimiento SLA | 90.01% |
| Tickets cerrados fuera de SLA | 101 |
| Solicitantes únicos | 361 |
| Tickets creados en horario laboral | 95.12% |

### Onboarding/Offboarding es el principal foco de riesgo

La categoría **Onboarding/Offboarding** representa:

- **94 tickets**, equivalentes al **9.18%** del volumen;
- **27 de 101 vencimientos**, equivalentes al **26.73%** de todos los incumplimientos;
- un cumplimiento SLA de **70.97%** entre los tickets cerrados.

Es decir, aporta casi una décima parte de la demanda, pero más de una cuarta parte de los vencimientos. No es la categoría con mayor volumen —esa es Identidad, Accesos y MFA, con 212 tickets—, sino la que requiere la mayor atención relativa.

**Implicación operativa:** priorizar el diseño de flujos estándar para altas, bajas, paz y salvo y backups; definir responsables y dependencias entre equipos; y medir por separado los tiempos de espera frente al tiempo de resolución técnica.

### El riesgo está concentrado en pocos procesos

Las cinco categorías más demandadas acumulan el **83.89%** de los tickets. Aun así, el cumplimiento global de **90.01%** oculta diferencias importantes por categoría:

| Categoría | Tickets | SLA | Vencidos | Participación en vencimientos |
|---|---:|---:|---:|---:|
| Onboarding / Offboarding | 94 | 70.97% | 27 | 26.73% |
| Correo y Microsoft 365 | 182 | 88.95% | 20 | 19.80% |
| Identidad, Accesos y MFA | 212 | 91.26% | 18 | 17.82% |
| Software Especializado | 172 | 91.18% | 15 | 14.85% |
| Hardware y Periféricos | 181 | 93.37% | 12 | 11.88% |
| Conectividad y VPN | 112 | 94.55% | 6 | 5.94% |

**Lectura:** el promedio global no debe ser la única señal de salud. Una categoría puede cumplir el SLA mientras otra deteriora la experiencia de un proceso crítico.

### La prioridad crítica necesita revisión

Los tickets de prioridad crítica cerrados tienen **84.16%** de cumplimiento SLA, por debajo de los de prioridad alta (**86.49%**) y media (**93.27%**). Esto sugiere revisar el enrutamiento, la capacidad de respuesta y la definición de la prioridad crítica; no debe interpretarse como causalidad sin analizar tiempos parciales y dependencias.

### Alcance de los hallazgos

Son resultados descriptivos del conjunto publicado, no pronósticos ni explicaciones causales. El último mes incluye 13 tickets abiertos, que no tienen resultado SLA y no entran en el numerador o denominador de cumplimiento. Las conclusiones deben recalcularse tras reemplazar el dataset.

## Qué muestra el dashboard

- **Resumen ejecutivo:** KPIs, tendencia mensual, SLA por prioridad y desempeño por canal.
- **Demanda y Pareto:** concentración por categoría y distribución por día/hora.
- **Riesgo y SLA:** cumplimiento y vencimientos por categoría, junto con la ventana SLA por prioridad.
- **Filtros globales:** rango de fechas, prioridad, categoría y canal.

La meta visual de SLA está configurada en `SLA_TARGET = 90.0`.

## Estructura del repositorio

```text
.
├── data/
│   ├── private/                 # Fuente original; ignorada por Git
│   ├── raw/                     # Bronze anonimizado
│   └── processed/               # Silver/Gold Parquet
├── scripts/
│   └── anonymize_local.py       # Frontera de privacidad
├── src/
│   ├── app.py                   # Presentación Streamlit
│   ├── etl.py                   # Validación y transformación
│   └── metrics.py               # Métricas reutilizables
├── tests/
│   └── test_metrics.py
└── requirements.txt
```
## Definiciones operativas

- **Cumplimiento SLA:** tickets cerrados con resultado SLA evaluable que figuran como `Solucionada`.
- **Fuera de SLA:** tickets cerrados marcados como `Cerrada fuera de plazo`.
- **Backlog:** tickets que no tienen estado `Cerrada`.
- **Tickets evaluados:** registros con SLA verdadero o falso; los abiertos no se consideran incumplimientos.
- **Horario laboral:** lunes a viernes, entre 08:00 y 17:59.
