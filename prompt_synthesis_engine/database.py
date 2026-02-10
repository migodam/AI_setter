import sqlite3
import json
import uuid
import logging
from typing import List, Dict, Any, Optional
from fastapi import Depends # Added for get_db dependency
from passlib.context import CryptContext # Added for password hashing

from prompt_synthesis_engine.models import Question, User
from prompt_synthesis_engine.logger_config import logger
# Removed: from prompt_synthesis_engine.auth import get_password_hash # Moved to this file

DATABASE_FILE = "questions.db"

# Password Hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def get_password_hash(password: str) -> str:
    """Hashes a plain password."""
    return pwd_context.hash(password)

def _get_db_connection(conn: Optional[sqlite3.Connection] = None) -> sqlite3.Connection:
    """Helper to get a database connection. Creates a new one if not provided."""
    if conn:
        return conn
    return sqlite3.connect(DATABASE_FILE)

# Dependency
def get_db(): # Changed to def from async def because it's sync with sqlite3.connect
    conn = _get_db_connection()
    try:
        yield conn
    finally:
        conn.close()

def init_db(conn: Optional[sqlite3.Connection] = None):
    """Initializes the SQLite database and creates all necessary tables."""
    _conn = _get_db_connection(conn)
    cursor = _conn.cursor()
    # Questions table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id TEXT PRIMARY KEY,
            current_version_id TEXT NOT NULL,
            latest_data TEXT NOT NULL, -- Stores the JSON representation of the latest Question object
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    # Question versions table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS question_versions (
            version_id TEXT PRIMARY KEY,
            question_id TEXT NOT NULL,
            data TEXT NOT NULL, -- Stores the JSON representation of this specific version
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (question_id) REFERENCES questions (id)
        );
    """)
    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            hashed_password TEXT NOT NULL,
            full_name TEXT,
            disabled INTEGER DEFAULT 0
        );
    """)
    _conn.commit()
    # No close here, connection managed by DI
    logger.info("Database schema (questions, question_versions, users) initialized successfully.")

# --- User Functions ---

def create_user(user: User, conn: Optional[sqlite3.Connection] = None):
    """Creates a new user in the database."""
    _conn = _get_db_connection(conn)
    cursor = _conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (user_id, hashed_password, full_name, disabled) VALUES (?, ?, ?, ?)",
            (user.user_id, user.hashed_password, user.full_name, user.disabled)
        )
        _conn.commit()
        logger.info(f"User {user.user_id} created successfully.")
    except sqlite3.IntegrityError:
        logger.warning(f"Attempted to create a user that already exists: {user.user_id}")
        raise ValueError(f"User with ID {user.user_id} already exists.")
    # No close here, connection managed by DI

def get_user(user_id: str, conn: Optional[sqlite3.Connection] = None) -> Optional[User]:
    """Retrieves a user by user_id from the database."""
    _conn = _get_db_connection(conn)
    cursor = _conn.cursor()
    cursor.execute("SELECT user_id, hashed_password, full_name, disabled FROM users WHERE user_id = ?", (user_id,))
    user_data = cursor.fetchone()
    
    if user_data:
        return User(
            user_id=user_data[0],
            hashed_password=user_data[1],
            full_name=user_data[2],
            disabled=bool(user_data[3])
        )
    return None

# --- Question Functions ---

def save_question_version(question_data: Dict[str, Any], is_new_question: bool = False, conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """
    Saves a new version of a question.
    """
    try:
        validated_question = Question.model_validate(question_data)
        question_id = validated_question.id
        question_json = validated_question.model_dump_json()
        version_id = str(uuid.uuid4())
        logger.info(f"Preparing to save question ID: {question_id}, new version ID: {version_id}", extra={"question_id": question_id, "version_id": version_id})
    except Exception as e:
        logger.error(f"Invalid question data for saving version: {e}", exc_info=True)
        raise ValueError(f"Invalid question data for saving version: {e}")

    _conn = _get_db_connection(conn)
    cursor = _conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO question_versions (version_id, question_id, data, created_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP);
        """, (version_id, question_id, question_json))

        if is_new_question:
            logger.info(f"Inserting new question {question_id} into 'questions' table.", extra={"question_id": question_id})
            cursor.execute("""
                INSERT INTO questions (id, current_version_id, latest_data, created_at, updated_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
            """, (question_id, version_id, question_json))
        else:
            logger.info(f"Updating latest version for question {question_id} in 'questions' table.", extra={"question_id": question_id})
            cursor.execute("""
                UPDATE questions
                SET current_version_id = ?, latest_data = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?;
            """, (version_id, question_json, question_id))
        
        _conn.commit()
        logger.info(f"Question {question_id} version {version_id} saved successfully.", extra={"question_id": question_id, "version_id": version_id})
        
        question_data_with_version = question_data.copy()
        question_data_with_version['version_id'] = version_id
        return question_data_with_version
    except sqlite3.Error as e:
        _conn.rollback()
        logger.error(f"Database error while saving question {question_id}: {e}", exc_info=True)
        raise RuntimeError(f"Database error: {e}")
    # No close here, connection managed by DI

def get_question_latest_version(question_id: str, conn: Optional[sqlite3.Connection] = None) -> Optional[Dict[str, Any]]:
    """
    Retrieves the latest version of a question by its ID from the database.
    """
    logger.info(f"Attempting to retrieve latest version of question {question_id}.", extra={"question_id": question_id})
    _conn = _get_db_connection(conn)
    cursor = _conn.cursor()
    cursor.execute("SELECT latest_data FROM questions WHERE id = ?;", (question_id,))
    result = cursor.fetchone()
        
    if result:
        logger.info(f"Latest version of question {question_id} retrieved successfully.", extra={"question_id": question_id})
        return json.loads(result[0])
    logger.info(f"Latest version of question {question_id} not found.", extra={"question_id": question_id})
    return None

def get_question_version(question_id: str, version_id: str, conn: Optional[sqlite3.Connection] = None) -> Optional[Dict[str, Any]]:
    """
    Retrieves a specific version of a question.
    """
    logger.info(f"Attempting to retrieve version {version_id} for question {question_id}.", extra={"question_id": question_id, "version_id": version_id})
    _conn = _get_db_connection(conn)
    cursor = _conn.cursor()
    cursor.execute("SELECT data FROM question_versions WHERE question_id = ? AND version_id = ?;", (question_id, version_id))
    result = cursor.fetchone()
        
    if result:
        logger.info(f"Version {version_id} for question {question_id} retrieved successfully.", extra={"question_id": question_id, "version_id": version_id})
        return json.loads(result[0])
    logger.info(f"Version {version_id} for question {question_id} not found.", extra={"question_id": question_id, "version_id": version_id})
    return None

def get_question_history(question_id: str, conn: Optional[sqlite3.Connection] = None) -> List[Dict[str, Any]]:
    """
    Retrieves all historical versions for a given question ID.
    Returns a list of dictionaries with version_id and created_at.
    """
    logger.info(f"Attempting to retrieve history for question {question_id}.", extra={"question_id": question_id})
    _conn = _get_db_connection(conn)
    cursor = _conn.cursor()
    cursor.execute("SELECT version_id, created_at FROM question_versions WHERE question_id = ? ORDER BY created_at DESC;", (question_id,))
    results = cursor.fetchall()
    
    history = [{"version_id": row[0], "created_at": row[1]} for row in results]
    logger.info(f"Retrieved {len(history)} historical versions for question {question_id}.", extra={"question_id": question_id})
    return history

def rollback_question(question_id: str, target_version_id: str, conn: Optional[sqlite3.Connection] = None) -> Optional[Dict[str, Any]]:
    """
    Rolls back a question to a specific version and makes it the latest.
    """
    logger.info(f"Attempting to rollback question {question_id} to version {target_version_id}.", extra={"question_id": question_id, "target_version_id": target_version_id})
    _conn = _get_db_connection(conn)
    cursor = _conn.cursor()

    try:
        # 1. Get the target version's data
        cursor.execute("SELECT data FROM question_versions WHERE question_id = ? AND version_id = ?;", (question_id, target_version_id))
        target_version_data_raw = cursor.fetchone()
        if not target_version_data_raw:
            logger.warning(f"Target version {target_version_id} not found for question {question_id} during rollback.", extra={"question_id": question_id, "target_version_id": target_version_id})
            return None
        
        target_version_data = json.loads(target_version_data_raw[0])

        # 2. Update the 'questions' table to point to this rolled-back version
        cursor.execute("""
            UPDATE questions
            SET current_version_id = ?, latest_data = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?;
        """, (target_version_id, json.dumps(target_version_data, ensure_ascii=False), question_id))
        
        _conn.commit()
        logger.info(f"Question {question_id} successfully rolled back to version {target_version_id}.", extra={"question_id": question_id, "target_version_id": target_version_id})
        return target_version_data
    except sqlite3.Error as e:
        _conn.rollback()
        logger.error(f"Database error during rollback for question {question_id} to version {target_version_id}: {e}", exc_info=True)
        raise RuntimeError(f"Database error: {e}")
    # No close here, connection managed by DI

def get_all_latest_questions(conn: Optional[sqlite3.Connection] = None) -> List[Dict[str, Any]]:
    """
    Retrieves all latest versions of questions from the database.
    """
    logger.info("Attempting to retrieve all latest questions.")
    _conn = _get_db_connection(conn)
    cursor = _conn.cursor()
    cursor.execute("SELECT latest_data FROM questions;")
    results = cursor.fetchall()
        
    all_questions = [json.loads(row[0]) for row in results]
    logger.info(f"Retrieved {len(all_questions)} latest questions from database.")
    return all_questions

if __name__ == '__main__':
    # Example usage for creating a test user
    init_db()
    
    # Create a test user
    try:
        test_user = User(
            user_id="testuser",
            hashed_password=get_password_hash("testpassword"),
            full_name="Test User",
            disabled=False
        )
        create_user(test_user)
    except ValueError as e:
        print(e) # User might already exist from previous run

    retrieved_user = get_user("testuser")
    print(f"Retrieved user: {retrieved_user.model_dump() if retrieved_user else 'Not found'}") # Pydantic v2
