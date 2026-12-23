class SheetsClient:
    """
    Placeholder para futura carga de históricos (Google Sheets / Eventos / Marina -> Brevo).
    """
    def __init__(self, spreadsheet_id: str):
        self.spreadsheet_id = spreadsheet_id

    def get_clients_page(self, *args, **kwargs) -> list:
        raise NotImplementedError("Conector Google Sheets pendiente de implementación.")