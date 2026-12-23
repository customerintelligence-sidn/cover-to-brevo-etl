from logging import config
import time
from core.logger import log_event
from jobs.audit_schema import run_audit_schema
from jobs.sync_contacts import run_sync_contacts
from jobs.sync_reservations import run_sync_reservations
from jobs.calc_rfm import run_calc_rfm

def run_full_pipeline(cover, brevo, config: dict, args: dict, body: dict) -> dict:
    start_ts = time.time()
    client_id = config.get("client_id") or config.get("project_name")
    steps_cfg = config.get("pipeline", {})
    requested_step = (args.get("step") or body.get("step") or "all").lower()
    mode = (args.get("mode") or body.get("mode") or "sync").lower()

    results = {
        "client_id": client_id,
        "mode": mode,
        "step_executed": requested_step,
        "audit": None,
        "contacts": None,
        "reservations": None,
        "rfm": None,
    }

    log_event("pipeline_start", client_id, mode=mode, step=requested_step)

    # Modo auditoría: solo comprueba esquema en Brevo sin tocar registros
    if requested_step == "audit" or mode == "audit":
        results["audit"] = run_audit_schema(brevo, config)
        duration_ms = int((time.time() - start_ts) * 1000)
        log_event("pipeline_end", client_id, duration_ms=duration_ms, audit_status=results["audit"]["status"])
        return results

    # 1. CONTACTOS
    if requested_step in ("all", "contacts") and steps_cfg.get("contacts", True):
        try:
            results["contacts"] = run_sync_contacts(cover, brevo, config, args, body)
        except Exception as e:
            log_event("step_error", client_id, level="ERROR", step="contacts", error=str(e))
            results["contacts"] = {"status": "error", "error": str(e)}

    # 2. RESERVAS
    if requested_step in ("all", "reservations") and steps_cfg.get("reservations", True):
        try:
            results["reservations"] = run_sync_reservations(cover, brevo, config, args, body)
        except Exception as e:
            log_event("step_error", client_id, level="ERROR", step="reservations", error=str(e))
            results["reservations"] = {"status": "error", "error": str(e)}

    # 3. MÉTRICAS RFM
    if requested_step in ("all", "rfm") and steps_cfg.get("rfm", config.get("rfm", {}).get("enabled", False)):
        try:
            results["rfm"] = run_calc_rfm(brevo, config, args, body)
        except Exception as e:
            log_event("step_error", client_id, level="ERROR", step="rfm", error=str(e))
            results["rfm"] = {"status": "error", "error": str(e)}

    duration_ms = int((time.time() - start_ts) * 1000)
    log_event("pipeline_end", client_id, duration_ms=duration_ms, mode=mode, step=requested_step)
    return results