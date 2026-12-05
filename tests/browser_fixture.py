"""Local browser integration fixture. Launch with uvicorn --app-dir tests browser_fixture:app."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.main import create_app
from test_day2 import FixtureProvider

# Use the actual saved classifier, encoder and index. Only generation is substituted.
directory = TemporaryDirectory()
os.environ["MODEL_RATES_JSON"] = '{"test-double":[1,4],"test-strong":[1,4]}'
app = create_app(provider=FixtureProvider(), db_path=Path(directory.name) / "fixture.sqlite3")
