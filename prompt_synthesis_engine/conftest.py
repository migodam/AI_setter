import pytest
import yaml
import sqlite3
from unittest.mock import patch, MagicMock # Added MagicMock for cleanup
from fastapi.testclient import TestClient
import os # Added for path manipulation
from jinja2 import FileSystemLoader, Environment # Added for Jinja2 loader patching

# Must import from the absolute path
from passlib.context import CryptContext # Added for patching CryptContext
from prompt_synthesis_engine.models import User
from prompt_synthesis_engine.main import app
from prompt_synthesis_engine.auth import get_password_hash, pwd_context
from prompt_synthesis_engine import latex_exporter # Import the module being patched

# This autouse fixture mocks config loading for all tests
@pytest.fixture(autouse=True)
def mock_yaml_load(monkeypatch):
    """Mocks yaml.safe_load to prevent file I/O and provide a dummy API key."""
    dummy_config = {"openai": {"api_key": "sk-dummy-key-for-testing"}}
    monkeypatch.setattr(yaml, "safe_load", lambda stream: dummy_config)

STATIC_TEST_HASH = "$2b$12$R.S2h2h/v/W/G2W1m2t1sO.iC0E8C4u6G7x.e.Z.y.F.g.a.v.R.iC"

@pytest.fixture(autouse=True, scope="session")
def mock_passlib_context_session():
    """
    Patches passlib.context.CryptContext methods directly using unittest.mock.patch
    for the entire test session to bypass bcrypt initialization issues.
    """
    # Patch the class methods CryptContext.hash and CryptContext.verify
    # This must happen before any module tries to import/instantiate CryptContext
    # Mocks the actual hashing and verification logic
    with patch("passlib.context.CryptContext.hash", return_value=STATIC_TEST_HASH), \
         patch("passlib.context.CryptContext.verify", return_value=True):
        yield


@pytest.fixture(scope="module", autouse=True)
def mock_latex_templates_dir():
    """
    Patches the Jinja2 FileSystemLoader's __init__ method and
    updates the searchpath of latex_exporter.latex_env.loader
    to ensure it points to the correct template directory during tests.
    """
    current_dir = os.path.dirname(os.path.abspath(__file__))
    test_template_dir = os.path.join(current_dir, "templates", "latex")

    # Ensure the test template directory exists
    os.makedirs(test_template_dir, exist_ok=True)

    # Directly modify the searchpath of the existing latex_env.loader
    original_searchpath = latex_exporter.latex_env.loader.searchpath
    latex_exporter.latex_env.loader.searchpath = [test_template_dir]

    yield

    # Restore the original searchpath after tests
    latex_exporter.latex_env.loader.searchpath = original_searchpath


@pytest.fixture(scope="module")
def auth_token(client, test_user_data, setup_test_user_in_db): # Depend on setup_test_user_in_db to ensure user exists
    """Logs in a test user and returns an access token."""
    response = client.post(
        "/token",
        data={"username": test_user_data["user_id"], "password": test_user_data["password"]}
    )
    assert response.status_code == 200
    return response.json()["access_token"]

@pytest.fixture
def authenticated_client(client, auth_token):
    """Provides a TestClient instance with an Authorization header set."""
    # Temporarily set the Authorization header on the shared client instance
    client.headers["Authorization"] = f"Bearer {auth_token}"
    yield client
    # Clean up: remove the Authorization header after the test
    del client.headers["Authorization"]

# This fixture provides a client to make requests to the app
@pytest.fixture(scope="module")
def client():
    """Create a FastAPI test client."""
    with TestClient(app) as c:
        yield c

# This fixture creates the main DB in memory for tests
@pytest.fixture(scope="module")
def in_memory_db():
    """Fixture to create an in-memory SQLite database for the main application."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    # Initialize the schema for this in-memory database
    init_db(conn=conn)
    yield conn

@pytest.fixture
def in_memory_elicitation_db():
    """Fixture to create an in-memory SQLite database for elicitation sessions."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    init_elicitation_db(conn=conn)
    yield conn

@pytest.fixture(autouse=True, scope="module")
def override_get_db(in_memory_db, in_memory_elicitation_db): # Depend on both in-memory dbs
    """
    Overrides the get_db dependency in main.py to use the in-memory SQLite database for tests.
    Also ensures the elicitation db is initialized.
    """
    from prompt_synthesis_engine.main import app, get_db as main_get_db
    from prompt_synthesis_engine.elicitation_engine.manager import init_elicitation_db # Import here if needed for direct initialization
    
    # Override the main app's get_db dependency
    app.dependency_overrides[main_get_db] = lambda: in_memory_db
    
    # Initialize elicitation DB in case it's not handled by other fixtures or app startup
    # (though init_elicitation_db is called in in_memory_elicitation_db fixture)
    
    yield
    
    # Clear overrides after tests
    app.dependency_overrides.clear()

# --- Common Data Fixtures ---

@pytest.fixture(scope="module")
def test_user_data():
    return {"user_id": "testfixtureuser", "password": "testpassword", "full_name": "Test Fixture User"}

@pytest.fixture(scope="module")
def setup_test_user_in_db(in_memory_db, test_user_data):
    """Fixture to create a test user in the in-memory database."""
    from prompt_synthesis_engine.database import get_user, create_user # Local import to avoid circular dependency issues at collection time
    
    user = User(
        user_id=test_user_data["user_id"],
        hashed_password=get_password_hash(test_user_data["password"]),
        full_name=test_user_data["full_name"],
        disabled=False
    )
    try:
        create_user(user, conn=in_memory_db)
    except ValueError:
        user = get_user(test_user_data["user_id"], conn=in_memory_db)
    return user

@pytest.fixture
def sample_question_data():
    """Provides a sample valid question dictionary."""
    return {
        "id": "q_test_export_001", "question_type": "SINGLE_CHOICE", "stem": "Which is a prime number?",
        "knowledge_points": [{"id": "math-k-002", "name": "Prime Numbers", "subject": "Math"}],
        "answer": {
            "options": [{"key": "A", "value": "4"}, {"key": "B", "value": "7"}],
            "correct_key": "B"
        },
        "analysis": {"stem": "Analysis here.", "steps": ["Step 1."]},
        "created_by": "test-user"
    }

@pytest.fixture
def sample_generated_question_list(sample_question_data):
    """Provides a list of sample questions, mimicking agent output."""
    q2 = sample_question_data.copy()
    q2['id'] = 'q-export-test-002'
    return [sample_question_data, q2]

@pytest.fixture
def sample_request_data():
    """Provides a sample request dictionary for agent tests."""
    return {
        'generation_config': {'question_type': 'SINGLE_CHOICE', 'count': 1},
        'knowledge_points_details': [{'name': 'Functions'}]
    }