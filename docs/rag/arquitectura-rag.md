# Arquitectura de Asistente Interno RAG

## 1. Visión general

Este documento describe la arquitectura propuesta para un **asistente interno basado en RAG** (Retrieval-Augmented Generation) que permite a los empleados consultar documentación interna, políticas, manuales técnicos y bases de conocimiento corporativas mediante lenguaje natural.

RAG combina la recuperación de información desde fuentes propias con la capacidad generativa de un LLM, eliminando la necesidad de re-entrenar modelos y reduciendo las alucinaciones al anclar las respuestas en documentos reales.

---

## 2. Componentes de la arquitectura

### 2.1 Fuentes de datos

| Fuente                    | Formato           | Ejemplo                           |
| ------------------------- | ----------------- | --------------------------------- |
| Confluence / Wiki interna | HTML, Markdown    | Políticas, procesos, runbooks     |
| Google Drive / SharePoint | PDF, DOCX, PPTX   | Manuales, presentaciones          |
| Base de datos de tickets  | Structured (SQL)  | Jira, Zendesk — tickets resueltos |
| Repositorios de código    | Código fuente, MD | READMEs, documentación técnica    |
| Slack / Teams (histórico) | Texto plano       | Canales de soporte internos       |

**Justificación:** La diversidad de fuentes garantiza cobertura completa del conocimiento organizacional. Cada conector se implementa como un módulo independiente para facilitar la extensión.

### 2.2 Pipeline de ingesta

```
Fuentes ──▶ Conectores ──▶ Preprocesamiento ──▶ Chunking ──▶ Embeddings ──▶ Vector Store
```

**Frecuencia:** Ingesta incremental cada 6 horas mediante jobs programados (cron/Airflow). Los documentos nuevos o modificados se detectan por timestamp o hash de contenido.

**Preprocesamiento:**

- Extracción de texto con Apache Tika o Unstructured.io
- Limpieza de HTML/markdown artifacts
- Detección de idioma
- Eliminación de contenido duplicado (dedup por hash)

### 2.3 Estrategia de chunking

| Parámetro       | Valor recomendado                     | Justificación                                              |
| --------------- | ------------------------------------- | ---------------------------------------------------------- |
| Tamaño de chunk | 512 tokens                            | Balance entre contexto suficiente y precisión en retrieval |
| Overlap         | 64 tokens (12.5%)                     | Evita pérdida de contexto en fronteras de chunks           |
| Método          | Recursive Character Splitting         | Respeta fronteras naturales (párrafos, secciones)          |
| Metadata        | Título, fuente, fecha, sección, autor | Permite filtrado post-retrieval y citación                 |

**Justificación del approach:**

- Chunks de 512 tokens son óptimos para modelos de embeddings como `text-embedding-3-small` (OpenAI) o `BGE-M3` (open source) que manejan hasta 8192 tokens pero rinden mejor con textos concisos.
- El overlap de ~12% previene la fragmentación de ideas que cruzan límites de chunk.
- Se usa splitting recursivo en lugar de splitting fijo para respetar la estructura semántica del documento.

### 2.4 Modelo de embeddings

| Opción                          | Dimensiones | Ventajas                              | Limitaciones                         |
| ------------------------------- | ----------- | ------------------------------------- | ------------------------------------ |
| OpenAI `text-embedding-3-small` | 1536        | Alta calidad, fácil integración       | Costo por token, datos salen a cloud |
| `BGE-M3` (BAAI)                 | 1024        | Open source, multilingüe, self-hosted | Requiere GPU para inferencia rápida  |
| `multilingual-e5-large`         | 1024        | Buen rendimiento en español           | Modelo grande (~2.2GB)               |

**Recomendación:** Para un entorno corporativo que priorice privacidad, usar **BGE-M3 self-hosted**. Si la latencia y el costo de infraestructura son limitantes, **text-embedding-3-small** de OpenAI ofrece el mejor balance calidad/costo.

### 2.5 Vector store

| Opción     | Tipo                 | Ventajas                                            | Limitaciones                          |
| ---------- | -------------------- | --------------------------------------------------- | ------------------------------------- |
| **Qdrant** | Dedicado             | Alto rendimiento, filtrado por metadata, clustering | Servicio adicional que mantener       |
| Pgvector   | Extensión PostgreSQL | Reutiliza infraestructura existente                 | Rendimiento inferior en >1M vectores  |
| Weaviate   | Dedicado             | Búsqueda híbrida nativa                             | Mayor complejidad de setup            |
| ChromaDB   | Embebido             | Simple, ideal para prototipos                       | No recomendado en producción a escala |

**Recomendación:** **Qdrant** como vector store principal. Ofrece filtrado eficiente por metadata (esencial para restringir búsquedas por departamento/tipo de documento), HNSW con cuantización para optimizar memoria, y API REST/gRPC con SDKs maduros en Python.

### 2.6 Estrategia de retrieval

```
Query del usuario
      │
      ▼
┌─────────────────┐
│ Query Expansion │──── Reformulación con LLM (HyDE o multi-query)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Búsqueda híbrida│──── Vector similarity (coseno) + BM25 (keywords)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Re-ranking    │──── Cross-encoder para reordenar top-K
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Top-N chunks   │──── Enviados al LLM como contexto
└─────────────────┘
```

**Parámetros de retrieval:**

- **Top-K inicial:** 20 chunks (búsqueda híbrida)
- **Re-ranking:** Cross-encoder reduce a top-5 chunks
- **Umbral de relevancia mínimo:** score > 0.65 (configurable)
- **Búsqueda híbrida:** 70% semántica + 30% BM25

**Justificación:**

- La búsqueda híbrida combina fortalezas: BM25 captura coincidencias exactas de términos técnicos/siglas, mientras que la búsqueda vectorial captura similitud semántica.
- El re-ranking con cross-encoder mejora la precisión significativamente (hasta +20% en MRR según benchmarks) con latencia aceptable (~50ms para 20 candidatos).
- HyDE (Hypothetical Document Embeddings) mejora la recuperación al generar un documento hipotético que se usa como query de búsqueda.

### 2.7 Generación (LLM)

| Opción                     | Contexto    | Ventajas                              | Limitaciones                         |
| -------------------------- | ----------- | ------------------------------------- | ------------------------------------ |
| GPT-4o                     | 128K tokens | Mejor calidad generativa, rápido      | Datos en cloud, costo                |
| Claude 3.5 Sonnet          | 200K tokens | Ventana de contexto grande, preciso   | Datos en cloud                       |
| Llama 3 70B (self-hosted)  | 8K tokens   | Privacidad total, sin costo por token | Requiere GPU A100, contexto limitado |
| Mixtral 8x7B (self-hosted) | 32K tokens  | Open source, buen rendimiento         | Requiere infraestructura GPU         |

**Prompt engineering:**

```
Eres un asistente interno de [Empresa]. Tu rol es responder preguntas
basándote ÚNICAMENTE en el contexto proporcionado.

Reglas:
1. Responde SOLO con información del contexto. Si no encuentras la
   respuesta, di "No encontré información sobre esto en la documentación
   interna."
2. Cita la fuente con [Fuente: nombre_documento, sección].
3. Responde en el idioma de la pregunta.
4. No inventes información ni extrapoles más allá de lo documentado.

Contexto:
{chunks_recuperados}

Pregunta del usuario: {query}
```

**Justificación:** El prompt explícito de "solo responde con el contexto" reduce alucinaciones. La instrucción de citar fuentes permite al usuario verificar la información. Para un MVP, GPT-4o ofrece el mejor time-to-market; para producción con datos sensibles, Llama 3 self-hosted.

### 2.8 Diagrama de arquitectura

Ver [diagrama-rag.puml](./diagrama-rag.puml) para la versión PlantUML renderizable.

---

## 3. Seguridad y control de acceso

| Aspecto                        | Implementación                                                                        |
| ------------------------------ | ------------------------------------------------------------------------------------- |
| **Autenticación**              | SSO corporativo (SAML/OIDC) integrado con el frontend del asistente                   |
| **Autorización por documento** | Metadata de permisos en cada chunk; filtrado pre-retrieval por rol/departamento       |
| **Cifrado en tránsito**        | TLS 1.3 en todas las comunicaciones entre servicios                                   |
| **Cifrado en reposo**          | AES-256 para el vector store y documentos indexados                                   |
| **Auditoría**                  | Log de todas las queries, chunks recuperados y respuestas generadas                   |
| **PII/datos sensibles**        | Pipeline de detección y enmascaramiento pre-ingesta (Presidio o similar)              |
| **Rate limiting**              | Límite por usuario para evitar abuso del LLM                                          |
| **Data residency**             | Si se usa LLM cloud, evaluar opción con procesamiento en región (ej. Azure OpenAI EU) |

**Justificación:** En un asistente interno, el control de acceso por documento es crítico. Un empleado de marketing no debería acceder a documentos de compliance internos a través del RAG. El filtrado por metadata en el vector store es más eficiente que el filtrado post-retrieval.

---

## 4. Métricas de relevancia y evaluación

### 4.1 Métricas offline (evaluación del sistema)

| Métrica                        | Descripción                                                   | Objetivo |
| ------------------------------ | ------------------------------------------------------------- | -------- |
| **Recall@K**                   | % de documentos relevantes en los top-K recuperados           | > 0.85   |
| **MRR** (Mean Reciprocal Rank) | Posición promedio del primer resultado relevante              | > 0.70   |
| **Faithfulness**               | % de afirmaciones en la respuesta respaldadas por el contexto | > 0.90   |
| **Answer Relevance**           | Relevancia de la respuesta a la pregunta original             | > 0.80   |
| **Context Precision**          | % del contexto recuperado que es realmente relevante          | > 0.75   |

**Herramientas de evaluación:** RAGAS framework para métricas automatizadas, con dataset de evaluación curado (~200 pares pregunta-respuesta anotados por expertos del dominio).

### 4.2 Métricas online (producción)

| Métrica                        | Fuente                | Uso                                         |
| ------------------------------ | --------------------- | ------------------------------------------- |
| Thumbs up/down por respuesta   | Feedback del usuario  | Detectar degradación de calidad             |
| % de "No encontré información" | Logs                  | Identificar gaps en la base de conocimiento |
| Latencia P95                   | APM (Datadog/Grafana) | Asegurar experiencia de usuario < 5s        |
| Tasa de reformulación          | Sesiones de usuario   | Indicador indirecto de insatisfacción       |

---

## 5. Limitaciones conocidas

| Limitación                         | Impacto                                                                     | Mitigación                                                                         |
| ---------------------------------- | --------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| **Información desactualizada**     | Respuestas basadas en documentos no actualizados                            | Ingesta frecuente + metadata de fecha para advertir antigüedad                     |
| **Documentos multimodales**        | Tablas, diagramas e imágenes se pierden en el chunking de texto             | Usar modelos de visión (GPT-4V) para describir imágenes; parsear tablas a markdown |
| **Contexto limitado del LLM**      | Queries que requieren cruzar >5 documentos largos pueden perder información | Re-ranking más agresivo; resumen iterativo (map-reduce)                            |
| **Alucinaciones residuales**       | El LLM puede parafrasear de forma inexacta                                  | Instrucciones estrictas en prompt; verificación cruzada con citas                  |
| **Idiomas mixtos**                 | Documentos en múltiples idiomas pueden degradar embeddings                  | Usar modelo multilingüe (BGE-M3); normalizar idioma en pre-procesamiento           |
| **Escalabilidad del vector store** | >10M vectores puede degradar latencia                                       | Sharding por departamento/tipo; cuantización de vectores                           |
| **Cold start**                     | Indexar toda la documentación inicial toma tiempo significativo             | Priorizar documentos más consultados; ingesta por fases                            |

---

## 6. Stack tecnológico recomendado

```
Frontend:       React/Next.js con componente de chat
Backend API:    FastAPI (Python)
Orquestación:   LangChain o LlamaIndex
Embeddings:     BGE-M3 (self-hosted) o text-embedding-3-small (OpenAI)
Vector Store:   Qdrant
LLM:            GPT-4o (MVP) → Llama 3 70B (producción)
Observabilidad: LangSmith o Phoenix (Arize) para tracing de RAG
Infra:          Docker/Kubernetes, CI/CD con GitHub Actions
```

---

## 7. Roadmap de implementación

1. **Fase 1 — Prototipo:** Ingesta de 1 fuente (Confluence), ChromaDB, GPT-4o, interfaz CLI
2. **Fase 2 — MVP:** Múltiples fuentes, Qdrant, búsqueda híbrida, frontend web, evaluación RAGAS
3. **Fase 3 — Producción:** Control de acceso por documento, LLM self-hosted, re-ranking, métricas online, auditoría
4. **Fase 4 — Optimización:** Fine-tuning de embeddings con datos propios, feedback loop, A/B testing de prompts
