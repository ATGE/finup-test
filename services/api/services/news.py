"""
Servicio de obtención de noticias.

Usa NewsAPI (https://newsapi.org) como fuente primaria.
Si la variable NEWS_API_KEY no está configurada o la API falla,
utiliza un conjunto de datos mock para no bloquear el desarrollo.
"""

import logging
import os
from typing import Any

import httpx

logger = logging.getLogger(__name__)

NEWS_API_KEY = os.getenv("NEWS_API_KEY", "")
NEWS_API_URL = "https://newsapi.org/v2/everything"
USE_MOCK = os.getenv("USE_MOCK", "false").lower() == "true"

# ---------------------------------------------------------------------------
# Datos mock para desarrollo sin API key
# ---------------------------------------------------------------------------
MOCK_ARTICLES: list[dict[str, Any]] = [
    {
        "title": "La inversión en energías renovables alcanza récord histórico",
        "description": "Las inversiones globales en energía solar y eólica superaron los 500 mil millones de dólares este año, marcando un hito importante.",
        "source": "EcoFinanzas",
        "url": "https://example.com/renovables",
        "publishedAt": "2025-01-15T10:00:00Z",
    },
    {
        "title": "Mercado de criptomonedas enfrenta nueva regulación en la UE",
        "description": "La Unión Europea aprobó un marco regulatorio más estricto para los activos digitales, afectando a exchanges y emisores de stablecoins.",
        "source": "CryptoHoy",
        "url": "https://example.com/cripto-ue",
        "publishedAt": "2025-01-14T08:30:00Z",
    },
    {
        "title": "Startups fintech latinoamericanas captan más de 2 mil millones en 2024",
        "description": "El ecosistema fintech de América Latina continúa creciendo, con Brasil y México liderando las rondas de financiamiento.",
        "source": "TechLatam",
        "url": "https://example.com/fintech-latam",
        "publishedAt": "2025-01-13T14:20:00Z",
    },
    {
        "title": "Inflación en EE.UU. se desacelera más de lo esperado",
        "description": "El IPC de diciembre mostró una desaceleración, alimentando expectativas de recortes de tasas por parte de la Fed.",
        "source": "MarketWatch",
        "url": "https://example.com/inflacion-usa",
        "publishedAt": "2025-01-12T16:45:00Z",
    },
    {
        "title": "Escándalo financiero sacude a banco europeo líder",
        "description": "Investigaciones revelan irregularidades contables en una de las principales entidades financieras de Europa, provocando caídas en bolsa.",
        "source": "FinancialTimes",
        "url": "https://example.com/escandalo-banco",
        "publishedAt": "2025-01-11T09:15:00Z",
    },
]


async def fetch_news(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """
    Obtiene artículos de noticias. Usa NewsAPI si hay API key configurada,
    de lo contrario retorna datos mock filtrados.
    """
    if USE_MOCK or not NEWS_API_KEY:
        logger.info("Usando datos MOCK (NEWS_API_KEY no configurada o USE_MOCK=true).")
        # Filtro básico por query en modo mock
        filtered = [
            a for a in MOCK_ARTICLES
            if query.lower() in a["title"].lower() or query.lower() in a["description"].lower()
        ]
        # Si no hay coincidencia, devolver todos los mock hasta max_results
        return (filtered or MOCK_ARTICLES)[:max_results]

    logger.info("Consultando NewsAPI — query=%s", query)
    params = {
        "q": query,
        "pageSize": max_results,
        "sortBy": "publishedAt",
        "language": "es",
        "apiKey": NEWS_API_KEY,
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(NEWS_API_URL, params=params)
        response.raise_for_status()

    data = response.json()
    articles_raw = data.get("articles", [])

    return [
        {
            "title": a.get("title", ""),
            "description": a.get("description", ""),
            "source": a.get("source", {}).get("name", "Desconocida"),
            "url": a.get("url", ""),
            "publishedAt": a.get("publishedAt", ""),
        }
        for a in articles_raw
    ]
