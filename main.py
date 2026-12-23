import os
import logging
from flask import jsonify
from core.logger import setup_logger, log_event
from core.config_loader import load_client_config
from core.secrets import get_secret
from core.pipeline import run_full_pipeline
from connectors.sources.covermanager import CoverManagerClient
from connectors.destinations.brevo import BrevoClient

setup_logger()


def resolve_secret(secret_name: str) -> str:
    """Usa variable de entorno como fallback temporal si no hay permiso en Secret Manager."""
    env_key = secret_name.upper().replace("-", "_")
    env_val = os.getenv(env_key)
    if env_val:
        return env_val
    return get_secret(secret_name)


def cover_to_brevo_etl(request):
    args = request.args or {}
    body = request.get_json(silent=True) or {}

    project_name = (
        args.get("project_name")
        or body.get("project_name")
        or os.getenv("PROJECT_NAME")
    )
    if not project_name:
        return jsonify({"error": "Falta el parámetro obligatorio 'project_name'."}), 400

    try:
        config = load_client_config(project_name)
        brevo_key = resolve_secret(config["secrets"]["brevo"])
        cover_key = resolve_secret(config["secrets"]["covermanager"])

        brevo = BrevoClient(brevo_key, config)
        cover = CoverManagerClient(cover_key)

        summary = run_full_pipeline(cover, brevo, config, args, body)
        return jsonify(summary), 200

    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 404
    except Exception as e:
        log_event("pipeline_fatal_error", project_name, level="ERROR", error=str(e))
        logging.exception(f"Fallo crítico en ETL Cover->Brevo para '{project_name}': {e}")
        return jsonify({"error": str(e)}), 500