import uuid
import time
import json
from typing import Dict, Any, List, Optional

from logger_config import logger # Import the configured logger

class ClarificationSession:
    """Represents a single multi-round clarification session."""
    def __init__(self, initial_request: Dict[str, Any], session_id: Optional[str] = None):
        self.session_id = session_id if session_id else str(uuid.uuid4())
        self.initial_request = initial_request
        self.history: List[Dict[str, Any]] = [] # Stores Q&A pairs of the clarification
        self.current_state: str = "PENDING_CLARIFICATION" # "PENDING_CLARIFICATION", "READY_FOR_GENERATION", "ERROR"
        self.current_clarification_question: Optional[str] = None
        self.final_generation_request: Optional[Dict[str, Any]] = None
        self.created_at: float = time.time()
        self.updated_at: float = time.time()
        logger.info(f"Clarification session {self.session_id} initiated.", extra={"session_id": self.session_id})

    def add_interaction(self, question: str, response: str):
        """Adds a question-response pair to the history."""
        self.history.append({"question": question, "response": response, "timestamp": time.time()})
        self.updated_at = time.time()
        logger.debug(f"Session {self.session_id}: Added interaction.", extra={"session_id": self.session_id})

    def set_clarification_question(self, question: str):
        """Sets the current question to ask the user."""
        self.current_clarification_question = question
        self.current_state = "AWAITING_USER_RESPONSE"
        self.updated_at = time.time()
        logger.debug(f"Session {self.session_id}: Set clarification question.", extra={"session_id": self.session_id})

    def finalize_generation_request(self, final_request: Dict[str, Any]):
        """Finalizes the request ready for question generation."""
        self.final_generation_request = final_request
        self.current_state = "READY_FOR_GENERATION"
        self.updated_at = time.time()
        logger.info(f"Clarification session {self.session_id}: Finalized generation request.", extra={"session_id": self.session_id})

    def to_dict(self):
        """Converts the session object to a dictionary for storage/API response."""
        return {
            "session_id": self.session_id,
            "initial_request": self.initial_request,
            "history": self.history,
            "current_state": self.current_state,
            "current_clarification_question": self.current_clarification_question,
            "final_generation_request": self.final_generation_request,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }

class ClarificationManager:
    """Manages multiple clarification sessions."""
    def __init__(self):
        self.sessions: Dict[str, ClarificationSession] = {}
        logger.info("ClarificationManager initialized.")

    def create_session(self, initial_request: Dict[str, Any]) -> ClarificationSession:
        """Creates and returns a new clarification session."""
        session = ClarificationSession(initial_request)
        self.sessions[session.session_id] = session
        return session

    def get_session(self, session_id: str) -> Optional[ClarificationSession]:
        """Retrieves a session by its ID."""
        return self.sessions.get(session_id)

    def process_user_response(self, session_id: str, user_response: str) -> ClarificationSession:
        """
        Processes a user's response for a given session.
        This is where the core logic for interpreting responses and formulating
        next clarification questions or finalizing the prompt would go.
        For MVP, this will be a simplified flow.
        """
        session = self.get_session(session_id)
        if not session:
            logger.warning(f"Attempted to process response for non-existent session {session_id}.", extra={"session_id": session_id})
            raise ValueError(f"Session {session_id} not found.")

        if session.current_state != "AWAITING_USER_RESPONSE" or not session.current_clarification_question:
            logger.warning(f"Session {session_id} is not awaiting a user response.", extra={"session_id": session_id, "current_state": session.current_state})
            raise ValueError(f"Session {session_id} is not awaiting a user response.")

        session.add_interaction(session.current_clarification_question, user_response)
        
        # --- MVP Logic for Clarification ---
        # This is very basic. In a real system, an LLM would analyze 'user_response'
        # and 'initial_request' to refine the 'final_generation_request'.

        # If the last question was about missing topic, and user provides one
        if "topic" in session.current_clarification_question.lower() and user_response:
            logger.info(f"Session {session_id}: User provided topic '{user_response}'.", extra={"session_id": session_id})
            # Assume user_response is the missing topic
            final_req = session.initial_request.copy()
            final_req['knowledge_points_details'] = [{'id': 'user-provided', 'name': user_response, 'subject': final_req.get('subject', '未知')}]
            # We assume initial request had some placeholder or was missing
            
            # Here, we need to merge the initial request with the clarified info
            # For this MVP, we will directly update the knowledge_points_details
            # and then finalize.
            
            # More complex: LLM decides if more clarification is needed
            # For simplicity, if a topic is provided, we assume ready.
            session.finalize_generation_request(final_req)
            logger.info(f"Session {session_id} ready for generation after topic clarification.", extra={"session_id": session_id})
        else:
            # For simplicity, if no specific logic, just return to pending and ask same question again
            session.set_clarification_question("我需要更多信息。您能提供更多细节吗？")
            logger.info(f"Session {session_id}: Re-asked generic clarification.", extra={"session_id": session_id})

        return session

    def determine_clarification_needed(self, initial_request: Dict[str, Any]) -> Optional[str]:
        """
        Determines if clarification is needed for an initial generation request.
        For MVP, checks for a missing topic in generation_config.
        """
        generation_config = initial_request.get('generation_config', {})
        knowledge_points_details = initial_request.get('knowledge_points_details', [])
        
        # Simple check for MVP: if no specific knowledge points are provided, ask for topic
        if not knowledge_points_details or not knowledge_points_details[0].get('name'):
            logger.info("Clarification needed: Missing topic in initial request.", extra={"initial_request_summary": initial_request.get('generation_config')})
            return "为了生成更精确的题目，您能提供具体的知识点或主题吗？例如：函数单调性，三角函数等。"
        
        logger.info("No immediate clarification needed for initial request.", extra={"initial_request_summary": initial_request.get('generation_config')})
        return None

if __name__ == '__main__':
    # Example usage for testing ClarificationManager
    from logger_config import setup_logging
    setup_logging()

    manager = ClarificationManager()

    # --- Test Case 1: Clarification needed ---
    initial_req_1 = {
        "generation_config": {
            "question_type": "SINGLE_CHOICE",
            "count": 1,
            "difficulty": {"expected_value": 3.0, "variance": 1.0}
        },
        "subject": "高中数学",
        "gradeLevel": "高二"
    }
    logger.info("--- Test Case 1: Initial request needs clarification ---")
    session1 = manager.create_session(initial_req_1)
    clarification_q = manager.determine_clarification_needed(session1.initial_request)
    if clarification_q:
        session1.set_clarification_question(clarification_q)
        logger.info(f"Session {session1.session_id} asks: {session1.current_clarification_question}")
        
        # User responds
        user_resp = "函数单调性"
        session1 = manager.process_user_response(session1.session_id, user_resp)
        logger.info(f"Session {session1.session_id} state: {session1.current_state}")
        if session1.final_generation_request:
            logger.info(f"Final request: {session1.final_generation_request}")
        
    # --- Test Case 2: No clarification needed ---
    initial_req_2 = {
        "generation_config": {
            "question_type": "SINGLE_CHOICE",
            "count": 1,
            "difficulty": {"expected_value": 3.0, "variance": 1.0}
        },
        "knowledge_points_details": [{"id": "user-provided", "name": "三角函数", "subject": "高中数学"}],
        "subject": "高中数学",
        "gradeLevel": "高二"
    }
    logger.info("--- Test Case 2: Initial request needs no clarification ---")
    session2 = manager.create_session(initial_req_2)
    clarification_q_2 = manager.determine_clarification_needed(session2.initial_request)
    if not clarification_q_2:
        session2.finalize_generation_request(session2.initial_request)
        logger.info(f"Session {session2.session_id} state: {session2.current_state}")
        logger.info(f"Final request: {session2.final_generation_request}")

    # --- Test Case 3: Invalid session ---
    logger.info("--- Test Case 3: Invalid session ID ---")
    try:
        manager.process_user_response("non-existent-session", "some response")
    except ValueError as e:
        logger.error(f"Caught expected error: {e}")
