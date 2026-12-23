def apply_rgpd_rules(
    attrs: dict,
    cover_optin: bool,
    existing_contact: dict | None,
    source_name: str,
    rgpd_cfg: dict,
) -> tuple[dict, bool, bool]:
    """
    Aplica las reglas RGPD estándar antes de escribir en Brevo:
    1) Nunca reactiva bajas (emailBlacklisted / smsBlacklisted).
    2) Conserva el origen inicial (primer_origen) y actualiza ultimo_origen.
    """
    preserve_blacklists = rgpd_cfg.get("preserve_blacklists", True)
    preserve_original_source = rgpd_cfg.get("preserve_original_source", True)
    first_source_field = rgpd_cfg.get("first_source_field", "PRIMER_ORIGEN")
    last_source_field = rgpd_cfg.get("last_source_field", "ULTIMO_ORIGEN")

    cover_blacklisted = not cover_optin

    if existing_contact:
        existing_email_bl = bool(existing_contact.get("email_blacklisted", False))
        existing_sms_bl = bool(existing_contact.get("sms_blacklisted", False))
        existing_attrs = existing_contact.get("attributes") or {}

        if preserve_blacklists:
            email_bl = cover_blacklisted or existing_email_bl
            sms_bl = cover_blacklisted or existing_sms_bl
        else:
            email_bl = cover_blacklisted
            sms_bl = cover_blacklisted

        if preserve_original_source:
            if not existing_attrs.get(first_source_field):
                attrs[first_source_field] = source_name
        else:
            attrs[first_source_field] = source_name
    else:
        email_bl = cover_blacklisted
        sms_bl = cover_blacklisted
        attrs[first_source_field] = source_name

    attrs[last_source_field] = source_name
    return attrs, email_bl, sms_bl