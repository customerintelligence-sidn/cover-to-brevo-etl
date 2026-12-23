import time
from datetime import datetime, timedelta


def _calc_metrics(empresas, config):
    now = datetime.now()
    hace_365 = now - timedelta(days=365)
    hace_45 = now - timedelta(days=45)
    restaurants = config.get("restaurants", [])

    alias_map = {}
    metrics = {
        "VISITAS_TOTALES": len(empresas) if empresas else 0,
        "VISITAS_12M": 0,
        "FRECUENCIA_12M": 0,
        "FECHA_ULTIMA_RESERVA": "",
        "VISITAS_45D": 0,
        "FRECUENCIA_45D": 0,
    }
    for rest in restaurants:
        s = rest["rfm_suffix"]
        metrics[f"VISITAS_45D_{s}"] = 0
        metrics[f"VISITAS_CICLO_{s}"] = 0
        for alias in rest.get("aliases", []):
            alias_map[alias.lower().strip()] = rest

    ultima_fecha = None
    ultimo_rest_id = None

    for emp in empresas or []:
        attrs = emp.get("attributes", {})
        f_str = attrs.get("fecha")
        if not f_str:
            continue
        try:
            f_obj = datetime.strptime(str(f_str)[:10], "%Y-%m-%d")
        except ValueError:
            continue
        if f_obj > now:
            continue

        r_raw = attrs.get("restaurante")
        r_key = str(r_raw[0] if isinstance(r_raw, list) and r_raw else (r_raw or "")).lower().strip()
        rest_obj = alias_map.get(r_key)

        if not ultima_fecha or f_obj > ultima_fecha:
            ultima_fecha = f_obj
            ultimo_rest_id = rest_obj["id"] if rest_obj else None

        if f_obj >= hace_365:
            metrics["VISITAS_12M"] += 1
        if f_obj >= hace_45:
            metrics["VISITAS_45D"] += 1
            if rest_obj:
                metrics[f"VISITAS_45D_{rest_obj['rfm_suffix']}"] += 1
        if rest_obj and f_obj >= (now - timedelta(days=rest_obj["rfm_cycle_days"])):
            metrics[f"VISITAS_CICLO_{rest_obj['rfm_suffix']}"] += 1

    metrics["FRECUENCIA_12M"] = round(365.0 / metrics["VISITAS_12M"], 2) if metrics["VISITAS_12M"] > 0 else 0
    metrics["FRECUENCIA_45D"] = round(45.0 / metrics["VISITAS_45D"], 2) if metrics["VISITAS_45D"] > 0 else 0
    metrics["FECHA_ULTIMA_RESERVA"] = ultima_fecha.strftime("%Y-%m-%d") if ultima_fecha else ""
    if ultimo_rest_id is not None:
        metrics["ULTIMO_RESTAURANTE_VISITADO"] = ultimo_rest_id
    return metrics


def run_calc_rfm(brevo, config, args, body):
    mode = (args.get("mode") or body.get("mode") or "sync").lower()
    dry_run = mode == "dry_run"
    batch_size = int(args.get("batch_size") or body.get("batch_size") or 1000)
    offset = int(args.get("start_offset") or body.get("start_offset") or 0)
    stats = {
        "dry_run": dry_run,
        "revisados": 0,
        "actualizados": 0,
        "would_update": 0,
        "sin_reservas": 0,
        "errores": [],
    }

    while stats["revisados"] < batch_size:
        limit = min(50, batch_size - stats["revisados"])
        contactos = brevo.list_contacts(limit=limit, offset=offset)
        if not contactos:
            break
        for c in contactos:
            cid = c.get("id")
            if not cid:
                continue
            empresas = brevo.get_linked_companies(cid)
            if not empresas:
                stats["sin_reservas"] += 1
            if dry_run:
                stats["would_update"] += 1
                continue
            ok, msg = brevo.update_contact(cid, _calc_metrics(empresas, config))
            if ok:
                stats["actualizados"] += 1
            else:
                stats["errores"].append(f"Err Upd {cid}: {msg}")
        stats["revisados"] += len(contactos)
        offset += limit
        time.sleep(0.5)

    return stats