import os
from google.cloud import secretmanager


def get_secret(secret_name: str, project_id: str = None) -> str:
    """Lee un secreto de Google Cloud Secret Manager (o variable de entorno en local)."""
    env_val = os.getenv(secret_name.upper().replace("-", "_"))
    if env_val:
        return env_val

    project_id = project_id or os.getenv("GCP_PROJECT")
    if not project_id:
        raise ValueError("Falta GCP_PROJECT para leer de Secret Manager.")

    client = secretmanager.SecretManagerServiceClient()
    name = f"projects/{project_id}/secrets/{secret_name}/versions/latest"
    response = client.access_secret_version(request={"name": name})
    return response.payload.data.decode("UTF-8").strip()