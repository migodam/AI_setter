from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
import uuid

# This file is reconstructed based on analysis of agent.py, auth.py, and database.py
# It uses Pydantic v2 syntax.

class KnowledgePoint(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    subject: str

class OptionItem(BaseModel):
    key: str
    value: str

class Answer(BaseModel):
    options: Optional[List[OptionItem]] = None # Optional for non-multiple-choice questions
    correct_key: Optional[str] = None # Can be a key or a direct answer for fill-in-the-blank
    correct_value: Optional[str] = None # For fill-in-the-blank

class Analysis(BaseModel):
    stem: str
    steps: List[str]

class Question(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    question_type: str
    stem: str
    knowledge_points: List[KnowledgePoint]
    answer: Answer
    analysis: Analysis
    created_by: str
    version_id: Optional[str] = None # To be populated when saving

class User(BaseModel):
    user_id: str
    full_name: Optional[str] = None
    hashed_password: str
    disabled: Optional[bool] = False
