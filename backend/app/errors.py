class AppError(Exception):
    """Domain/business error. Converted to a JSON response by a handler in main.py."""

    def __init__(self, status_code: int, detail: str, errors: list | None = None,
                 headers: dict | None = None):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.errors = errors
        self.headers = headers
