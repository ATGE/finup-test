# FinUp — Prueba Técnica

Microservicio de análisis de noticias con IA, flujo de automatización n8n y documento de arquitectura RAG.

---

## Estructura del proyecto

```
.
├── docker-compose.yml          # Orquestación de servicios
├── .env.example                # Variables de entorno (plantilla)
├── .gitignore
├── services/
│   └── api/
│       ├── Dockerfile
│       ├── requirements.txt
│       ├── main.py             # Aplicación FastAPI
│       └── services/
│           ├── news.py         # Servicio de obtención de noticias
│           └── sentiment.py    # Servicio de análisis de sentimiento (IA)
├── tests/
│   └── test_api.py             # Tests unitarios (happy path + error path)
├── n8n/
│   ├── README.md               # Documentación de flujos n8n
│   ├── workflow-analisis-diario.json   # Flujo principal
│   └── workflow-error-handler.json     # Flujo de manejo de errores
├── output/                      # CSVs generados por n8n (montado como volumen)
└── docs/
    ├── evidencia-ejecucion.md   # Evidencia de ejecución local
    └── rag/
        ├── arquitectura-rag.md  # Documento de arquitectura RAG
        └── diagrama-rag.puml    # Diagrama PlantUML
```

---

## Prerequisitos

- [Docker](https://docs.docker.com/get-docker/) >= 20.10
- [Docker Compose](https://docs.docker.com/compose/install/) >= 2.0
- (Opcional) Python 3.10+ para ejecutar tests localmente

---

## Variables de entorno

Copiar `.env.example` a `.env` y ajustar según necesidad:

```bash
cp .env.example .env
```

| Variable            | Descripción                                            | Default             |
| ------------------- | ------------------------------------------------------ | ------------------- |
| `NEWS_API_KEY`      | API key de [NewsAPI.org](https://newsapi.org/register) | (vacío → modo mock) |
| `USE_MOCK`          | Forzar modo mock sin llamar API externa                | `true`              |
| `POSTGRES_DB`       | Base de datos para n8n                                 | `n8n`               |
| `POSTGRES_USER`     | Usuario PostgreSQL                                     | `n8n`               |
| `POSTGRES_PASSWORD` | Contraseña PostgreSQL                                  | `n8n_secret`        |

> **Nota:** Con `USE_MOCK=true` el servicio funciona sin API key, usando datos de prueba integrados.

---

## Levantar el entorno

```bash
# Copiar variables de entorno (solo la primera vez)
cp .env.example .env

# Construir y levantar todos los servicios
docker compose up -d --build

# Ver logs de la API
docker compose logs -f api
```

Al arrancar, Compose levanta los servicios en este orden: **postgres** (espera healthy) → **api** (espera healthy) → **n8n** y **mailhog**.

### Servicios disponibles

| Servicio         | URL                        | Descripción                           |
| ---------------- | -------------------------- | ------------------------------------- |
| **FastAPI**      | http://localhost:8000      | Microservicio de análisis             |
| **FastAPI Docs** | http://localhost:8000/docs | Documentación Swagger interactiva     |
| **n8n**          | http://localhost:5678      | Plataforma de automatización          |
| **MailHog**      | http://localhost:8025      | Sandbox de email (UI web)             |

> **Versiones pinneadas:** Las imágenes Docker usan tags fijos para reproducibilidad (`n8n:2.8.1`, `postgres:15-alpine`, `mailhog:v1.0.1`). Para actualizar n8n, cambia el tag en `docker-compose.yml` y ejecuta `docker compose pull n8n && docker compose up -d`.

### Archivos CSV generados

Los CSVs que produce el workflow de n8n se escriben en `./output/` (volumen montado desde el host). Tras ejecutar el flujo diario:

```bash
ls -la output/
# analisis_2026-02-11.csv
```

---

## Endpoints de la API

### `GET /health`

Verificación de estado del servicio.

```bash
curl http://localhost:8000/health
```

Respuesta:

```json
{
  "status": "ok",
  "timestamp": "2025-01-15T10:30:00.000000",
  "version": "1.0.0"
}
```

### `GET /analyze?query=...&max_results=...`

Busca noticias, aplica análisis de sentimiento y retorna resultados enriquecidos.

```bash
curl "http://localhost:8000/analyze?query=fintech&max_results=3"
```

Respuesta:

```json
{
  "query": "fintech",
  "total_results": 3,
  "timestamp": "2025-01-15T10:30:00.000000",
  "articles": [
    {
      "title": "Startups fintech latinoamericanas captan más de 2 mil millones en 2024",
      "description": "El ecosistema fintech de América Latina continúa creciendo...",
      "source": "TechLatam",
      "url": "https://example.com/fintech-latam",
      "publishedAt": "2025-01-13T14:20:00Z",
      "sentiment": {
        "label": "POSITIVO",
        "score": 0.7
      }
    }
  ]
}
```

Parámetros:

| Parámetro     | Tipo   | Requerido | Rango             | Descripción         |
| ------------- | ------ | --------- | ----------------- | ------------------- |
| `query`       | string | Sí        | 1-200 chars       | Término de búsqueda |
| `max_results` | int    | No        | 1-20 (default: 5) | Máximo de artículos |

---

## Ejecutar tests

```bash
# Opción 1: Dentro del contenedor
docker compose exec api python -m pytest /app/tests/ -v

# Opción 2: Localmente (requiere Python 3.10+)
pip install -r services/api/requirements.txt
USE_MOCK=true python -m pytest tests/test_api.py -v
```

Evidencia esperada: **9 tests passed** (happy path + error path para `/health` y `/analyze`).

---

## Ejercicio n8n — Flujo de automatización

Ver documentación completa en [`n8n/README.md`](./n8n/README.md).

### Resumen rápido

1. Acceder a n8n en http://localhost:5678 y crear una cuenta de owner (primer acceso)
2. Configurar credencial SMTP con host `mailhog`, puerto `1025`
3. Importar `n8n/workflow-analisis-diario.json` y `n8n/workflow-error-handler.json`
4. Ejecutar manualmente el flujo principal
5. Verificar email en http://localhost:8025 (MailHog)

**Flujos incluidos:**

- **Análisis Diario:** Schedule (8AM) → HTTP Request → Transform → CSV → Email
- **Error Handler:** Captura errores de cualquier workflow → Alerta por email

---

## Ejercicio RAG — Documento de arquitectura

Ver [`docs/rag/arquitectura-rag.md`](./docs/rag/arquitectura-rag.md).

Contenido:

- Fuentes de datos y conectores
- Pipeline de ingesta con preprocesamiento
- Estrategia de chunking (512 tokens, overlap 64)
- Modelo de embeddings (BGE-M3 / OpenAI)
- Vector store (Qdrant) con justificación
- Estrategia de retrieval (búsqueda híbrida + re-ranking)
- Generación con LLM y prompt engineering
- Seguridad y control de acceso por documento
- Métricas de relevancia (RAGAS)
- Limitaciones conocidas y mitigaciones
- Diagrama PlantUML versionado

---

## Evidencia de ejecución local

Ver [`docs/evidencia-ejecucion.md`](./docs/evidencia-ejecucion.md) con capturas de:

- Salida de 9/9 tests PASSED
- Respuesta real de `GET /health`
- Respuesta real de `GET /analyze?query=fintech`
- Logs del servicio en modo mock
- Validación exitosa del Docker Compose
- Instrucciones para capturar pantallas de n8n y MailHog

---

## Cómo ejecutar cada ejercicio

| Ejercicio | Comando / Acción |
|-----------|------------------|
| **1 — Microservicio** | `docker compose up -d --build` → probar `curl http://localhost:8000/analyze?query=fintech` |
| **1 — Tests** | `USE_MOCK=true python -m pytest tests/test_api.py -v` |
| **1 — Swagger** | Abrir http://localhost:8000/docs |
| **2 — n8n** | `docker compose up -d` → importar JSONs de `/n8n/` en http://localhost:5678 |
| **2 — Email** | Verificar en http://localhost:8025 (MailHog) tras ejecutar el flujo |
| **3 — RAG** | Leer `docs/rag/arquitectura-rag.md` y renderizar `diagrama-rag.puml` |

---

## Detener el entorno

```bash
docker compose down

# Para eliminar también volúmenes (datos):
docker compose down -v
```

---

## Checklist de entrega

| Requisito                                               | Estado     |
| ------------------------------------------------------- | ---------- |
| Docker Compose levanta servicios sin errores            | ✅         |
| FastAPI responde `/health`                              | ✅         |
| FastAPI responde `/analyze` con análisis de sentimiento | ✅         |
| Modo mock funcional sin API key externa                 | ✅         |
| Tests unitarios (happy path + error path)               | ✅ 9 tests |
| Logging y manejo de errores HTTP/timeouts               | ✅         |
| Flujo n8n diario exportado (JSON)                       | ✅         |
| Flujo n8n de error handling exportado (JSON)            | ✅         |
| Documentación de pasos para n8n                         | ✅         |
| Documento de arquitectura RAG completo                  | ✅         |
| Diagrama PlantUML versionado                            | ✅         |
| `.env.example` sin secretos                             | ✅         |
| `requirements.txt` presente                             | ✅         |
| README con comandos claros de run/build/test            | ✅         |
| Evidencia de ejecución local                            | ✅         |
| Documentación en español                                | ✅         |
