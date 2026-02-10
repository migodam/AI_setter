from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
import pytest
import json
import uuid
import time

from prompt_synthesis_engine.main import app
from prompt_synthesis_engine.elicitation_engine.models import ClarificationQuestion, ClarificationState, InitialRequest, ClarificationResponse, ElicitedRequirements, DifficultyConfig, QuestionTypeConfig # Elicitation models
from prompt_synthesis_engine.base_exporter import ExporterNotFound

# The client fixture is now provided by conftest.py
# @pytest.fixture
# def client():
#     """Create a FastAPI test client."""
#     return TestClient(app)

# --- Sample Data Fixtures ---
@pytest.fixture
def initial_request_needing_elicitation():
    return InitialRequest(raw_text_input="给我出一套难一点的题", user_id="test_user_1")

@pytest.fixture
def initial_request_ready_for_generation():
    return InitialRequest(raw_text_input="给我出3道高一数学函数单调性的选择题，难度3", user_id="test_user_1")

@pytest.fixture
def sample_generated_question_list():
    """Provides a list of sample valid question dictionaries, as returned by generate_question."""
    return [
        {
            "id": str(uuid.uuid4()),
            "question_type": "SINGLE_CHOICE",
            "stem": "What is 2 + 2?",
            "knowledge_points": [{"id": "math-k-arithmetic", "name": "Arithmetic", "subject": "Math"}],
            "answer": {
                "options": [{"key": "A", "value": "3"}, {"key": "B", "value": "4"}],
                "correct_key": "B"
            },
            "analysis": {"stem": "Basic addition.", "steps": []},
            "created_by": "llm-agent-test"
        },
        {
            "id": str(uuid.uuid4()),
            "question_type": "ESSAY",
            "stem": "What is the capital of France?",
            "knowledge_points": [{"id": "geo-k-cities", "name": "Capitals", "subject": "Geography"}],
            "answer": {"reference_answer": "Paris"},
            "analysis": {"stem": "General knowledge.", "steps": []},
            "created_by": "llm-agent-test"
        }
    ]

@pytest.fixture
def sample_questions_for_export(sample_generated_question_list):
    """Provides a list of question dicts for testing the export endpoint."""
    return sample_generated_question_list

# --- Test Cases for the Web Service ---

# Modified create_question tests to use elicitation engine

@patch('main.save_question_version') # Patch save_question_version
@patch('main.generate_question')
@patch('main.elicitation_engine') # Patch the elicitation engine
def test_create_question_endpoint_elicitation_needed(
    mock_elicitation_engine, mock_generate_question, mock_save_question_version, 
    authenticated_client, initial_request_needing_elicitation):
    """
    Tests that /v1/generate_question returns an elicitation response if needed.
    """
    # Arrange
    mock_elicited_req = ElicitedRequirements(subject="高中数学")
    mock_question = ClarificationQuestion(question="请问是高中哪个年级？", field_to_clarify="grade_level")
    mock_state = ClarificationState(
        session_id="elicit-123",
        initial_request=initial_request_needing_elicitation,
        current_requirements=mock_elicited_req,
        next_question=mock_question,
        is_ready_for_generation=False,
        created_at=time.time(), updated_at=time.time()
    )

    mock_elicitation_engine.start_elicitation.return_value = mock_state

    # Act
    response = authenticated_client.post("/v1/generate_question", json=initial_request_needing_elicitation.model_dump())

    # Assert
    assert response.status_code == 422
    assert response.json()["detail"] == "Elicitation needed"
    assert response.json()["session_id"] == "elicit-123"
    assert response.json()["clarification_question"]["question"] == "请问是高中哪个年级？"
    mock_elicitation_engine.start_elicitation.assert_called_once_with(initial_request_needing_elicitation)
    mock_generate_question.assert_not_called()
    mock_save_question_version.assert_not_called()


@patch('main.save_question_version')
@patch('main.generate_question')
@patch('main.elicitation_engine')
def test_create_question_endpoint_success_after_elicitation(
    mock_elicitation_engine, mock_generate_question, mock_save_question_version, 
    authenticated_client, initial_request_ready_for_generation, sample_generated_question_list):
    """
    Tests /v1/generate_question for successful generation when elicitation is complete.
    """
    # Arrange
    mock_elicited_req = ElicitedRequirements(
        subject="高中数学",
        grade_level="高一",
        question_types=[QuestionTypeConfig(type="SINGLE_CHOICE", count=3)],
        difficulty=DifficultyConfig(expected_value=3.0, variance=1.0),
        topics=["函数单调性"]
    )
    mock_state = ClarificationState(
        session_id="elicit-ready-123",
        initial_request=initial_request_ready_for_generation,
        current_requirements=mock_elicited_req,
        is_ready_for_generation=True,
        final_generation_request={"final_payload": "mock"}, # A dummy payload
        created_at=time.time(), updated_at=time.time()
    )

    mock_elicitation_engine.start_elicitation.return_value = mock_state
    mock_generate_question.return_value = sample_generated_question_list
    mock_save_question_version.side_effect = lambda q_data, is_new: q_data # Just return the saved data
    
    # Act
    response = authenticated_client.post("/v1/generate_question", json=initial_request_ready_for_generation.model_dump())

    # Assert
    assert response.status_code == 200
    assert response.json() == sample_generated_question_list
    mock_elicitation_engine.start_elicitation.assert_called_once_with(initial_request_ready_for_generation)
    mock_generate_question.assert_called_once_with({"final_payload": "mock"}) # Check with the finalized request
    assert mock_save_question_version.call_count == len(sample_generated_question_list)


@patch('main.save_question_version')
@patch('main.generate_question')
@patch('main.elicitation_engine')
def test_create_question_endpoint_agent_error(
    mock_elicitation_engine, mock_generate_question, mock_save_question_version, 
    authenticated_client, initial_request_ready_for_generation):
    """
    Tests how the endpoint handles an exception from the underlying agent logic (after elicitation).
    """
    # Arrange
    error_message = "LLM API is down"
    mock_elicited_req = ElicitedRequirements()
    mock_state = ClarificationState(
        session_id="elicit-error-123",
        initial_request=initial_request_ready_for_generation,
        current_requirements=mock_elicited_req,
        is_ready_for_generation=True,
        final_generation_request={"final_payload": "mock"},
        created_at=time.time(), updated_at=time.time()
    )
    mock_elicitation_engine.start_elicitation.return_value = mock_state
    mock_generate_question.side_effect = Exception(error_message)

    # Act
    response = authenticated_client.post("/v1/generate_question", json=initial_request_ready_for_generation.model_dump())

    # Assert
    assert response.status_code == 500
    assert error_message in response.json()["detail"]
    mock_save_question_version.assert_not_called()
    mock_elicitation_engine.start_elicitation.assert_called_once_with(initial_request_ready_for_generation)
    mock_generate_question.assert_called_once_with({"final_payload": "mock"})

def test_health_check_endpoint(client):
    """
    Tests the /health endpoint.
    """
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

@patch('main.load_exporter')
def test_export_endpoint_markdown_success(mock_load_exporter, authenticated_client, sample_questions_for_export):
    """
    Tests the /v1/export/markdown endpoint with the pluggable architecture.
    """
    mock_exporter = MagicMock()
    mock_exporter.export_questions.return_value = "MOCK MARKDOWN EXPORT"
    mock_load_exporter.return_value = mock_exporter

    response = authenticated_client.post("/v1/export/markdown", json=sample_questions_for_export)

    assert response.status_code == 200
    assert response.headers['content-type'] == 'text/plain; charset=utf-8'
    assert response.text == "MOCK MARKDOWN EXPORT"
    mock_load_exporter.assert_called_once_with("markdown")
    mock_exporter.export_questions.assert_called_once_with(sample_questions_for_export)

@patch('main.load_exporter')
def test_export_endpoint_unsupported_format(mock_load_exporter, authenticated_client, sample_questions_for_export):
    """
    Tests the /v1/export/{format} endpoint with an unsupported format.
    """
    unsupported_format = "pdf"
    mock_load_exporter.side_effect = ExporterNotFound(f"No exporter found for format: {unsupported_format}")

    response = authenticated_client.post(f"/v1/export/{unsupported_format}", json=sample_questions_for_export)

    assert response.status_code == 400
    assert f"Export format not supported: {unsupported_format}" in response.json()["detail"]
    mock_load_exporter.assert_called_once_with(unsupported_format)

@patch('main.load_exporter')
def test_export_endpoint_pdf_success(mock_load_exporter, authenticated_client, sample_questions_for_export):
    """
    Tests the /v1/export/pdf endpoint with the pluggable architecture.
    """
    mock_exporter = MagicMock()
    mock_exporter.export_questions.return_value = b"MOCK PDF CONTENT" # PDF exporter returns bytes
    mock_load_exporter.return_value = mock_exporter

    response = authenticated_client.post("/v1/export/pdf", json=sample_questions_for_export)

    assert response.status_code == 200
    assert response.headers['content-type'] == 'application/pdf'
    assert response.content == b"MOCK PDF CONTENT" # Check binary content
    mock_load_exporter.assert_called_once_with("pdf")
    mock_exporter.export_questions.assert_called_once_with(sample_questions_for_export)


@patch('main.load_exporter')
def test_export_endpoint_latex_success(mock_load_exporter, authenticated_client, sample_questions_for_export):
    """
    Tests the /v1/export/latex endpoint with the pluggable architecture.
    """
    mock_exporter = MagicMock()
    mock_exporter.export_questions.return_value = "MOCK LATEX CONTENT"
    mock_load_exporter.return_value = mock_exporter

    response = authenticated_client.post("/v1/export/latex", json=sample_questions_for_export)

    assert response.status_code == 200
    assert response.headers['content-type'] == 'text/plain; charset=utf-8'
    assert response.text == "MOCK LATEX CONTENT"
    mock_load_exporter.assert_called_once_with("latex")
    mock_exporter.export_questions.assert_called_once_with(sample_questions_for_export)


@patch('main.get_all_latest_questions')
def test_get_all_latest_stored_questions(mock_get_all_latest_questions, authenticated_client, sample_generated_question_list):
    """
    Tests the /v1/questions endpoint to retrieve all latest questions.
    """
    mock_get_all_latest_questions.return_value = sample_generated_question_list
    response = authenticated_client.get("/v1/questions")
    assert response.status_code == 200
    assert response.json() == sample_generated_question_list
    mock_get_all_latest_questions.assert_called_once()

@patch('main.get_question_latest_version')
def test_get_latest_stored_question_success(mock_get_question_latest_version, authenticated_client, sample_generated_question_list):
    """
    Tests the /v1/questions/{question_id} endpoint for a successful retrieval.
    """
    question_id = sample_generated_question_list[0]['id']
    mock_get_question_latest_version.return_value = sample_generated_question_list[0]
    response = authenticated_client.get(f"/v1/questions/{question_id}")
    assert response.status_code == 200
    assert response.json() == sample_generated_question_list[0]
    mock_get_question_latest_version.assert_called_once_with(question_id)

@patch('main.get_question_latest_version')
def test_get_latest_stored_question_not_found(mock_get_question_latest_version, authenticated_client):
    """
    Tests the /v1/questions/{question_id} endpoint when the question is not found.
    """
    mock_get_question_latest_version.return_value = None
    response = authenticated_client.get("/v1/questions/non-existent-id")
    assert response.status_code == 404
    assert response.json() == {"detail": "Question not found"}
    mock_get_question_latest_version.assert_called_once_with("non-existent-id")

@patch('main.save_question_version')
def test_update_question_endpoint_success(mock_save_question_version, authenticated_client, sample_generated_question_list):
    """
    Tests the PUT /v1/questions/{question_id} endpoint for a successful update.
    """
    original_question = sample_generated_question_list[0]
    updated_question_data = original_question.copy()
    updated_question_data['stem'] = "Updated question stem."
    mock_save_question_version.return_value = updated_question_data
    response = authenticated_client.put(f"/v1/questions/{original_question['id']}", json=updated_question_data)
    assert response.status_code == 200
    assert response.json() == updated_question_data
    mock_save_question_version.assert_called_once_with(updated_question_data, is_new_question=False)

@patch('main.get_question_history')
def test_get_question_versions_history_success(mock_get_question_history, authenticated_client, sample_generated_question_list):
    """
    Tests the GET /v1/questions/{question_id}/versions endpoint.
    """
    question_id = sample_generated_question_list[0]['id']
    mock_history = [
        {"version_id": "v1", "created_at": "2026-01-01T10:00:00"},
        {"version_id": "v2", "created_at": "2026-01-01T11:00:00"}
    ]
    mock_get_question_history.return_value = mock_history
    response = authenticated_client.get(f"/v1/questions/{question_id}/versions")
    assert response.status_code == 200
    assert response.json() == mock_history
    mock_get_question_history.assert_called_once_with(question_id)

@patch('main.rollback_question')
def test_rollback_question_endpoint_success(mock_rollback_question, authenticated_client, sample_generated_question_list):
    """
    Tests the POST /v1/questions/{question_id}/rollback endpoint for success.
    """
    question_id = sample_generated_question_list[0]['id']
    target_version_id = "v1-to-rollback-to"
    rolled_back_data = sample_generated_question_list[0].copy()
    rolled_back_data['stem'] = "Rolled back stem."
    mock_rollback_question.return_value = rolled_back_data
    response = authenticated_client.post(f"/v1/questions/{question_id}/rollback", json={"version_id": target_version_id})
    assert response.status_code == 200
    assert response.json() == rolled_back_data
    mock_rollback_question.assert_called_once_with(question_id, target_version_id)

# --- Elicitation Endpoint Tests ---

@patch('main.elicitation_engine')
def test_start_elicitation_explicit_call(mock_elicitation_engine, authenticated_client, initial_request_ready_for_generation):
    """
    Tests the POST /v1/elicitation/start endpoint.
    """
    mock_state = MagicMock()
    mock_state.dict.return_value = {"session_id": "explicit-start", "is_ready_for_generation": True}
    mock_elicitation_engine.start_elicitation.return_value = mock_state

    response = authenticated_client.post("/v1/elicitation/start", json=initial_request_ready_for_generation.model_dump())

    assert response.status_code == 200
    assert response.json()["session_id"] == "explicit-start"
    mock_elicitation_engine.start_elicitation.assert_called_once_with(initial_request_ready_for_generation)

@patch('main.elicitation_engine')
def test_respond_to_elicitation_success(mock_elicitation_engine, authenticated_client):
    """
    Tests the POST /v1/elicitation/{session_id}/respond endpoint.
    """
    session_id = "test-session-id"
    user_response_text = "My response."
    mock_state = MagicMock()
    mock_state.dict.return_value = {"session_id": session_id, "current_state": "READY_FOR_GENERATION"}
    mock_elicitation_engine.process_response.return_value = mock_state

    response = authenticated_client.post(f"/v1/elicitation/{session_id}/respond", json={"session_id": session_id, "user_response": user_response_text})

    assert response.status_code == 200
    assert response.json()["session_id"] == session_id
    mock_elicitation_engine.process_response.assert_called_once_with(session_id, ClarificationResponse(session_id=session_id, user_response=user_response_text))

@patch('main.elicitation_engine')
def test_respond_to_elicitation_invalid_session(mock_elicitation_engine, authenticated_client):
    """
    Tests the POST /v1/elicitation/{session_id}/respond endpoint with an invalid session ID.
    """
    mock_elicitation_engine.process_response.side_effect = ValueError("Session not found.")
    response = authenticated_client.post("/v1/elicitation/invalid-id/respond", json={"session_id": "invalid-id", "user_response": "test"})
    assert response.status_code == 400
    assert "Session not found." in response.json()["detail"]

@patch('main.elicitation_engine')
def test_get_elicitation_status_success(mock_elicitation_engine, authenticated_client):
    """
    Tests retrieving the status of an existing elicitation session.
    """
    session_id = "some-session-id"
    mock_state = MagicMock()
    mock_state.dict.return_value = {"session_id": session_id, "current_state": "AWAITING_USER_RESPONSE"}
    mock_elicitation_engine.get_session_state.return_value = mock_state

    response = authenticated_client.get(f"/v1/elicitation/{session_id}/status")

    assert response.status_code == 200
    assert response.json()["session_id"] == session_id
    mock_elicitation_engine.get_session_state.assert_called_once_with(session_id)

@patch('main.elicitation_engine')
def test_get_elicitation_status_not_found(mock_elicitation_engine, authenticated_client):
    """
    Tests retrieving the status of a non-existent elicitation session.
    """
    mock_elicitation_engine.get_session_state.return_value = None
    response = authenticated_client.get("/v1/elicitation/non-existent-id/status")
    assert response.status_code == 404
    assert "Session not found" in response.json()["detail"]
    mock_elicitation_engine.get_session_state.assert_called_once_with("non-existent-id")