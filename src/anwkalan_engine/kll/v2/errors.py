class KLLV2ValidationError(ValueError):
    def __init__(self, code, path, message):
        self.code = code
        self.path = path
        self.message = message
        super().__init__(f"{code} {path}: {message}")


def fail(code, path, message):
    raise KLLV2ValidationError(code, path, message)
