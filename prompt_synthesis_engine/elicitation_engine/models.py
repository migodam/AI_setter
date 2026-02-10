from typing import List, Dict, Any, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict

# --- Input Request ---
class InitialRequest(BaseModel):
    raw_text_input: str = Field(..., description="Teacher's raw natural language request.")
    user_id: str = Field("anonymous", description="ID of the user, 'anonymous' for MVP.")

# --- Elicited Requirements ---
class QuestionTypeConfig(BaseModel):
    type: str # e.g., "SINGLE_CHOICE", "ESSAY"
    count: int = Field(1, ge=1) # Number of questions of this type

class DifficultyConfig(BaseModel):
    expected_value: float = Field(3.0, ge=1.0, le=5.0) # 1.0 (easy) to 5.0 (hard)
    variance: float = Field(1.0, ge=0.0) # How much variation in difficulty

class ElicitedRequirements(BaseModel):
    subject: Optional[str] = Field("高中数学", description="Subject, defaults to '高中数学' for MVP.")
    grade_level: Optional[str] = None # e.g., "高一", "高二", "高三"
    question_types: List[QuestionTypeConfig] = []
    difficulty: Optional[DifficultyConfig] = None
    topics: List[str] = [] # e.g., ["函数单调性"]
    include_analysis: Optional[bool] = None # Must include analysis
    include_rubric: Optional[bool] = None # Must include rubric/scoring points
    # Add more fields from MVP clarification set as needed
    
    # Non-MVP, but good for future:
    # material_provided: bool = False
    # material_content: Optional[str] = None
    # desired_export_formats: List[str] = [] # PDF, LaTeX for MVP

# --- Clarification State ---
class ClarificationQuestion(BaseModel):
    question: str
    options: Optional[List[str]] = None
    field_to_clarify: Optional[str] = None # Internal field name this question is trying to clarify

class ClarificationState(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    session_id: str
    initial_request: InitialRequest
    current_requirements: ElicitedRequirements
    history: List[Dict[str, Any]] = [] # Stores Q&A pairs of the clarification
    next_question: Optional[ClarificationQuestion] = None # The question to ask the user next
    is_ready_for_generation: bool = False
    final_generation_request: Optional[Dict[str, Any]] = None # The final payload for generate_question endpoint
    created_at: float
    updated_at: float

# --- User Response for Clarification ---
class ClarificationResponse(BaseModel):
    session_id: str
    user_response: str
    
# --- New Model for LLM-driven Elicitation ---
class LLMElicitationOutput(BaseModel):
    """
    Defines the structured output expected from the LLM when it analyzes a user request.
    """
    parsed_requirements: ElicitedRequirements = Field(
        ..., 
        description="The requirements parsed from the user's text."
    )
    next_clarification_question: Optional[ClarificationQuestion] = Field(
        None, 
        description="The next question to ask the user if more information is needed. If null, the requirements are considered complete."
    )
    status: Literal["READY_FOR_GENERATION", "AWAITING_CLARIFICATION"] = Field(
        ...,
        description="The status based on the LLM's analysis of the user's request."
    )