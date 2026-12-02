# Load backend/.env before any module reads its settings
from . import settings  # noqa: F401
