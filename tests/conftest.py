from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
CACHE = Path(__file__).parent / ".cache"


@pytest.fixture(scope="session")
def db():
    """Real database built by the real updater, cached between runs."""
    from mayhem.db import Database
    from mayhem.update import update_all
    CACHE.mkdir(exist_ok=True)
    database = Database(CACHE / "data.db")
    assert update_all(database) == []
    return database
