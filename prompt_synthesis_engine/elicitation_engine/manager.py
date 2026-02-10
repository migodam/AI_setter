import uuid
import time
import json
import sqlite3
import re
from typing import Dict, Any, List, Optional, Type
import os # To load prompts from file

from prompt_synthesis_engine.elicitation_engine.models import InitialRequest, ElicitedRequirements, QuestionTypeConfig, DifficultyConfig, ClarificationQuestion, ClarificationState, ClarificationResponse, LLMElicitationOutput
from prompt_synthesis_engine.logger_config import logger
from prompt_synthesis_engine.models import Question # Main project's Question model for final validation
from openai import OpenAI
from pydantic_settings import BaseSettings
from pydantic import ValidationError

# --- Prompt Loading ---
def load_elicitation_prompt(filename: str) -> str:
    """Loads a prompt template from the prompt_templates directory."""
    try:
        path = os.path.join(os.path.dirname(__file__), "..", "prompt_templates", filename)
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        logger.error(f"FATAL: Prompt template file not found: {filename}")
        raise

LLM_ELICITATION_SYSTEM_PROMPT = load_elicitation_prompt("requirement_elicitation.txt")


# --- LLM Client Setup for this module ---
class ElicitationSettings(BaseSettings):
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
try:
    settings = ElicitationSettings()
    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY not found.")
    llm_client = OpenAI(api_key=settings.openai_api_key)
except (ValidationError, ValueError) as e:
    logger.critical(f"FATAL: OpenAI API key is not configured for Elicitation Engine. {e}")
    llm_client = None

# Database setup for elicitation sessions
ELICITATION_DB_FILE = "elicitation_sessions.db"

def init_elicitation_db():
    """Initializes the SQLite database for elicitation sessions."""
    conn = sqlite3.connect(ELICITATION_DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            session_id TEXT PRIMARY KEY,
            state_json TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.commit()
    conn.close()
    logger.info("Elicitation database initialized.")

def _save_session_state(session_state: ClarificationState):
    """Saves or updates a clarification session state in the database."""
    conn = sqlite3.connect(ELICITATION_DB_FILE)
    cursor = conn.cursor()
    session_json = session_state.model_dump_json(exclude_none=True)
    cursor.execute("""
        INSERT OR REPLACE INTO sessions (session_id, state_json, updated_at)
        VALUES (?, ?, CURRENT_TIMESTAMP);
    """, (session_state.session_id, session_json))
    conn.commit()
    conn.close()
    logger.debug(f"Session {session_state.session_id} state saved.", extra={"session_id": session_state.session_id})

def _get_session_state(session_id: str) -> Optional[ClarificationState]:
    """Retrieves a clarification session state from the database."""
    conn = sqlite3.connect(ELICITATION_DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT state_json FROM sessions WHERE session_id = ?;", (session_id,))
    result = cursor.fetchone()
    conn.close()
    if result:
        return ClarificationState.parse_raw(result[0])
    return None

class RequirementElicitationEngine:
    """
    Manages multi-round clarification dialogues to elicit precise requirements from teachers using an LLM.
    """
    def __init__(self):
        self.llm_model = "gpt-4-turbo"
        logger.info("RequirementElicitationEngine initialized with LLM-driven logic.")

    def _call_elicitation_llm(self, session_state: ClarificationState) -> LLMElicitationOutput:
        """
        Calls an LLM with the current conversation state to get parsed requirements
        and the next clarification question.
        """
        if not llm_client:
            raise RuntimeError("LLM client for elicitation is not configured. Check OPENAI_API_KEY.")
            
        # Prepare conversation history for the LLM
        messages = [{"role": "system", "content": LLM_ELICITATION_SYSTEM_PROMPT}]
        messages.append({"role": "user", "content": f"Initial request: '{session_state.initial_request.raw_text_input}'"})
        for interaction in session_state.history:
            messages.append({"role": "assistant", "content": interaction['question']})
            messages.append({"role": "user", "content": interaction['user_response']})

        logger.debug("Calling elicitation LLM with conversation history.", extra={"session_id": session_state.session_id})
        
        completion = llm_client.chat.completions.create(
            model=self.llm_model,
            messages=messages,
            response_format={"type": "json_object"}
        )
        llm_response_str = completion.choices[0].message.content
        return LLMElicitationOutput.parse_raw(llm_response_str)


    def start_elicitation(self, initial_request: InitialRequest) -> ClarificationState:
        """
        Initiates a new elicitation session.
        """
        session_id = str(uuid.uuid4())
        logger.info(f"Starting new LLM-driven elicitation session {session_id}.", extra={"session_id": session_id})
        
        session = ClarificationState(
            session_id=session_id,
            initial_request=initial_request.model_dump(),
            current_requirements=ElicitedRequirements(), # Start with empty requirements
            created_at=time.time(),
            updated_at=time.time()
        )
        
        self._evaluate_and_set_next_step_with_llm(session)
        _save_session_state(session)
        return session

    def process_response(self, session_id: str, response: ClarificationResponse) -> ClarificationState:
        """
        Processes a user's response using an LLM and updates the session state.
        """
        session = _get_session_state(session_id)
        if not session:
            logger.warning(f"Attempted to process response for non-existent session {session_id}.", extra={"session_id": session_id})
            raise ValueError(f"Session {session_id} not found.")
        
        if not session.next_question or session.is_ready_for_generation:
            raise ValueError(f"Session {session_id} is not awaiting a response or is already finalized.")

        session.history.append({
            "question": session.next_question.question,
            "user_response": response.user_response,
            "timestamp": time.time()
        })
        
        self._evaluate_and_set_next_step_with_llm(session)
        
        _save_session_state(session)
        return session

    def get_session_state(self, session_id: str) -> Optional[ClarificationState]:
        return _get_session_state(session_id)
    
    def _evaluate_and_set_next_step_with_llm(self, session: ClarificationState):
        """
        Calls the LLM to get the latest state and updates the session object.
        """
        try:
            llm_output = self._call_elicitation_llm(session)
            
            session.current_requirements = llm_output.parsed_requirements
            session.next_question = llm_output.next_clarification_question
            
            if llm_output.status == "READY_FOR_GENERATION":
                session.is_ready_for_generation = True
                session.final_generation_request = self._construct_final_generation_request(llm_output.parsed_requirements)
                logger.info(f"Session {session.session_id}: Ready for generation based on LLM analysis.", extra={"session_id": session.session_id, "final_request": session.final_generation_request})
            else: # AWAITING_CLARIFICATION
                session.is_ready_for_generation = False
                logger.debug(f"Session {session.session_id}: Awaiting clarification based on LLM analysis.", extra={"session_id": session.session_id})

        except Exception as e:
            logger.error(f"Error during LLM-driven elicitation for session {session.session_id}: {e}", exc_info=True)
            # You might want to set an error state on the session here
            session.next_question = ClarificationQuestion(question="An internal error occurred. Please try starting a new request.")
            session.is_ready_for_generation = False
        
        session.updated_at = time.time()


    def _construct_final_generation_request(self, req: ElicitedRequirements) -> Dict[str, Any]:
        """
        Constructs the final payload for the generate_question endpoint from elicited requirements.
        """
        final_payload = {
            "generation_config": {
                "question_type": "SINGLE_CHOICE", # Default, needs refinement for multiple types
                "count": 1,
                "difficulty": req.difficulty.dict() if req.difficulty else {"expected_value": 3.0, "variance": 1.0},
                "include_analysis": req.include_analysis if req.include_analysis is not None else True,
                "include_rubric": req.include_rubric if req.include_rubric is not None else True,
            },
            "knowledge_points_details": [{"id": f"elicited-{t}", "name": t, "subject": req.subject} for t in req.topics],
            "subject": req.subject,
            "gradeLevel": req.grade_level or "高二"
        }

        if req.question_types:
            final_payload['generation_config']['question_type'] = req.question_types[0].type
            final_payload['generation_config']['count'] = sum(qt.count for qt in req.question_types)
        
        logger.debug("Final generation request constructed.", extra={"final_payload": final_payload})
        return final_payload

# Global instance for FastAPI
elicitation_engine = RequirementElicitationEngine()
