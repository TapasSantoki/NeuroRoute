"""Local browser integration fixture. Launch with uvicorn --app-dir tests browser_fixture:app."""
from backend.app.main import create_app
from test_day2 import FixtureProvider

# Use the actual saved classifier, encoder and index. Only generation is substituted.
app = create_app(provider=FixtureProvider())
