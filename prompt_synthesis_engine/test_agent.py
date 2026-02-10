import pytest
import json
from unittest.mock import patch, MagicMock
from openai import RateLimitError
import logging

from prompt_synthesis_engine.agent import generate_question, _call_llm_with_retry, LLM_PROMPT_TEMPLATE, load_prompt_template
from prompt_synthesis_engine.models import Question
from tenacity import RetryError

# --- Fixtures ---

@pytest.fixture
def sample_request_data():
    """Provides a sample valid request dictionary."""
    return {
        "generation_config": {
            "question_type": "SINGLE_CHOICE",
            "count": 1,
            "difficulty": {"expected_value": 3.0, "variance": 1.0}
        },
        "knowledge_points_details": [{"id": "math-k-001", "name": "函数单调性", "subject": "高中数学"}],
        "subject": "高中数学",
        "gradeLevel": "高二"
    }

@pytest.fixture
def mock_llm_response_json():
    """Provides a valid mock LLM response as a dictionary."""
    return {
        "id": "q_mock_uuid_12345",
        "question_type": "SINGLE_CHOICE",
        "stem": "Mock question stem.",
        "knowledge_points": [],
        "answer": {"correct_key": "A", "options": []},
        "analysis": {"stem": "mock analysis", "steps": []},
        "created_by": "llm-agent-v1"
    }

@pytest.fixture(autouse=True)
def setup_prompt_template(tmp_path):
    """Ensures a dummy prompt template exists for testing."""
    template_dir = tmp_path / "prompt_templates"
    template_dir.mkdir(parents=True, exist_ok=True)
    template_file = template_dir / "question_generation.txt"
    template_content = "User Request: {user_request}\nSchema: {output_schema}"
    with open(template_file, "w", encoding="utf-8") as f:
        f.write(template_content)
    
    with patch('agent.load_prompt_template', return_value=template_content):
        yield

# --- Tests for LLM Retry Logic ---

@patch('prompt_synthesis_engine.agent.OpenAI')
def test_call_llm_with_retry_success_on_second_attempt(mock_openai_class, mock_llm_response_json):
    """
    Tests that the retry logic works correctly when the first call fails with a transient error.
    """
    # Arrange
    mock_instance = MagicMock()
    mock_openai_class.return_value = mock_instance # mock the instance returned by OpenAI()
    
    mock_completion = MagicMock()
    mock_completion.choices[0].message.content = json.dumps(mock_llm_response_json)
    
    mock_instance.chat.completions.create.side_effect = [
        RateLimitError(message="Rate limit exceeded", response=MagicMock(), body=None), # First call fails
        mock_completion # Second call succeeds
    ]
    
    # Act
    prompt = "test prompt"
    result = _call_llm_with_retry(prompt)
    
    # Assert
    assert mock_instance.chat.completions.create.call_count == 2
    assert result == json.dumps(mock_llm_response_json)

@patch('prompt_synthesis_engine.agent.OpenAI')
def test_call_llm_with_retry_fails_after_all_attempts(mock_openai_class):
    """
    Tests that the function raises RetryError after all attempts fail.
    """
    # Arrange
    mock_instance = MagicMock()
    mock_openai_class.return_value = mock_instance
    mock_instance.chat.completions.create.side_effect = RateLimitError(message="Rate limit exceeded", response=MagicMock(), body=None)
    
    # Act & Assert
    with pytest.raises(RetryError):
        _call_llm_with_retry("test prompt")
    
    assert mock_instance.chat.completions.create.call_count == 3 # Default stop_after_attempt(3)

# --- Tests for generate_question with retry logic ---

@patch('prompt_synthesis_engine.agent._call_llm_with_retry')
def test_generate_question_with_successful_retry(mock_call_llm_with_retry, sample_request_data, mock_llm_response_json):
    """
    Test generate_question when the underlying LLM call succeeds after a retry.
    """
    # Arrange
    mock_call_llm_with_retry.return_value = json.dumps(mock_llm_response_json)
    
    # Act
    questions = generate_question(sample_request_data)
    
    # Assert
    assert len(questions) == 1
    assert questions[0]['id'] == mock_llm_response_json['id']
    mock_call_llm_with_retry.assert_called_once()

@patch('prompt_synthesis_engine.agent._call_llm_with_retry', side_effect=RetryError(MagicMock()))
def test_generate_question_with_failed_retry(mock_call_llm_with_retry, sample_request_data):
    """
    Test generate_question when the underlying LLM call fails all retries.
    """
    # Act & Assert
    with pytest.raises(RetryError):
        generate_question(sample_request_data)
    
    mock_call_llm_with_retry.assert_called_once()