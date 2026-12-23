from datetime import datetime, timedelta


def _daterange_chunks(start_date, end_date, chunk_size=10):
    current = start_date
    while current <= end_date:
        chunk_end = min(current + timedelta(days=chunk_size - 1), end_date)
        yield current, chunk_end
        current += timedelta(days=chunk_size)


def run_sync_reservations(cover, brevo, config, args, body):
    mode = (args.get("mode") or body.get("mode") or "update").lower()
    dry_run = mode == "dry_run"
    raw_filter = args.get("restaurant_id") or body.get("restaurant_id")
    filtro_rest = brevo.normalize_restaurant_key(raw_filter) if raw_filter else None

    offset_today = int(args.get("today") or body.get("today") or 0)
    offset_yesterday = int(args.get("yesterday") or body.get("yesterday") or 1)
    dt_end = datetime.now() - timedelta(days=offset_today)
    dt_start = datetime.now() - timedelta(days=offset_yesterday)
    start_str, end_str = dt_start.strftime("%Y-%m-%d"), dt_end.strftime("%Y-%m-%d")

    if mode == "delete":
        deleted = brevo.delete_companies_by_date_range(start_str, end_str)
        return {
            "status": "success",
            "deleted_count": deleted,
            "start_date": start_str,
            "end_date": end_str,
        }

    if mode == "update":
        brevo.delete_companies_by_date_range(start_str, end_str)

    chunk_size = config.get("reservations", {}).get("chunk_size_days", 10)
    search_cover_customer = config.get("defaults", {}).get("search_customer_in_cover", False)
    restaurants = [r["cover_slug"] for r in config.get("restaurants", [])]

    stats = {
        "dry_run": dry_run,
        "processed": 0,
        "would_process": 0,
        "failed": 0,
        "errors": [],
        "details_by_restaurant": {},
    }
    seen_ids = set()

    for rest_slug in restaurants:
        stats["details_by_restaurant"][rest_slug] = {"fetched": 0, "processed": 0}
        for c_start, c_end in _daterange_chunks(dt_start, dt_end, chunk_size=chunk_size):
            reservas = cover.get_reservations(
                rest_slug, c_start.strftime("%Y-%m-%d"), c_end.strftime("%Y-%m-%d")
            )
            if not reservas:
                continue
            stats["details_by_restaurant"][rest_slug]["fetched"] += len(reservas)

            for r in reservas:
                if filtro_rest and brevo.normalize_restaurant_key(r.get("restaurant")) != filtro_rest:
                    continue
                res_id = r.get("id_reserv") or r.get("id")
                if not res_id or res_id in seen_ids:
                    continue
                seen_ids.add(res_id)

                if dry_run:
                    stats["would_process"] += 1
                    continue

                phone_raw = r.get("telefono") or r.get("phone")
                email_raw = r.get("email")
                ext_id = None
                if search_cover_customer:
                    cust = cover.get_customer_details(rest_slug, phone=phone_raw, email=email_raw)
                    ext_id = cust.get("id") if cust else None

                contact_id = brevo.upsert_contact_simple({
                    "email": email_raw,
                    "first_name": r.get("first_name"),
                    "last_name": r.get("last_name"),
                    "phone": phone_raw,
                    "ext_id": ext_id,
                })

                ok, msg = brevo.insert_company(contact_id, r)
                if ok:
                    stats["processed"] += 1
                    stats["details_by_restaurant"][rest_slug]["processed"] += 1
                else:
                    stats["failed"] += 1
                    stats["errors"].append(f"Reserva {res_id}: {msg}")

    return stats