import pytest
import json
import time
from unittest.mock import patch

# Add path to import clarification_manager and logger_config (for setup)
import sys
sys.path.append('prompt_synthesis_engine')

from clarification_manager import ClarificationSession, ClarificationManager
from logger_config import setup_logging

# Setup logging once for all tests in this module
setup_logging()

@pytest.fixture
def initial_request_needing_clarification():
    return {
        "generation_config": {
            "question_type": "SINGLE_CHOICE",
            "count": 1,
            "difficulty": {"expected_value": 3.0, "variance": 1.0}
        },
        "subject": "高中数学",
        "gradeLevel": "高二",
        "knowledge_points_details": [] # Missing knowledge point
    }

@pytest.fixture
def initial_request_ready_for_generation():
    return {
        "generation_config": {
            "question_type": "SINGLE_CHOICE",
            "count": 1,
            "difficulty": {"expected_value": 3.0, "variance": 1.0}
        },
        "subject": "高中数学",
        "gradeLevel": "高二",
        "knowledge_points_details": [{"id": "user-provided", "name": "函数单调性", "subject": "高中数学"}]
    }

# --- Tests for ClarificationSession ---

def test_clarification_session_init(initial_request_needing_clarification):
    session = ClarificationSession(initial_request_needing_clarification)
    assert session.session_id is not None
    assert session.initial_request == initial_request_needing_clarification
    assert session.current_state == "PENDING_CLARIFICATION"
    assert session.history == []
    assert session.final_generation_request is None

def test_clarification_session_add_interaction():
    session = ClarificationSession({})
    session.set_clarification_question("What topic?")
    session.add_interaction("What topic?", "Functions")
    assert len(session.history) == 1
    assert session.history[0]['question'] == "What topic?"
    assert session.history[0]['response'] == "Functions"

def test_clarification_session_finalize_generation_request():
    session = ClarificationSession({})
    final_req = {"topic": "Math"}
    session.finalize_generation_request(final_req)
    assert session.current_state == "READY_FOR_GENERATION"
    assert session.final_generation_request == final_req

def test_clarification_session_to_dict(initial_request_needing_clarification):
    session = ClarificationSession(initial_request_needing_clarification, session_id="test-session-123")
    session.set_clarification_question("Q1?")
    session_dict = session.to_dict()
    assert session_dict['session_id'] == "test-session-123"
    assert session_dict['initial_request'] == initial_request_needing_clarification
    assert session_dict['current_state'] == "AWAITING_USER_RESPONSE"
    assert session_dict['current_clarification_question'] == "Q1?"


# --- Tests for ClarificationManager ---

def test_clarification_manager_create_session():
    manager = ClarificationManager()
    session = manager.create_session({})
    assert session.session_id in manager.sessions
    assert manager.get_session(session.session_id) == session

def test_clarification_manager_get_non_existent_session():
    manager = ClarificationManager()
    assert manager.get_session("non-existent") is None

def test_determine_clarification_needed_true(initial_request_needing_clarification):
    manager = ClarificationManager()
    question = manager.determine_clarification_needed(initial_request_needing_clarification)
    assert question is not None
    assert "提供具体的知识点" in question

def test_determine_clarification_needed_false(initial_request_ready_for_generation):
    manager = ClarificationManager()
    question = manager.determine_clarification_needed(initial_request_ready_for_generation)
    assert question is None

def test_process_user_response_finalize_topic(initial_request_needing_clarification):
    manager = ClarificationManager()
    session = manager.create_session(initial_request_needing_clarification)
    session.set_clarification_question("为了生成更精确的题目，您能提供具体的知识点或主题吗？例如：函数单调性，三角函数等。")

    user_response = "函数单调性"
    processed_session = manager.process_user_response(session.session_id, user_response)
    
    assert processed_session.current_state == "READY_FOR_GENERATION"
    assert processed_session.final_generation_request is not None
    assert processed_session.final_generation_request['knowledge_points_details'][0]['name'] == "函数单调性"
    assert processed_session.history[0]['question'] == "为了生成更精确的题目，您能提供具体的知识点或主题吗？例如：函数单调性，三角函数等。"
    assert processed_session.history[0]['response'] == "函数单调性"

def test_process_user_response_session_not_found():
    manager = ClarificationManager()
    with pytest.raises(ValueError, match="Session non-existent-session not found."):
        manager.process_user_response("non-existent-session", "some response")

def test_process_user_response_not_awaiting_response():
    manager = ClarificationManager()
    session = manager.create_session({}) # Not set to AWAITING_USER_RESPONSE
    with pytest.raises(ValueError, match="is not awaiting a user response."):
        manager.process_user_response(session.session_id, "some response")
