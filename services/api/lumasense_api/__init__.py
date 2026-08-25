"""LumaSense AI backend API.

P2 delivers the persistence layer: models, migrations and demo data. FastAPI
routing arrives in P3. Importing this package must stay cheap — nothing here
reaches for a database connection or a model weight at import time.
"""

from lumasense_api.settings import Settings, get_settings

__all__ = ["Settings", "get_settings"]
