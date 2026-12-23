import json
import logging
import requests


class CoverManagerClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://www.covermanager.com/api"
        self.headers_json = {
            "apikey": self.api_key,
            "Content-Type": "application/json",
        }
        self.headers_form = {
            "apikey": self.api_key,
            "Content-Type": "application/x-www-form-urlencoded",
        }

    def get_clients_page(self, restaurant_id: str, page: int = 0) -> list:
        url = f"{self.base_url}/clients/clients_list"
        payload = {"restaurant": restaurant_id, "page": str(page)}
        try:
            r = requests.post(url, data=json.dumps(payload), headers=self.headers_json, timeout=30)
            if r.status_code == 200:
                return r.json().get("clients", [])
            logging.error(f"Cover clients_list error {r.status_code}: {r.text[:200]}")
            return []
        except Exception as e:
            logging.error(f"Excepción en Cover get_clients_page: {e}")
            return []

    def get_reservations(self, restaurant_id: str, date_start: str, date_end: str) -> list:
        url = f"{self.base_url}/restaurant/get_reservs_basic/"
        payload = {
            "restaurant": restaurant_id,
            "date_start": date_start,
            "date_end": date_end,
            "status": "all",
        }
        try:
            r = requests.post(url, data=json.dumps(payload), headers=self.headers_form, timeout=30)
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, dict):
                    return data.get("reservs", [])
                if isinstance(data, list):
                    return data
            logging.error(f"Cover get_reservs_basic error {r.status_code}: {r.text[:200]}")
            return []
        except Exception as e:
            logging.error(f"Excepción en Cover get_reservations: {e}")
            return []

    def get_customer_details(self, restaurant_id: str, phone=None, email=None):
        url = f"{self.base_url}/restaurant/get_customer_basic/"
        payload = {"restaurant": restaurant_id}
        if phone:
            payload["phone"] = str(phone).strip()
        if email:
            payload["email"] = email
        try:
            r = requests.post(url, data=json.dumps(payload), headers=self.headers_form, timeout=30)
            if r.status_code == 200:
                data = r.json()
                return data.get("customer") if isinstance(data, dict) else None
            return None
        except Exception as e:
            logging.error(f"Excepción en Cover get_customer_details: {e}")
            return None