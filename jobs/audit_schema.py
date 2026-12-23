def run_audit_schema(brevo, config: dict) -> dict:
    """
    Compara los atributos esperados en client.yaml contra el esquema real de Brevo.
    No escribe ni modifica ningún dato.
    """
    contact_attrs_resp = brevo.get_contact_attributes()
    existing_contact_attrs = {
        item.get("name")
        for item in contact_attrs_resp.get("attributes", [])
        if isinstance(contact_attrs_resp, dict)
    }

    expected_contact_attrs = set(config.get("contacts", {}).get("field_mapping", {}).values())
    rgpd_cfg = config.get("rgpd", {})
    if rgpd_cfg.get("first_source_field"):
        expected_contact_attrs.add(rgpd_cfg["first_source_field"])
    if rgpd_cfg.get("last_source_field"):
        expected_contact_attrs.add(rgpd_cfg["last_source_field"])

    company_schema = brevo._get_schema() or []
    existing_company_attrs = {item.get("internalName") for item in company_schema}
    expected_company_attrs = {
        rule["name"] for rule in config.get("reservations", {}).get("attribute_mapping", [])
    }

    missing_contact = sorted(expected_contact_attrs - existing_contact_attrs)
    missing_company = sorted(expected_company_attrs - existing_company_attrs)

    return {
        "status": "ok" if not missing_contact and not missing_company else "warning",
        "contacts_attributes": {
            "expected": len(expected_contact_attrs),
            "missing_in_brevo": missing_contact,
        },
        "companies_attributes": {
            "expected": len(expected_company_attrs),
            "missing_in_brevo": missing_company,
        },
    }