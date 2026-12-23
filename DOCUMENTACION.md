================================================================================

DOCUMENTACIÓN TÉCNICA — ETL ESTÁNDAR COVERMANAGER -> BREVO

Proyecto: ETL-Cover-Brevo

Fecha: 23 de diciembre de 2026

================================================================================



1. OBJETIVO Y ARQUITECTURA

--------------------------------------------------------------------------------

Este repositorio unifica en un único motor modular las tres fases de

sincronización entre CoverManager y Brevo (anteriormente separadas en

servicios independientes para MJSR):



  1) Contactos (jobs/sync_contacts.py):

     Sincronización de cartera, deduplicación por ext_id / teléfono / email,

     fusión por coincidencia de nombre ante conflictos de SMS y aplicación de

     reglas RGPD.



  2) Reservas (jobs/sync_reservations.py):

     Descarga por rangos de fechas (chunks), creación/vinculación del contacto

     y alta de reservas como Companies en Brevo (con limpieza previa de franja

     en modo "update" y borrado en modo "delete").



  3) Métricas RFM (jobs/calc_rfm.py):

     Recálculo dinámico de visitas totales, última visita, frecuencia (12M y

     45D) y ventanas por restaurante a partir de las reservas vinculadas.



Toda la configuración específica de cada cliente (slugs de restaurantes, mapeo

de atributos, ciclos RFM, unidades de negocio y reglas RGPD) vive aislada en:

  clients/<client_id>.yaml



No existen credenciales ni lógica de negocio hardcodeada en el código Python.





2. ESTRUCTURA DEL REPOSITORIO

--------------------------------------------------------------------------------

ETL-Cover-Brevo/

├── main.py                      # Entry point HTTP único (Cloud Run Functions)

├── requirements.txt             # Dependencias Python

├── .env.example                 # Plantilla de variables para entorno local

├── .gitignore                   # Exclusión de .env, .venv, __pycache__, etc.

├── README.md                    # Guía rápida de uso y despliegue

├── DOCUMENTACION.md             # Documentación técnica en Markdown

├── DOCUMENTACION.txt            # Documentación técnica en texto plano

├── core/

│   ├── __init__.py

│   ├── config_loader.py         # Carga de clients/{client_id}.yaml

│   ├── secrets.py               # Lectura desde Secret Manager (fallback local)

│   ├── pipeline.py              # Orquestador (audit, dry_run, all/step)

│   ├── rgpd.py                  # Reglas RGPD (bajas inmutables y origen)

│   └── logger.py                # Logs estructurados JSON para Cloud Logging

├── connectors/

│   ├── __init__.py

│   ├── sources/

│   │   ├── __init__.py

│   │   ├── covermanager.py      # Conector CoverManager activo

│   │   ├── mews.py              # Placeholder futuro PMS hotelero

│   │   └── sheets.py            # Placeholder futuro históricos / Sheets

│   └── destinations/

│       ├── __init__.py

│       └── brevo.py             # Cliente Brevo unificado

├── jobs/

│   ├── __init__.py

│   ├── audit_schema.py          # Validación previa de esquema en Brevo

│   ├── sync_contacts.py         # Fase 1: Contactos + RGPD + dry_run

│   ├── sync_reservations.py     # Fase 2: Reservas -> Companies + dry_run

│   └── calc_rfm.py              # Fase 3: Métricas RFM + dry_run

└── clients/

    ├── _template.yaml           # Plantilla estándar

    ├── mjsr.yaml                # Configuración MJSR (5 restaurantes)

    └── puerto_sherry.yaml       # Configuración base multi-unidad





3. CONFIGURACIÓN POR CLIENTE (clients/<client_id>.yaml)

--------------------------------------------------------------------------------

Bloques principales:

  - client_id: Identificador único del cliente.

  - secrets: Nombres en Secret Manager (covermanager, brevo).

  - pipeline: Activa/desactiva fases (contacts, reservations, rfm).

  - rgpd: preserve_blacklists, preserve_original_source, first_source_field,

          last_source_field.

  - defaults: phone_prefix, restaurant_id, search_customer_in_cover.

  - business_units: Unidades de negocio (ej. Hotel, Suite Marina, Eventos,

                    Club Náutico, Restauración).

  - restaurants: Lista con id, cover_slug, brevo_key, aliases, rfm_cycle_days

                 y rfm_suffix.

  - contacts: source_name y field_mapping hacia atributos de Brevo.

  - reservations: chunk_size_days y attribute_mapping hacia Companies.

  - rfm: enabled y general_windows_days.





4. GESTIÓN DE SECRETOS (core/secrets.py)

--------------------------------------------------------------------------------

  1) Primero busca una variable de entorno local con el nombre del secreto en

     mayúsculas y guiones bajos:

     Ejemplo: sm-mjsr-brevo-api  ->  SM_MJSR_BREVO_API

  2) Si no existe en local, lee la versión "latest" desde Google Cloud Secret

     Manager utilizando la variable de entorno GCP_PROJECT.





5. REGLAS RGPD Y TRAZABILIDAD (core/rgpd.py)

--------------------------------------------------------------------------------

  - Bajas inmutables (preserve_blacklists: true):

    Si un contacto en Brevo tiene emailBlacklisted=true o smsBlacklisted=true,

    la ETL nunca lo reactiva a false aunque en CoverManager entre con opt-in.



  - Origen inicial (preserve_original_source: true):

    PRIMER_ORIGEN solo se rellena si está vacío; el origen de la interacción

    más reciente se actualiza siempre en ULTIMO_ORIGEN.





6. PRUEBAS EN LOCAL (POWERSHELL)

--------------------------------------------------------------------------------

  python -m venv .venv

  .\.venv\Scripts\Activate.ps1

  pip install -r requirements.txt



  $env:SM_MJSR_COVERMANAGER_API = "tu_api_key_de_cover"

  $env:SM_MJSR_BREVO_API = "tu_api_key_de_brevo"



  # Prueba de auditoría de esquema (no escribe en Brevo):

  python -c "import flask; from main import cover_to_brevo_etl; app=flask.Flask(__name__); ctx=app.test_request_context('/?client_id=mjsr&step=audit'); ctx.push(); resp, code = cover_to_brevo_etl(flask.request); print(code, resp.get_data(as_text=True))"





7. MODOS DE EJECUCIÓN Y PAYLOADS (HTTP / CLOUD SCHEDULER)

--------------------------------------------------------------------------------

  - Auditoría de esquema (no escribe nada):

    {"client_id": "mjsr", "step": "audit"}



  - Simulación completa sin escritura (dry_run):

    {"client_id": "mjsr", "step": "all", "mode": "dry_run", "limit": 5}



  - Ejecución completa real:

    {"client_id": "mjsr", "step": "all", "mode": "update", "today": 0, "yesterday": 1}



  - Solo Contactos:

    {"client_id": "mjsr", "step": "contacts", "mode": "sync", "page": 0, "limit": 50}



  - Solo Reservas:

    {"client_id": "mjsr", "step": "reservations", "mode": "update", "today": 0, "yesterday": 1}



  - Solo RFM:

    {"client_id": "mjsr", "step": "rfm", "batch_size": 1000, "start_offset": 0}





8. ONBOARDING DE UN NUEVO CLIENTE

--------------------------------------------------------------------------------

  1) Duplicar clients/_template.yaml como clients/<client_id>.yaml y completar

     los datos del cliente.

  2) Crear en Google Cloud Secret Manager:

       - sm-<client_id>-covermanager-api

       - sm-<client_id>-brevo-api

  3) Verificar que la Service Account de la Cloud Function tenga el rol:

       Secret Manager Secret Accessor

  4) Ejecutar step="audit" para comprobar que no faltan atributos en Brevo.

  5) Ejecutar mode="dry_run" para validar el volumen y comportamiento sin

     modificar registros reales.

  6) Crear el job en Cloud Scheduler apuntando a la misma URL de la función.





9. DESPLIEGUE EN GOOGLE CLOUD RUN FUNCTIONS (GEN 2)

--------------------------------------------------------------------------------

  gcloud functions deploy cover-to-brevo-etl \

    --gen2 \

    --runtime=python311 \

    --region=europe-southwest1 \

    --source=. \

    --entry-point=cover_to_brevo_etl \

    --trigger-http \

    --timeout=540s \

    --memory=512Mi \

    --set-env-vars=GCP_PROJECT=sidn-customer-intelligence





10. MONITORIZACIÓN Y LOGS

--------------------------------------------------------------------------------

Todos los eventos se emiten en JSON estructurado (core/logger.py) para facilitar

filtros, métricas y alertas en Cloud Logging:

  - pipeline_start / pipeline_end (client_id, mode, step, duration_ms)

  - step_error (severidad ERROR cuando falla una fase concreta)

  - pipeline_fatal_error (severidad ERROR ante fallos críticos de config/secretos)

================================================================================