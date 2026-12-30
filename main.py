import os

serviceName = os.environ.get("INSUD_SERVICE")
if serviceName == "screening":
    from backend.screening.main import app
elif serviceName == "cases":
    from backend.cases.main import app
else:
    raise RuntimeError("INSUD_SERVICE must be screening or cases")
