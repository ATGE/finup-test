"""
Servicio de análisis de sentimiento.

Usa Hugging Face Transformers con un modelo pre-entrenado multilingüe.
Si el modelo no está disponible (ej. sin GPU/descarga), usa un
clasificador basado en reglas simples como fallback.
"""

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

USE_MOCK = os.getenv("USE_MOCK", "false").lower() == "true"

# ---------------------------------------------------------------------------
# Carga lazy del modelo de Hugging Face
# ---------------------------------------------------------------------------
_pipeline = None


def _get_pipeline():
    """Carga el pipeline de sentimiento solo cuando se necesita."""
    global _pipeline
    if _pipeline is None:
        try:
            from transformers import pipeline
            logger.info("Cargando modelo de sentimiento (nlptown/bert-base-multilingual-uncased-sentiment)...")
            _pipeline = pipeline(
                "sentiment-analysis",
                model="nlptown/bert-base-multilingual-uncased-sentiment",
                truncation=True,
                max_length=512,
            )
            logger.info("Modelo cargado correctamente.")
        except Exception as exc:
            logger.warning("No se pudo cargar modelo HF: %s — usando fallback por reglas.", exc)
            _pipeline = "fallback"
    return _pipeline


# ---------------------------------------------------------------------------
# Fallback: clasificación por reglas simples
# ---------------------------------------------------------------------------
POSITIVE_WORDS = {
    "récord", "crecimiento", "positivo", "aumenta", "gana", "éxito",
    "supera", "líder", "avanza", "mejora", "beneficio", "inversión",
    "innovación", "oportunidad", "alcanza", "liderando",
}
NEGATIVE_WORDS = {
    "caída", "crisis", "pérdida", "baja", "escándalo", "fraude",
    "riesgo", "problema", "irregularidad", "colapso", "desaceleración",
    "estricto", "afectando", "pierde", "desplome",
}


def _rule_based_sentiment(text: str) -> dict[str, Any]:
    """Analiza sentimiento usando conteo de palabras clave."""
    words = text.lower().split()
    pos = sum(1 for w in words if w.strip(".,;:!?") in POSITIVE_WORDS)
    neg = sum(1 for w in words if w.strip(".,;:!?") in NEGATIVE_WORDS)

    if pos > neg:
        return {"label": "POSITIVO", "score": round(min(0.5 + pos * 0.1, 0.95), 2)}
    elif neg > pos:
        return {"label": "NEGATIVO", "score": round(min(0.5 + neg * 0.1, 0.95), 2)}
    else:
        return {"label": "NEUTRO", "score": 0.50}


def _map_star_label(label: str) -> str:
    """Mapea etiquetas de estrellas (1-5) a sentimiento legible."""
    stars = int(label.split()[0]) if label[0].isdigit() else 3
    if stars >= 4:
        return "POSITIVO"
    elif stars <= 2:
        return "NEGATIVO"
    return "NEUTRO"


# ---------------------------------------------------------------------------
# Función pública
# ---------------------------------------------------------------------------
def analyze_sentiment(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Recibe lista de artículos y retorna la misma lista enriquecida
    con campos de sentimiento.
    """
    if USE_MOCK:
        logger.info("Modo MOCK activo — usando análisis por reglas.")
        pipe = "fallback"
    else:
        pipe = _get_pipeline()

    results = []
    for article in articles:
        text = f"{article.get('title', '')}. {article.get('description', '')}"

        if pipe == "fallback":
            sentiment = _rule_based_sentiment(text)
        else:
            try:
                pred = pipe(text[:512])[0]
                sentiment = {
                    "label": _map_star_label(pred["label"]),
                    "score": round(pred["score"], 4),
                }
            except Exception as exc:
                logger.warning("Error con modelo HF, usando fallback: %s", exc)
                sentiment = _rule_based_sentiment(text)

        results.append({
            **article,
            "sentiment": sentiment,
        })

    return results
