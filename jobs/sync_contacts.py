import re
from core.rgpd import apply_rgpd_rules


def _names_match(c_first, c_last, b_first, b_last):
    c_full = re.sub(" +", " ", f"{c_first} {c_last}".lower().strip())
    b_full = re.sub(" +", " ", f"{b_first} {b_last}".lower().strip())
    if not c_full and not b_full:
        return False
    if c_full and b_full and (c_full in b_full or b_full in c_full):
        return True
    return bool(c_first and b_first and c_first.lower().strip() == b_first.lower().strip())


def _is_duplicate_error(msg):
    if isinstance(msg, dict) and msg.get("code") == "duplicate_parameter":
        return True
    return isinstance(msg, str) and "duplicate_parameter" in msg


def run_sync_contacts(cover, brevo, config, args, body):
    defaults = config.get("defaults", {})
    contacts_cfg = config.get("contacts", {})
    fm = contacts_cfg.get("field_mapping", {})
    rgpd_cfg = config.get("rgpd", {})
    source_name = contacts_cfg.get("source_name", "covermanager")

    restaurant_id = args.get("restaurant_id") or body.get("restaurant_id") or defaults.get("restaurant_id")
    mode = (args.get("mode") or body.get("mode") or "sync").lower()
    dry_run = mode == "dry_run"
    page = int(args.get("page") or body.get("page") or 0)
    limit = int(args.get("limit") or body.get("limit") or 50)
    start_index = int(args.get("start_index") or body.get("start_index") or 0)
    default_prefix = str(defaults.get("phone_prefix", "34")).replace("+", "").strip()

    clients_page = cover.get_clients_page(restaurant_id, page=page)
    if mode == "info":
        return {
            "mode": "info",
            "brevo_attributes": brevo.get_contact_attributes(),
            "cover_raw_sample": clients_page[start_index : start_index + limit] if clients_page else [],
        }

    if not clients_page:
        return {"status": "No clients found", "page": page}

    clients_slice = clients_page[start_index : start_index + limit]
    stats = {
        "dry_run": dry_run,
        "slice": {"page": page, "processed": len(clients_slice)},
        "updated": 0,
        "created": 0,
        "would_update": 0,
        "would_create": 0,
        "merged_by_name": 0,
        "conflicts": 0,
        "errors": [],
    }

    for client in clients_slice:
        try:
            c_email = client.get("email")
            c_phone_raw = str(client.get("phone", "")).replace(" ", "").replace("-", "")
            c_prefix = str(client.get("int_call_code", default_prefix)).replace("+", "").strip() or default_prefix
            if not c_phone_raw and not c_email:
                continue

            phone_real = f"+{c_prefix}{c_phone_raw}" if c_phone_raw else None
            c_fname = client.get("first_name", "")
            c_lname = client.get("last_name", "")
            cover_optin = str(client.get("subscribe_newsletter", "0")) == "1"

            attrs = {
                fm.get("first_name", "NOMBRE"): c_fname,
                fm.get("last_name", "APELLIDOS"): c_lname,
                fm.get("language", "IDIOMA"): client.get("language", ""),
                fm.get("country", "PAIS"): client.get("country", ""),
                fm.get("id_client", "EXT_ID"): client.get("id_client", ""),
                fm.get("optin_flag", "OPTIN_COVERMANAGER"): "1" if cover_optin else "0",
            }

            match = brevo.check_contact_exists(phone_to_search=phone_real, email_to_search=c_email)
            attrs, email_bl, sms_bl = apply_rgpd_rules(
                attrs=attrs,
                cover_optin=cover_optin,
                existing_contact=match,
                source_name=source_name,
                rgpd_cfg=rgpd_cfg,
            )

            if match:
                if dry_run:
                    stats["would_update"] += 1
                    continue

                phone_to_set = phone_real if match["match_type"] == "email" else None
                ok, msg = brevo.update_contact(
                    match["id"],
                    attrs,
                    email=c_email,
                    new_phone=phone_to_set,
                    email_blacklisted=email_bl,
                    sms_blacklisted=sms_bl,
                )
                if ok:
                    stats["updated"] += 1
                elif _is_duplicate_error(msg) and phone_to_set:
                    hogger = brevo.check_contact_exists(phone_to_search=phone_to_set)
                    if hogger and _names_match(
                        c_fname,
                        c_lname,
                        hogger["attributes"].get("NOMBRE", ""),
                        hogger["attributes"].get("APELLIDOS", ""),
                    ):
                        brevo.update_contact(
                            hogger["id"],
                            attrs,
                            email=c_email,
                            email_blacklisted=email_bl,
                            sms_blacklisted=sms_bl,
                        )
                        stats["merged_by_name"] += 1
                    else:
                        stats["conflicts"] += 1
                else:
                    stats["errors"].append(f"Err Upd {match['id']}: {msg}")
            else:
                if dry_run:
                    stats["would_create"] += 1
                    continue

                ok, res = brevo.create_contact(
                    c_email,
                    attrs,
                    phone=phone_real,
                    email_blacklisted=email_bl,
                    sms_blacklisted=sms_bl,
                )
                if ok:
                    stats["created"] += 1
                else:
                    stats["errors"].append(f"Err New {c_email}: {res}")
        except Exception as e:
            stats["errors"].append(f"Crit: {str(e)}")

    return stats