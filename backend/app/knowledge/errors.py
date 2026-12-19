class KnowledgeError(ValueError):
    def __init__(self, code: str, field: str = "", detail: str = "") -> None:
        self.code, self.field, self.detail = code, field, detail
        super().__init__(f"{code} {field} {detail}".strip())


def check(ok: bool, code: str, field: str = "", detail: str = "") -> None:
    if not ok:
        raise KnowledgeError(code, field, detail)
