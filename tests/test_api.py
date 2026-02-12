"""
Tests para el microservicio FastAPI.
Cubre happy path y error path de /health y /analyze.
"""

import os
import sys

import pytest
from fastapi.testclient import TestClient

# Asegurar que el módulo de la API esté en el path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "api"))

# Forzar modo mock para tests
os.environ["USE_MOCK"] = "true"

from main import app  # noqa: E402

client = TestClient(app)


# ---------------------------------------------------------------------------
# /health
# ---------------------------------------------------------------------------
class TestHealth:
    def test_health_ok(self):
        """Happy path: /health devuelve status ok."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "timestamp" in data
        assert "version" in data

    def test_health_method_not_allowed(self):
        """Error path: POST a /health no está permitido."""
        response = client.post("/health")
        assert response.status_code == 405


# ---------------------------------------------------------------------------
# /analyze
# ---------------------------------------------------------------------------
class TestAnalyze:
    def test_analyze_happy_path(self):
        """Happy path: /analyze devuelve artículos con sentimiento."""
        response = client.get("/analyze", params={"query": "fintech"})
        assert response.status_code == 200
        data = response.json()
        assert data["query"] == "fintech"
        assert data["total_results"] > 0
        assert "articles" in data
        # Cada artículo tiene campo sentiment
        for article in data["articles"]:
            assert "sentiment" in article
            assert "label" in article["sentiment"]
            assert "score" in article["sentiment"]

    def test_analyze_missing_query(self):
        """Error path: /analyze sin query devuelve 422."""
        response = client.get("/analyze")
        assert response.status_code == 422

    def test_analyze_empty_query(self):
        """Error path: /analyze con query vacía devuelve 422."""
        response = client.get("/analyze", params={"query": ""})
        assert response.status_code == 422

    def test_analyze_max_results(self):
        """Happy path: max_results limita la cantidad de artículos."""
        response = client.get("/analyze", params={"query": "inversión", "max_results": 2})
        assert response.status_code == 200
        data = response.json()
        assert data["total_results"] <= 2

    def test_analyze_invalid_max_results(self):
        """Error path: max_results fuera de rango devuelve 422."""
        response = client.get("/analyze", params={"query": "test", "max_results": 50})
        assert response.status_code == 422

    def test_analyze_sentiment_labels(self):
        """Los labels de sentimiento son valores válidos."""
        response = client.get("/analyze", params={"query": "mercado"})
        assert response.status_code == 200
        valid_labels = {"POSITIVO", "NEGATIVO", "NEUTRO"}
        for article in response.json()["articles"]:
            assert article["sentiment"]["label"] in valid_labels

    def test_analyze_response_structure(self):
        """La respuesta tiene la estructura esperada completa."""
        response = client.get("/analyze", params={"query": "energía"})
        assert response.status_code == 200
        data = response.json()
        assert "query" in data
        assert "total_results" in data
        assert "timestamp" in data
        assert "articles" in data
        # Estructura de cada artículo
        article = data["articles"][0]
        assert "title" in article
        assert "description" in article
        assert "source" in article
        assert "url" in article
        assert "publishedAt" in article
        assert "sentiment" in article
