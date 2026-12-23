# CoverManager → Brevo ETL (Estándar Multi-Cliente)

Pipeline unificado y configurable por cliente para sincronizar **Contactos**, **Reservas (Companies)** y **Métricas RFM** desde CoverManager hacia Brevo. Incluye auditoría previa de esquema (`audit`), simulación sin escritura (`dry_run`), reglas RGPD y logging estructurado en JSON.

## Requisitos
- Python 3.11+
- Cuenta de Google Cloud con Secret Manager y Cloud Run Functions (Gen 2) para despliegue.
- Variables en local (ver `.env.example`) si se ejecuta sin Secret Manager.

## Estructura principal
- `main.py`: Entry point HTTP único (`cover_to_brevo_etl`).
- `core/`: Configuración YAML, secretos, pipeline, reglas RGPD y logger JSON.
- `connectors/sources/`: Conector activo `covermanager.py` (+ placeholders `mews.py`, `sheets.py`).
- `connectors/destinations/`: Cliente unificado `brevo.py`.
- `jobs/`: `audit_schema.py`, `sync_contacts.py`, `sync_reservations.py`, `calc_rfm.py`.
- `clients/`: `_template.yaml`, `mjsr.yaml`, `puerto_sherry.yaml`.

## Prueba rápida en local (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

$env:SM_MJSR_COVERMANAGER_API = "tu_api_key_de_cover"
$env:SM_MJSR_BREVO_API = "tu_api_key_de_brevo"

python -c "import flask; from main import cover_to_brevo_etl; app=flask.Flask(__name__); ctx=app.test_request_context('/?client_id=mjsr&step=audit'); ctx.push(); resp, code = cover_to_brevo_etl(flask.request); print(code, resp.get_data(as_text=True))"