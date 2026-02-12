# Flujos n8n — Documentación

## Contenido

| Archivo                         | Descripción                                                 |
| ------------------------------- | ----------------------------------------------------------- |
| `workflow-analisis-diario.json` | Flujo principal: Schedule → API → Transform → CSV → Email   |
| `workflow-error-handler.json`   | Flujo de error global: captura errores y notifica por email |

---

## Arquitectura del flujo principal

```
┌──────────────┐    ┌─────────────────┐    ┌──────────────┐
│   Schedule   │───▶│  HTTP Request   │───▶│  Transformar │
│  (diario 8h) │    │ GET /analyze    │    │    Datos     │
└──────────────┘    └────────┬────────┘    └──────┬───────┘
                             │ (error)            │ (ok)
                             ▼                    ▼
                    ┌─────────────────┐    ┌──────────────┐
                    │ Notificar Error │    │ Convertir a  │
                    │   (email)       │    │     CSV      │
                    └─────────────────┘    └──────┬───────┘
                                                  │
                                                  ▼
                                           ┌──────────────┐
                                           │ Guardar CSV  │
                                           │  (archivo)   │
                                           └──────┬───────┘
                                                  │
                                                  ▼
                                           ┌──────────────┐
                                           │  Notificar   │
                                           │ Éxito (email)│
                                           └──────────────┘
```

## Flujo de error global

```
┌───────────────┐    ┌──────────────┐    ┌─────────────┐
│ Error Trigger │───▶│  Formatear   │───▶│ Alerta por  │
│  (cualquier   │    │   Error      │    │   Email     │
│   workflow)   │    └──────────────┘    └─────────────┘
└───────────────┘
```

---

## Pasos para importar y configurar

### 1. Levantar el entorno

```bash
docker compose up -d
```

### 2. Acceder a n8n

- URL: http://localhost:5678
- En el primer acceso, n8n muestra un wizard de setup. Crear una cuenta de owner con email y contraseña a elección.

### 3. Configurar credenciales SMTP (MailHog)

1. Ir a **Settings → Credentials → Add Credential**
2. Tipo: **SMTP**
3. Configuración:
   - **Host:** `mailhog`
   - **Port:** `1025`
   - **SSL/TLS:** desactivado
   - **User / Password:** dejar vacío
4. Nombre de la credencial: `MailHog SMTP`

### 4. Importar workflows

1. Ir a **Workflows → Import from File**
2. Importar `workflow-analisis-diario.json`
3. Importar `workflow-error-handler.json`
4. En el workflow principal, verificar que la credencial SMTP esté asignada a los nodos de email
5. Activar ambos workflows

### 5. Verificar ejecución

- **Ejecución manual:** Abrir el workflow principal y hacer clic en "Test Workflow"
- **Verificar email:** Ir a http://localhost:8025 (MailHog UI) para ver los emails enviados
- **CSV generado:** Se guarda en `./output/` en la raíz del proyecto (montado en `/home/node/.n8n/output/` dentro del contenedor).

### 6. Configurar como error workflow global

1. Abrir el workflow **"FinUp - Análisis Diario de Noticias"**
2. Ir a **Settings**
3. En **Error Workflow**, seleccionar **"FinUp - Error Handler Global"**
4. Guardar

---

## Manejo de errores

| Escenario               | Comportamiento                                   |
| ----------------------- | ------------------------------------------------ |
| API no responde         | Retry automático (3 intentos, 5s entre cada uno) |
| API devuelve error HTTP | Se enruta al nodo "Notificar Error"              |
| Fallo en cualquier nodo | Error Workflow global captura y envía alerta     |
| Fallo en guardado CSV   | Error propagado al Error Workflow global         |

---

## Notas técnicas

- **Schedule Trigger**: configurado para ejecutarse cada 24 horas a las 8:00 AM.
- **Retry**: el nodo HTTP Request tiene retry integrado (3 intentos con backoff de 5s).
- **CSV**: se genera un archivo por día con nomenclatura `analisis_YYYY-MM-DD.csv`.
- **MailHog**: sandbox de email local — no envía emails reales. UI en puerto 8025.
- El flujo usa `http://api:8000/analyze` como URL interna del servicio Docker.
