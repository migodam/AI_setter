import pytest
import sqlite3
import json
import time
from unittest.mock import patch, MagicMock

# Add path to import manager and models
import sys
sys.path.append('prompt_synthesis_engine')

from elicitation_engine.manager import RequirementElicitationEngine, init_elicitation_db, _get_session_state
from elicitation_engine.models import InitialRequest, ClarificationResponse, ClarificationQuestion, ClarificationState, ElicitedRequirements, LLMElicitationOutput
from logger_config import setup_logging

setup_logging()

# --- Fixtures ---



@pytest.fixture
def elicitation_engine_instance():
    """Provides a fresh instance of the elicitation engine for each test."""
    return RequirementElicitationEngine()

@pytest.fixture
def initial_request():
    return InitialRequest(raw_text_input="给我出5道选择题，要难一点")

# --- Tests for LLM-driven RequirementElicitationEngine ---

@patch('elicitation_engine.manager._get_session_state')
@patch('elicitation_engine.manager._save_session_state')
@patch('elicitation_engine.manager.RequirementElicitationEngine._call_elicitation_llm')
def test_start_elicitation_needs_clarification(
    mock_call_llm, mock_save_state, mock_get_state,
    in_memory_elicitation_db, elicitation_engine_instance, initial_request):
    
    # Arrange: Mock the LLM to return AWAITING_CLARIFICATION
    mock_llm_output = LLMElicitationOutput(
        parsed_requirements=ElicitedRequirements(),
        next_clarification_question=ClarificationQuestion(question="What subject?", field_to_clarify="subject"),
        status="AWAITING_CLARIFICATION"
    )
    mock_call_llm.return_value = mock_llm_output
    
    # Act
    session = elicitation_engine_instance.start_elicitation(initial_request)
    
    # Assert
    mock_call_llm.assert_called_once()
    mock_save_state.assert_called_once()
    assert not session.is_ready_for_generation
    assert session.next_question is not None
    assert session.next_question.question == "What subject?"

@patch('elicitation_engine.manager._get_session_state')
@patch('elicitation_engine.manager._save_session_state')
@patch('elicitation_engine.manager.RequirementElicitationEngine._call_elicitation_llm')
def test_start_elicitation_ready_for_generation(
    mock_call_llm, mock_save_state, mock_get_state,
    in_memory_elicitation_db, elicitation_engine_instance, initial_request):
    
    # Arrange: Mock the LLM to return READY_FOR_GENERATION
    mock_parsed_reqs = ElicitedRequirements(
        subject="高中数学", topics=["函数"], difficulty=None # Assume difficulty will be clarified later if needed
    )
    mock_llm_output = LLMElicitationOutput(
        parsed_requirements=mock_parsed_reqs,
        next_clarification_question=None,
        status="READY_FOR_GENERATION"
    )
    mock_call_llm.return_value = mock_llm_output
    
    # Act
    session = elicitation_engine_instance.start_elicitation(initial_request)
    
    # Assert
    mock_call_llm.assert_called_once()
    mock_save_state.assert_called_once()
    assert session.is_ready_for_generation
    assert session.next_question is None
    assert session.final_generation_request is not None
    assert session.current_requirements.topics == ["函数"]


@patch('elicitation_engine.manager._get_session_state')
@patch('elicitation_engine.manager._save_session_state')
@patch('elicitation_engine.manager.RequirementElicitationEngine._call_elicitation_llm')
def test_process_response_flow(
    mock_call_llm, mock_save_state, mock_get_state,
    in_memory_elicitation_db, elicitation_engine_instance, initial_request):
    
    # Arrange: First call needs clarification
    session_id = "test-session-1"
    initial_session_state = ClarificationState(
        session_id=session_id,
        initial_request=initial_request,
        current_requirements=ElicitedRequirements(),
        next_question=ClarificationQuestion(question="What subject?", field_to_clarify="subject"),
        created_at=time.time(), updated_at=time.time()
    )
    mock_get_state.return_value = initial_session_state

    # Mock the LLM's response after user provides an answer
    mock_final_reqs = ElicitedRequirements(subject="数学", topics=["函数"])
    mock_llm_output_after_response = LLMElicitationOutput(
        parsed_requirements=mock_final_reqs,
        next_clarification_question=None,
        status="READY_FOR_GENERATION"
    )
    mock_call_llm.return_value = mock_llm_output_after_response
    
    # Act
    response_obj = ClarificationResponse(session_id=session_id, user_response="数学")
    updated_session = elicitation_engine_instance.process_response(session_id, response_obj)
    
    # Assert
    mock_get_state.assert_called_once_with(session_id)
    mock_call_llm.assert_called_once() # Called once within process_response
    assert mock_save_state.call_count == 1

    assert updated_session.is_ready_for_generation
    assert updated_session.next_question is None
    assert len(updated_session.history) == 1
    assert updated_session.history[0]['user_response'] == "数学"
    assert updated_session.final_generation_request is not None

@patch('elicitation_engine.manager.RequirementElicitationEngine._call_elicitation_llm')
def test_llm_elicitation_error_handling(
    mock_call_llm, in_memory_elicitation_db, elicitation_engine_instance, initial_request):
    
    # Arrange: Mock the LLM to raise an exception
    mock_call_llm.side_effect = Exception("LLM call failed")
    
    # Act
    session = elicitation_engine_instance.start_elicitation(initial_request)
    
    # Assert: The engine should gracefully handle the error and ask a generic question
    assert not session.is_ready_for_generation
    assert session.next_question is not None
    assert "An internal error occurred" in session.next_question.question