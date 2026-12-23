import os
import yaml


def load_client_config(client_id: str) -> dict:
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    config_path = os.path.join(base_dir, "clients", f"{client_id}.yaml")
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"No existe configuración para el cliente: {client_id}")
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)