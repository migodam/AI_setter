import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from typing import List, Dict, Any
import json

from prompt_synthesis_engine.main import app
from prompt_synthesis_engine.base_exporter import BaseExporter, ExporterNotFound

# The client fixture is now provided by conftest.py
# @pytest.fixture
# def client():
#     """Create a FastAPI test client."""
#     return TestClient(app)

@pytest.fixture
def sample_questions_for_export():
    """Provides a list of sample valid question dictionaries."""
    return [
        {
            "id": "q-export-test-001",
            "question_type": "SINGLE_CHOICE",
            "stem": "What is 2 + 2?",
            "knowledge_points": [{"id": "math-k-arithmetic", "name": "Arithmetic", "subject": "Math"}],
            "answer": {
                "options": [{"key": "A", "value": "3"}, {"key": "B", "value": "4"}],
                "correct_key": "B"
            },
            "analysis": {"stem": "Basic addition.", "steps": []},
            "created_by": "test-user"
        },
        {
            "id": "q-export-test-002",
            "question_type": "ESSAY",
            "stem": "What is the capital of France?",
            "knowledge_points": [{"id": "geo-k-cities", "name": "Capitals", "subject": "Geography"}],
            "answer": {"reference_answer": "Paris"},
            "analysis": {"stem": "General knowledge.", "steps": []},
            "created_by": "test-user"
        }
    ]

# --- Mock Exporter Classes ---
class MockMarkdownExporter(BaseExporter):
    def export_questions(self, questions_data: List[Dict[str, Any]]) -> str:
        return f"MOCK MARKDOWN EXPORT for {len(questions_data)} questions."

class MockJSONExporter(BaseExporter):
    def export_questions(self, questions_data: List[Dict[str, Any]]) -> str:
        return json.dumps({"format": "json_mock", "count": len(questions_data), "questions_ids": [q['id'] for q in questions_data]})

# --- Tests for Pluggable Exporter ---

@patch('main.load_exporter')
def test_export_endpoint_markdown_success(mock_load_exporter, authenticated_client, sample_questions_for_export):
    """
    Tests the /v1/export/markdown endpoint with the pluggable architecture.
    """
    # Arrange
    mock_load_exporter.return_value = MockMarkdownExporter()

    # Act
    response = authenticated_client.post("/v1/export/markdown", json=sample_questions_for_export)

    # Assert
    assert response.status_code == 200
    assert response.headers['content-type'] == 'text/plain; charset=utf-8'
    assert response.text == f"MOCK MARKDOWN EXPORT for {len(sample_questions_for_export)} questions."
    mock_load_exporter.assert_called_once_with("markdown")

@patch('main.load_exporter')
def test_export_endpoint_json_success(mock_load_exporter, authenticated_client, sample_questions_for_export):
    """
    Tests the /v1/export/json endpoint with the pluggable architecture.
    """
    # Arrange
    mock_load_exporter.return_value = MockJSONExporter()

    # Act
    response = authenticated_client.post("/v1/export/json", json=sample_questions_for_export)

    # Assert
    assert response.status_code == 200
    assert response.headers['content-type'] == 'application/json' # JSON exporter returns JSON
    mock_load_exporter.assert_called_once_with("json")
    
    response_json = response.json()
    assert response_json['format'] == 'json_mock'
    assert response_json['count'] == len(sample_questions_for_export)

@patch('main.load_exporter')
def test_export_endpoint_unsupported_format(mock_load_exporter, authenticated_client, sample_questions_for_export):
    """
    Tests the /v1/export/{format} endpoint with an unsupported format.
    """
    # Arrange
    unsupported_format = "pdf"
    mock_load_exporter.side_effect = ExporterNotFound(f"No exporter found for format: {unsupported_format}")

    # Act
    response = authenticated_client.post(f"/v1/export/{unsupported_format}", json=sample_questions_for_export)

    # Assert
    assert response.status_code == 400
    assert f"Export format not supported: {unsupported_format}" in response.json()["detail"]
    mock_load_exporter.assert_called_once_with(unsupported_format)

def test_export_endpoint_exporter_raises_error(authenticated_client, sample_questions_for_export):
    """
    Tests the /v1/export/{format} endpoint when the exporter itself raises an error.
    """
    # Arrange: Create a mock exporter that raises an error
    class ErrorExporter(BaseExporter):
        def export_questions(self, questions_data: List[Dict[str, Any]]) -> str:
            raise ValueError("Something went wrong during export!")
            
    with patch('main.load_exporter', return_value=ErrorExporter()):
        # Act
        response = authenticated_client.post("/v1/export/error_format", json=sample_questions_for_export)

        # Assert
        assert response.status_code == 500
        assert "Something went wrong during export!" in response.json()["detail"]