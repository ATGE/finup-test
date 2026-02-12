# Evidencia de ejecución local (DEV)

Esta evidencia corresponde a una ejecución local reproducible usando **Docker Compose**, validando:

- ✅ API (health + analyze) vía `curl`
- ✅ Workflows en n8n (ejecución manual)
- ✅ Notificación por correo en MailHog
- ✅ Servicios levantados correctamente

---

## 1) Tests unitarios — 9/9 PASSED

```bash
USE_MOCK=true python3 -m pytest tests/test_api.py -v
```

Salida (resumen):

```
============================== 9 passed in 0.98s ===============================
```

---

## 2) API — Evidencia por curl (captura)

Incluye pruebas de:

- `GET /health`
- `GET /analyze?query=fintech&max_results=3`

![API - curl](./api.png)

---

## 3) n8n — Workflow ejecutado (captura)

Evidencia de ejecución del flujo (nodos en verde / ejecución exitosa):

![n8n - workflow](./n8n.png)

---

## 4) MailHog — Email recibido (captura)

Evidencia del correo recibido tras ejecución del workflow:

![MailHog - email](./mail.png)

---

## 5) Validación de Docker Compose (sin errores)

```bash
docker compose config --quiet
echo $?
```

Resultado esperado:

```
0
```

---

## 6) Docker Compose — Servicios levantados (healthy)

```bash
docker compose ps
```

Ejemplo:

```
NAME             IMAGE                    SERVICE    STATUS                    PORTS
finup-api        claude-api               api        Up (healthy)              0.0.0.0:8000->8000/tcp
finup-n8n        n8nio/n8n:2.8.1          n8n        Up                        0.0.0.0:5678->5678/tcp
finup-postgres   postgres:15-alpine       postgres   Up (healthy)              5432/tcp
finup-mailhog    mailhog/mailhog:v1.0.1   mailhog    Up                        0.0.0.0:1025->1025/tcp, 0.0.0.0:8025->8025/tcp
```

---

## 7) Documentación interactiva (Swagger)

Disponible en:

- http://localhost:8000/docs

(una vez levantado el stack con `docker compose up -d`)
