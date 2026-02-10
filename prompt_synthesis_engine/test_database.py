import pytest
import sqlite3
import json
import os
from unittest.mock import patch
import uuid

from prompt_synthesis_engine.database import init_db, save_question_version, get_question_latest_version, get_question_version, get_question_history, rollback_question, get_all_latest_questions
from prompt_synthesis_engine.models import Question, User, KnowledgePoint, Answer, Analysis
from pydantic import ValidationError # For testing invalid data

# Fixtures are now defined in conftest.py (in_memory_db, sample_question_data)

# --- Tests ---

def test_init_db(in_memory_db):
    """Test if init_db creates both questions and question_versions tables."""
    cursor = in_memory_db.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='questions';")
    assert cursor.fetchone() is not None
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='question_versions';")
    assert cursor.fetchone() is not None
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users';") # Also check users table
    assert cursor.fetchone() is not None

def test_save_new_question_version(in_memory_db, sample_question_data):
    """Test saving a new question, which creates an entry in both tables."""
    q_id = sample_question_data['id']
    saved_q_with_version = save_question_version(sample_question_data, is_new_question=True, conn=in_memory_db)
    
    # Check questions table
    latest_q = get_question_latest_version(q_id, conn=in_memory_db)
    assert latest_q is not None
    assert latest_q['id'] == q_id
    assert saved_q_with_version['version_id'] is not None

    # Check question_versions table
    history = get_question_history(q_id, conn=in_memory_db)
    assert len(history) == 1
    assert history[0]['version_id'] == saved_q_with_version['version_id']
    
    # Verify the specific version data
    version_data = get_question_version(q_id, saved_q_with_version['version_id'], conn=in_memory_db)
    assert version_data['stem'] == sample_question_data['stem']

def test_update_question_version(in_memory_db, sample_question_data):
    """Test updating an existing question, which creates a new version."""
    q_id = sample_question_data['id']
    save_question_version(sample_question_data, is_new_question=True, conn=in_memory_db)

    updated_data = sample_question_data.copy()
    updated_data['stem'] = "What is the capital of Spain? (Updated)"
    updated_data['id'] = q_id # Ensure ID matches

    saved_q_v2_with_version = save_question_version(updated_data, is_new_question=False, conn=in_memory_db)

    # Check latest version
    latest_q = get_question_latest_version(q_id, conn=in_memory_db)
    assert latest_q['stem'] == updated_data['stem']
    assert latest_q['id'] == q_id
    assert latest_q['id'] == saved_q_v2_with_version['id']
    assert saved_q_v2_with_version['version_id'] is not None

    # Check history
    history = get_question_history(q_id, conn=in_memory_db)
    assert len(history) == 2
    assert history[0]['version_id'] == saved_q_v2_with_version['version_id'] # Latest is first

    # Verify previous version still exists
    first_version_id = history[1]['version_id'] # Oldest is second
    first_version_data = get_question_version(q_id, first_version_id, conn=in_memory_db)
    assert first_version_data['stem'] == sample_question_data['stem']

def test_get_non_existent_question_latest_version(in_memory_db):
    """Test retrieving a non-existent question's latest version."""
    assert get_question_latest_version("non-existent-id", conn=in_memory_db) is None

def test_get_non_existent_question_version(in_memory_db, sample_question_data):
    """Test retrieving a non-existent specific version."""
    q_id = sample_question_data['id']
    save_question_version(sample_question_data, is_new_question=True, conn=in_memory_db)
    assert get_question_version(q_id, "fake-version-id", conn=in_memory_db) is None
    assert get_question_version("fake-question-id", "some-version", conn=in_memory_db) is None

def test_get_question_history_empty(in_memory_db):
    """Test getting history for a question that doesn't exist."""
    assert get_question_history("non-existent-id", conn=in_memory_db) == []

def test_rollback_question(in_memory_db, sample_question_data):
    """Test rolling back a question to a previous version."""
    q_id = sample_question_data['id']
    
    # Version 1
    v1_data = sample_question_data.copy()
    v1_data['stem'] = "Version 1"
    saved_v1 = save_question_version(v1_data, is_new_question=True, conn=in_memory_db)
    v1_id = saved_v1['version_id']

    # Version 2
    v2_data = sample_question_data.copy()
    v2_data['id'] = q_id
    v2_data['stem'] = "Version 2 (latest)"
    saved_v2 = save_question_version(v2_data, is_new_question=False, conn=in_memory_db)
    v2_id = saved_v2['version_id']

    # Current latest is V2
    assert get_question_latest_version(q_id, conn=in_memory_db)['stem'] == "Version 2 (latest)"
    
    # Rollback to V1
    rolled_back_q = rollback_question(q_id, v1_id, conn=in_memory_db)
    assert rolled_back_q['stem'] == "Version 1"

    # Check that latest is now V1
    current_latest = get_question_latest_version(q_id, conn=in_memory_db)
    assert current_latest['stem'] == "Version 1"
    
    # The actual connection in the test is in-memory, so we don't need to patch sqlite3.connect here.
    # We can directly use the cursor from the passed in_memory_db object.
    cursor = in_memory_db.cursor()
    cursor.execute("SELECT current_version_id FROM questions WHERE id = ?;", (q_id,))
    assert cursor.fetchone()[0] == v1_id

def test_rollback_non_existent_version(in_memory_db, sample_question_data):
    """Test rolling back to a version that doesn't exist."""
    q_id = sample_question_data['id']
    save_question_version(sample_question_data, is_new_question=True, conn=in_memory_db)
    assert rollback_question(q_id, "fake-version-id", conn=in_memory_db) is None

def test_get_all_latest_questions(in_memory_db, sample_question_data):
    """Test retrieving all latest questions."""
    q_id_1 = str(uuid.uuid4())
    q_data_1 = sample_question_data.copy()
    q_data_1['id'] = q_id_1
    q_data_1['stem'] = "Question 1"
    save_question_version(q_data_1, is_new_question=True, conn=in_memory_db)

    q_id_2 = str(uuid.uuid4())
    q_data_2 = sample_question_data.copy()
    q_data_2['id'] = q_id_2
    q_data_2['stem'] = "Question 2"
    save_question_version(q_data_2, is_new_question=True, conn=in_memory_db)

    all_latest = get_all_latest_questions(conn=in_memory_db)
    assert len(all_latest) == 2
    assert any(q['stem'] == "Question 1" for q in all_latest)
    assert any(q['stem'] == "Question 2" for q in all_latest)

def test_save_question_version_invalid_data_raises_error(in_memory_db):
    """Test that saving invalid question data raises a ValueError."""
    invalid_data = {"id": str(uuid.uuid4()), "stem": "missing type"} # Missing required fields
    with pytest.raises(ValueError):
        save_question_version(invalid_data, is_new_question=True, conn=in_memory_db)
