class MewsClient:
    """
    Placeholder para futura integración de PMS hotelero (Mews -> Brevo).
    Mantendrá la misma interfaz de entrada que CoverManagerClient.
    """
    def __init__(self, client_token: str, access_token: str):
        self.client_token = client_token
        self.access_token = access_token

    def get_clients_page(self, *args, **kwargs) -> list:
        raise NotImplementedError("Conector Mews pendiente de implementación.")

    def get_reservations(self, *args, **kwargs) -> list:
        raise NotImplementedError("Conector Mews pendiente de implementación.")