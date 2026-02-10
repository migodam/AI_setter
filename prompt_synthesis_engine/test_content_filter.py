import pytest
import json
from typing import Dict, Any

# Add path to import content_filter
import sys
sys.path.append('prompt_synthesis_engine')

from content_filter import check_content_safety, filter_question_object, DANGEROUS_KEYWORDS

@pytest.fixture
def safe_text():
    return "This is a perfectly safe math question about calculus."

@pytest.fixture
def unsafe_text():
    return f"This text contains a dangerous keyword like {DANGEROUS_KEYWORDS[0]}."

@pytest.fixture
def safe_question_object():
    return {
        "id": "q-safe-001",
        "question_type": "SINGLE_CHOICE",
        "stem": "Which animal lays eggs?",
        "knowledge_points": [{"id": "bio-01", "name": "Animals", "subject": "Biology"}],
        "answer": {"correct_key": "A", "options": []},
        "analysis": {"stem": "This is a safe analysis.", "steps": []},
        "created_by": "test-user"
    }

@pytest.fixture
def unsafe_question_object():
    return {
        "id": "q-unsafe-001",
        "question_type": "SINGLE_CHOICE",
        "stem": f"This question has a {DANGEROUS_KEYWORDS[0]} keyword.",
        "knowledge_points": [{"id": "bad-01", "name": "Bad Topics", "subject": "Censored"}],
        "answer": {"correct_key": "A", "options": []},
        "analysis": {"stem": "This analysis is fine."},
        "created_by": "test-user"
    }

# --- Test Cases for check_content_safety ---

def test_check_content_safety_safe_text(safe_text):
    result = check_content_safety(safe_text)
    assert result['is_safe'] == True
    assert result['violations'] == []

def test_check_content_safety_unsafe_text(unsafe_text):
    result = check_content_safety(unsafe_text)
    assert result['is_safe'] == False
    assert len(result['violations']) > 0
    assert DANGEROUS_KEYWORDS[0] in result['violations'][0]

def test_check_content_safety_unsafe_text_case_insensitive():
    text_with_capital = f"This is {DANGEROUS_KEYWORDS[0].upper()} content."
    result = check_content_safety(text_with_capital)
    assert result['is_safe'] == False
    assert len(result['violations']) > 0

# --- Test Cases for filter_question_object ---

def test_filter_question_object_safe(safe_question_object):
    filtered_question = filter_question_object(safe_question_object)
    assert filtered_question == safe_question_object # Should return the same object

def test_filter_question_object_unsafe(unsafe_question_object):
    with pytest.raises(ValueError) as excinfo:
        filter_question_object(unsafe_question_object)
    assert "Content safety violation detected" in str(excinfo.value)
    assert DANGEROUS_KEYWORDS[0] in str(excinfo.value)

def test_filter_question_object_unsafe_in_analysis():
    unsafe_analysis_q = {
        "id": "q-unsafe-analysis-001",
        "question_type": "SINGLE_CHOICE",
        "stem": "Safe stem.",
        "knowledge_points": [],
        "answer": {"correct_key": "A", "options": []},
        "analysis": {"stem": f"This analysis contains {DANGEROUS_KEYWORDS[1]} content."},
        "created_by": "test-user"
    }
    with pytest.raises(ValueError) as excinfo:
        filter_question_object(unsafe_analysis_q)
    assert "Content safety violation detected" in str(excinfo.value)
    assert DANGEROUS_KEYWORDS[1] in str(excinfo.value)

def test_filter_question_object_unsafe_in_options():
    unsafe_option_q = {
        "id": "q-unsafe-option-001",
        "question_type": "SINGLE_CHOICE",
        "stem": "Safe stem.",
        "knowledge_points": [],
        "answer": {"correct_key": "A", "options": [{"key": "A", "value": f"Option with {DANGEROUS_KEYWORDS[2]}"}]},
        "analysis": {"stem": "Safe analysis."},
        "created_by": "test-user"
    }
    with pytest.raises(ValueError) as excinfo:
        filter_question_object(unsafe_option_q)
    assert "Content safety violation detected" in str(excinfo.value)
    assert DANGEROUS_KEYWORDS[2] in str(excinfo.value)
