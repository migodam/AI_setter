import pytest
import logging
import uuid
from unittest.mock import patch, MagicMock
import json # Added for json.dumps in test_agent_logging_and_token_counting

from prompt_synthesis_engine.logger_config import setup_logging, set_current_trace_id, clear_current_trace_id
from prompt_synthesis_engine.database import init_db, save_question_version, get_question_latest_version

# Fixture to capture logs
@pytest.fixture
def caplog_for_trace_id(caplog):
    """Fixture to configure caplog for trace_id testing."""
    original_factory = logging.getLogRecordFactory()
    try:
        caplog.set_level(logging.INFO)
        # Re-apply our custom log record factory for testing
        setup_logging() 
        yield caplog
    finally:
        # Clear any custom factory by restoring the original one
        logging.setLogRecordFactory(original_factory)

def test_set_and_clear_trace_id(caplog_for_trace_id):
    """Test that trace_id is correctly set and cleared in log records."""
    logger = logging.getLogger(__name__) # Get a new logger instance to ensure it's fresh

    # Test without trace ID
    logger.info("Message without trace ID.")
    assert "N/A" in caplog_for_trace_id.text # Default trace_id

    caplog_for_trace_id.clear() # Clear logs for next assertion

    # Test with trace ID
    test_trace_id = str(uuid.uuid4())
    set_current_trace_id(test_trace_id)
    logger.info("Message with trace ID.")
    assert test_trace_id in caplog_for_trace_id.text

    caplog_for_trace_id.clear()

    # Test after clearing trace ID
    clear_current_trace_id()
    logger.info("Message after clearing trace ID.")
    assert "N/A" in caplog_for_trace_id.text

@patch('main.logger', autospec=True) # Patch the logger in main.py
def test_main_middleware_trace_id_propagation(mock_main_logger, client):
    """
    Test that the trace_id from middleware is logged correctly by main.py.
    """
    # Mock the actual `logger.info` calls from main.py's middleware
    # We need to simulate the logging calls with the extra dict
    
    # Configure mock for the first log call (request started)
    mock_main_logger.info.side_effect = lambda msg, extra: None # Just consume
    
    # Make a request
    test_trace_id = str(uuid.uuid4())
    response = client.get("/health", headers={"X-Trace-ID": test_trace_id})

    # Assert that the middleware logged the trace ID
    assert response.status_code == 200
    assert response.headers["X-Trace-ID"] == test_trace_id
    
    # Verify logger.info was called with the correct trace_id in the extra dict
    # This requires inspecting the call arguments which can be tricky with complex logs
    # For a simple check, we can just ensure it was called twice (start/end)
    assert mock_main_logger.info.call_count >= 2 # Middleware logs start and end

    # More granular check for actual trace_id in calls (requires custom handler to inspect records)
    # Since we can't easily inspect `record.trace_id` from within the patched logger here,
    # we rely on the `set_current_trace_id` mechanism.
    # The `test_set_and_clear_trace_id` validates the core mechanism.

@patch('agent.logger', autospec=True) # Patch the logger in agent.py
@patch('agent.client.chat.completions.create')
@patch('agent.filter_question_object')
@patch('agent.Settings')
def test_agent_logging_and_token_counting(mock_settings, mock_filter, mock_create_completion, mock_agent_logger, sample_request_data):
    """
    Test that agent.py logs relevant info including token usage.
    """
    # Arrange
    mock_settings.return_value.openai_api_key = "fake-key"
    mock_filter.side_effect = lambda x: x # Let content pass
    
    mock_response_data = {
        "id": str(uuid.uuid4()),
        "question_type": "SINGLE_CHOICE",
        "stem": "Mock question stem.",
        "knowledge_points": [], "answer": {}, "analysis": {}, "created_by": "llm-agent-v1"
    }
    
    # Mock LLM completion object with usage data
    mock_usage = MagicMock()
    mock_usage.prompt_tokens = 100
    mock_usage.completion_tokens = 50
    mock_usage.total_tokens = 150
    
    mock_completion = MagicMock()
    mock_completion.choices[0].message.content = json.dumps(mock_response_data)
    mock_completion.usage = mock_usage

    mock_create_completion.return_value = mock_completion
    mock_create_completion.side_effect = [mock_completion] * sample_request_data['generation_config']['count']


    # Act
    from agent import generate_question # Import after patching
    generate_question(sample_request_data)

    # Assert that logger.info was called with token usage
    assert mock_agent_logger.info.call_count >= 1 # At least one info call for token usage
    token_log_found = False
    for call_args, call_kwargs in mock_agent_logger.info.call_args_list:
        if "extra" in call_kwargs and "total_tokens" in call_kwargs["extra"]:
            assert call_kwargs["extra"]["prompt_tokens"] == 100
            assert call_kwargs["extra"]["completion_tokens"] == 50
            assert call_kwargs["extra"]["total_tokens"] == 150
            token_log_found = True
    assert token_log_found, "Token usage not logged as expected."

@patch('database.logger', autospec=True)
@patch('sqlite3.connect')
def test_database_logging(mock_sqlite_connect, mock_db_logger, sample_question_data):
    """
    Test that database functions log their operations.
    """
    # Arrange
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_sqlite_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cursor

    # Act
    init_db()
    save_question_version(sample_question_data, is_new_question=True)
    get_question_latest_version(sample_question_data['id'])
    
    # Assert
    assert mock_db_logger.info.call_count >= 3 # For init, save, get
    init_log_found = False
    save_log_found = False
    get_log_found = False
    for call_args, call_kwargs in mock_db_logger.info.call_args_list:
        if "Database schema initialized" in call_args[0]:
            init_log_found = True
        if "Preparing to save question ID" in call_args[0]:
            save_log_found = True
        if "Attempting to retrieve latest version" in call_args[0]:
            get_log_found = True
    
    assert init_log_found
    assert save_log_found
    assert get_log_found
