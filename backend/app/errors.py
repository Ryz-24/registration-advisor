class ApiError(Exception):
    """Every error reaches the website as {"error": CODE, "params": {}, "rows": []}."""

    def __init__(self, status, error, params=None, rows=None):
        super().__init__(error)
        self.status, self.error, self.params, self.rows = status, error, params or {}, rows or []
