import logging
import urllib.parse
from datetime import datetime
import requests


class BrevoClient:
    def __init__(self, api_key: str, client_config: dict):
        self.api_key = api_key
        self.config = client_config
        self.base_url = "https://api.brevo.com/v3"
        self.headers = {
            "accept": "application/json",
            "content-type": "application/json",
            "api-key": self.api_key,
        }
        self.schema_cache = None

    def _parse_error(self, response):
        try:
            return response.json()
        except Exception:
            return {"message": response.text or f"Status {response.status_code}"}

    # --- CONTACTOS ---
    def get_contact_attributes(self):
        try:
            r = requests.get(f"{self.base_url}/contacts/attributes", headers=self.headers, timeout=30)
            return r.json() if r.status_code == 200 else {"error": self._parse_error(r)}
        except Exception as e:
            return {"error": str(e)}

    def list_contacts(self, limit=50, offset=0) -> list:
        url = f"{self.base_url}/contacts?limit={limit}&offset={offset}"
        try:
            r = requests.get(url, headers=self.headers, timeout=30)
            return r.json().get("contacts", []) if r.status_code == 200 else []
        except Exception as e:
            logging.error(f"Error listando contactos Brevo: {e}")
            return []

    def check_contact_exists(self, phone_to_search=None, email_to_search=None, ext_id=None):
        lookups = []
        if ext_id:
            lookups.append(("ext_id", f"{urllib.parse.quote(str(ext_id))}?identifierType=ext_id"))
        if phone_to_search:
            lookups.append(("phone", f"{urllib.parse.quote(str(phone_to_search))}?identifierType=phone_id"))
        if email_to_search:
            lookups.append(("email", urllib.parse.quote(str(email_to_search).strip())))

        for match_type, path in lookups:
            try:
                r = requests.get(f"{self.base_url}/contacts/{path}", headers=self.headers, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    return {
                        "exists": True,
                        "id": data.get("id"),
                        "email": data.get("email"),
                        "attributes": data.get("attributes", {}),
                        "email_blacklisted": data.get("emailBlacklisted", False),
                        "sms_blacklisted": data.get("smsBlacklisted", False),
                        "match_type": match_type,
                    }
            except Exception:
                continue
        return None

    def create_contact(
        self,
        email,
        attributes,
        phone=None,
        ext_id=None,
        list_ids=None,
        email_blacklisted=None,
        sms_blacklisted=None,
    ):
        payload = {"attributes": dict(attributes or {}), "updateEnabled": True}
        if email:
            payload["email"] = email
        if phone:
            payload["attributes"]["SMS"] = phone
        if ext_id:
            payload["ext_id"] = str(ext_id)
        if list_ids:
            payload["listIds"] = list_ids
        if email_blacklisted is not None:
            payload["emailBlacklisted"] = email_blacklisted
        if sms_blacklisted is not None:
            payload["smsBlacklisted"] = sms_blacklisted

        try:
            r = requests.post(f"{self.base_url}/contacts", json=payload, headers=self.headers, timeout=30)
            if r.status_code in (200, 201, 204):
                cid = r.json().get("id") if r.content else None
                return True, cid

            err_dict = self._parse_error(r)
            if phone and any(k in str(err_dict).lower() for k in ("invalid", "mobile")):
                payload["attributes"].pop("SMS", None)
                r2 = requests.post(f"{self.base_url}/contacts", json=payload, headers=self.headers, timeout=30)
                if r2.status_code in (200, 201, 204):
                    return True, (r2.json().get("id") if r2.content else None)
                return False, self._parse_error(r2)

            return False, err_dict
        except Exception as e:
            return False, str(e)

    def update_contact(
        self,
        brevo_id,
        attributes,
        email=None,
        new_phone=None,
        list_ids=None,
        unlink_list_ids=None,
        email_blacklisted=None,
        sms_blacklisted=None,
    ):
        payload = {"attributes": dict(attributes or {})}
        if email:
            payload["email"] = email
        if new_phone:
            payload["attributes"]["SMS"] = new_phone
        if list_ids:
            payload["listIds"] = list_ids
        if unlink_list_ids:
            payload["unlinkListIds"] = unlink_list_ids
        if email_blacklisted is not None:
            payload["emailBlacklisted"] = email_blacklisted
        if sms_blacklisted is not None:
            payload["smsBlacklisted"] = sms_blacklisted

        try:
            r = requests.put(f"{self.base_url}/contacts/{int(brevo_id)}", json=payload, headers=self.headers, timeout=30)
            if r.status_code in (200, 204):
                return True, "Updated"
            return False, self._parse_error(r)
        except Exception as e:
            return False, str(e)

    def upsert_contact_simple(self, data: dict):
        prefix = self.config.get("defaults", {}).get("phone_prefix", "34")
        raw_phone = data.get("phone")
        clean_phone = None
        if raw_phone:
            p = str(raw_phone).strip().replace(" ", "").replace("-", "")
            clean_phone = p if p.startswith("+") else f"+{prefix}{p}"

        existing = self.check_contact_exists(
            ext_id=data.get("ext_id"),
            phone_to_search=clean_phone,
            email_to_search=data.get("email"),
        )
        if existing:
            return existing["id"]

        if not clean_phone and not data.get("email"):
            return None

        fm = self.config.get("contacts", {}).get("field_mapping", {})
        attrs = {
            fm.get("first_name", "NOMBRE"): data.get("first_name", ""),
            fm.get("last_name", "APELLIDOS"): data.get("last_name", ""),
        }
        ok, cid = self.create_contact(
            email=data.get("email"),
            attributes=attrs,
            phone=clean_phone,
            ext_id=data.get("ext_id"),
        )
        if ok and cid:
            return cid
        if ok and not cid:
            retry = self.check_contact_exists(phone_to_search=clean_phone, email_to_search=data.get("email"))
            return retry["id"] if retry else None
        return None

    # --- EMPRESAS / RESERVAS ---
    def get_linked_companies(self, contact_id: int) -> list:
        try:
            r = requests.get(
                f"{self.base_url}/companies?linkedContactsIds={int(contact_id)}",
                headers=self.headers,
                timeout=30,
            )
            return r.json().get("items", []) if r.status_code == 200 else []
        except Exception:
            return []

    def _get_schema(self):
        if self.schema_cache is not None:
            return self.schema_cache
        try:
            r = requests.get(f"{self.base_url}/crm/attributes/companies", headers=self.headers, timeout=30)
            if r.status_code == 200:
                self.schema_cache = r.json()
                return self.schema_cache
        except Exception:
            pass
        return []

    def _get_attr_internal_name(self, simple_name: str) -> str:
        for item in self._get_schema():
            if simple_name.lower() in (item.get("internalName", "").lower(), item.get("label", "").lower()):
                return item.get("internalName")
        return simple_name

    def normalize_restaurant_key(self, raw_val: str) -> str:
        if not raw_val:
            return ""
        val_lower = str(raw_val).strip().lower()
        for rest in self.config.get("restaurants", []):
            if val_lower == rest["brevo_key"].lower() or val_lower == rest["cover_slug"].lower():
                return rest["brevo_key"]
            if any(alias.lower() in val_lower for alias in rest.get("aliases", [])):
                return rest["brevo_key"]
        return str(raw_val).strip()

    def _map_reservation_attributes(self, reservation: dict) -> dict:
        final_attrs = {}
        mapping = self.config.get("reservations", {}).get("attribute_mapping", [])
        for rule in mapping:
            brevo_name = rule["name"]
            cover_name = rule["cover_name"]
            raw_val = (
                (reservation.get("id_reserv") or reservation.get("id"))
                if cover_name == "id"
                else reservation.get(cover_name)
            )
            if raw_val is None or str(raw_val).strip() == "":
                continue
            val_str = str(raw_val).strip()
            val_lower = val_str.lower()

            if brevo_name == "restaurante":
                final_attrs[brevo_name] = [self.normalize_restaurant_key(val_str)]
            elif brevo_name == "fecha":
                clean_date = val_str.split(" ")[0]
                parsed = None
                for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
                    try:
                        parsed = datetime.strptime(clean_date, fmt).strftime("%Y-%m-%d")
                        break
                    except ValueError:
                        continue
                final_attrs[brevo_name] = parsed or clean_date
            elif brevo_name == "turno":
                final_attrs[brevo_name] = "comida" if "comida" in val_lower else "cena"
            elif brevo_name == "tipo":
                final_attrs[brevo_name] = (
                    "pol_tica" if "pol" in val_lower else ("ticket" if "ticket" in val_lower else "normal")
                )
            elif brevo_name == "proviene_de":
                final_attrs[brevo_name] = (
                    "app_movil" if "app" in val_lower else ("walk_in" if "walk" in val_lower else val_lower.replace("-", "_"))
                )
            elif brevo_name == "es_grupo":
                final_attrs[brevo_name] = val_lower in ("yes", "si", "true", "1")
            elif brevo_name == "origen":
                final_attrs[brevo_name] = val_lower
            else:
                final_attrs[brevo_name] = val_str
        return final_attrs

    def _validate_company_payload(self, attributes: dict):
        schema = self._get_schema()
        if not schema:
            return True, None
        for attr_name, value in attributes.items():
            definition = next((item for item in schema if item.get("internalName") == attr_name), None)
            if definition and definition.get("attributeTypeName") in ("single-select", "multiple-choice", "category"):
                valid_keys = [
                    str(opt.get("key")) for opt in definition.get("attributeOptions", []) if opt.get("key") is not None
                ]
                for v in (value if isinstance(value, list) else [value]):
                    if str(v) not in valid_keys:
                        return False, f"Atributo '{attr_name}' inválido: '{v}'. Esperados: {valid_keys}"
        return True, None

    def insert_company(self, contact_id, reservation: dict):
        res_id = reservation.get("id_reserv") or reservation.get("id")
        if not res_id:
            return False, "Falta ID"
        attrs = self._map_reservation_attributes(reservation)
        ok, err = self._validate_company_payload(attrs)
        if not ok:
            return False, err

        try:
            r = requests.post(
                f"{self.base_url}/companies",
                json={"name": str(res_id), "attributes": attrs},
                headers=self.headers,
                timeout=30,
            )
            if r.status_code not in (200, 201):
                return False, f"Create Error: {r.text}"
            company_id = r.json().get("id")
            if company_id and contact_id:
                requests.patch(
                    f"{self.base_url}/companies/link-unlink/{company_id}",
                    json={"linkContactIds": [int(contact_id)]},
                    headers=self.headers,
                    timeout=30,
                )
            return True, "OK"
        except Exception as e:
            return False, str(e)

    def delete_companies_by_date_range(self, start_date: str, end_date: str) -> int:
        fecha_attr = self._get_attr_internal_name("fecha")
        page, limit, deleted = 1, 500, 0
        while True:
            r = requests.get(
                f"{self.base_url}/companies", headers=self.headers, params={"limit": limit, "page": page}, timeout=30
            )
            if r.status_code != 200:
                break
            items = r.json().get("items", [])
            if not items:
                break
            for item in items:
                raw_date = item.get("attributes", {}).get(fecha_attr)
                if not raw_date:
                    continue
                res_date = str(raw_date).split("T")[0].split(" ")[0]
                if start_date <= res_date <= end_date:
                    dr = requests.delete(f"{self.base_url}/companies/{item['id']}", headers=self.headers, timeout=30)
                    if dr.status_code in (200, 204):
                        deleted += 1
            if len(items) < limit:
                break
            page += 1
        return deleted