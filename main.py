"""Vercel entrypoint for the two independently deployed FastAPI services."""

import os
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).parent / "backend"))

serviceName = os.environ.get("INSUD_SERVICE")
if serviceName == "screening":
    from screening.main import app
elif serviceName == "cases":
    from cases.main import app
else:
    raise RuntimeError("INSUD_SERVICE must be screening or cases")
