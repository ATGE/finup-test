"""
Microservicio FastAPI — Análisis de noticias con componente IA.

Consume la API pública de NewsAPI para obtener artículos,
aplica análisis de sentimiento con Hugging Face Transformers
y expone los resultados vía REST.
"""

import logging
import os
from datetime import datetime

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse

from services.news import fetch_news
from services.sentiment import analyze_sentiment

# ---------------------------------------------------------------------------
# Configuración de logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Aplicación FastAPI
# ---------------------------------------------------------------------------
app = FastAPI(
    title="FinUp Analyzer",
    description="Microservicio de análisis de noticias con clasificación de sentimiento.",
    version="1.0.0",
)


@app.get("/health")
async def health():
    """Endpoint de salud — verifica que el servicio está operativo."""
    return {
        "status": "ok",
        "timestamp": datetime.utcnow().isoformat(),
        "version": app.version,
    }


@app.get("/analyze")
async def analyze(
    query: str = Query(
        ...,
        min_length=1,
        max_length=200,
        description="Término de búsqueda para noticias.",
    ),
    max_results: int = Query(
        5,
        ge=1,
        le=20,
        description="Cantidad máxima de artículos a analizar.",
    ),
):
    """
    Busca noticias relacionadas con *query*, aplica análisis de sentimiento
    y devuelve un JSON con los resultados enriquecidos.
    """
    logger.info("Solicitud /analyze recibida — query=%s, max_results=%d", query, max_results)

    # 1. Obtener noticias
    try:
        articles = await fetch_news(query, max_results)
    except Exception as exc:
        logger.error("Error al obtener noticias: %s", exc)
        raise HTTPException(status_code=502, detail=f"Error al consultar fuente de noticias: {exc}")

    if not articles:
        raise HTTPException(status_code=404, detail="No se encontraron artículos para la consulta proporcionada.")

    # 2. Análisis de sentimiento
    try:
        results = analyze_sentiment(articles)
    except Exception as exc:
        logger.error("Error en análisis de sentimiento: %s", exc)
        raise HTTPException(status_code=500, detail=f"Error en el análisis de sentimiento: {exc}")

    logger.info("Análisis completado — %d artículos procesados.", len(results))

    return {
        "query": query,
        "total_results": len(results),
        "timestamp": datetime.utcnow().isoformat(),
        "articles": results,
    }


# ---------------------------------------------------------------------------
# Manejo global de excepciones no controladas
# ---------------------------------------------------------------------------
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.exception("Error no controlado: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Error interno del servidor."},
    )
