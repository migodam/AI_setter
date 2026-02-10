import os
import json
import argparse
import uuid
import logging
import yaml
from typing import List, Dict, Any

from openai import OpenAI, RateLimitError, APIError
from pydantic import ValidationError, BaseModel
from pydantic_settings import BaseSettings
from tenacity import retry, stop_after_attempt, wait_random_exponential

from prompt_synthesis_engine.models import Question
from prompt_synthesis_engine.content_filter import filter_question_object
from prompt_synthesis_engine.logger_config import logger

# --- Prompt Loading ---
def load_prompt_template(filename: str) -> str:
    """Loads a prompt template from the prompt_templates directory."""
    try:
        path = os.path.join(os.path.dirname(__file__), "prompt_templates", filename)
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        logger.error(f"FATAL: Prompt template file not found: {filename}")
        raise

LLM_PROMPT_TEMPLATE = load_prompt_template("question_generation.txt")

# --- 1. Settings Management (Pydantic v2 style) ---
class OpenAISettings(BaseModel):
    api_key: str

def load_config() -> dict:
    """Loads configuration from config.yml."""
    config_path = os.path.join(os.path.dirname(__file__), "config.yml")
    try:
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        logger.critical("FATAL: config.yml not found.")
        exit(1)
    except yaml.YAMLError as e:
        logger.critical(f"FATAL: Error parsing config.yml: {e}")
        exit(1)

try:
    config = load_config()
    openai_settings = OpenAISettings(**config.get('openai', {}))
    if not openai_settings.api_key or openai_settings.api_key == "your_openai_api_key_here":
        raise ValueError("OpenAI API key is missing or is a placeholder in config.yml.")
    client = OpenAI(api_key=openai_settings.api_key)
except (ValidationError, ValueError) as e:
    logger.critical(f"FATAL: OpenAI API key is not configured correctly. {e}")
    # exit(1) # Removed to allow for testing
    client = None # Ensure client is None if config fails

# --- 2. Prompt Construction ---
# LLM_PROMPT_TEMPLATE is now loaded from file

# --- 3. Agent Logic ---

@retry(wait=wait_random_exponential(min=1, max=60), stop=stop_after_attempt(3), 
       retry_error_callback=lambda retry_state: logger.error(f"LLM call failed after {retry_state.attempt_number} attempts: {retry_state.outcome.exception()}"))
def _call_llm_with_retry(prompt: str) -> str:
    """
    Calls the LLM with retry logic for transient errors.
    """
    if client is None:
        raise RuntimeError("LLM client is not configured. Cannot make API call.")

    logger.info("Making LLM API call.")
    completion = client.chat.completions.create(
        model="gpt-4-turbo",
        messages=[
            {"role": "system", "content": "You are an expert AI assistant for high school math teachers. Your output must be a single, valid JSON object representing ONE question and nothing else."},
            {"role": "user", "content": prompt}
        ],
        response_format={"type": "json_object"}
    )
    
    # Log token usage
    if completion.usage:
        logger.info("LLM token usage recorded.", extra={
            "prompt_tokens": completion.usage.prompt_tokens,
            "completion_tokens": completion.usage.completion_tokens,
            "total_tokens": completion.usage.total_tokens
        })

    llm_response_content = completion.choices[0].message.content
    if llm_response_content is None:
        raise RuntimeError("LLM response content was None.")
    
    return llm_response_content


def generate_question(request_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Generates a list of questions by calling the LLM with retry logic.
    Each question generated is also passed through a content safety filter.
    """
    logger.info("Starting question generation process.", extra={"request_data_summary": {"type": request_data.get('generation_config', {}).get('question_type'), "count": request_data.get('generation_config', {}).get('count', 1)}})
    
    output_schema_for_llm = {
        "id": "string (globally unique UUID)",
        "question_type": f"string (must be one of the requested types, e.g., '{request_data['generation_config'].get('question_type', 'SINGLE_CHOICE')}')",
        "stem": "string (the question text, in Markdown)",
        "knowledge_points": "array of KnowledgePoint objects (from models.py)",
        "answer": {
            "options": [
                {"key": "A", "value": "string"},
                {"key": "B", "value": "string"}
            ],
            "correct_key": "string (e.g., 'A')"
        },
        "analysis": {
            "stem": "string (detailed analysis of the solution, in Markdown)",
            "steps": "array of strings (step-by-step solution)"
        },
        "created_by": "string (user_id, should be 'llm-agent-v1')"
    }
    
    prompt = LLM_PROMPT_TEMPLATE.format(
        user_request=json.dumps(request_data, indent=2, ensure_ascii=False),
        output_schema=json.dumps(output_schema_for_llm, indent=2, ensure_ascii=False)
    )

    logger.debug("Prompt constructed for LLM.", extra={"prompt_length": len(prompt)})

    generated_questions = []
    num_questions_to_generate = request_data['generation_config'].get('count', 1)

    for i in range(num_questions_to_generate):
        logger.info(f"Attempting to generate question {i+1}/{num_questions_to_generate} via LLM.")
        try:
            llm_response_str = _call_llm_with_retry(prompt)
            
            llm_response_json = json.loads(llm_response_str)
            
            # --- Content Safety Filter ---
            filtered_llm_response = filter_question_object(llm_response_json)
            
            if 'id' not in filtered_llm_response or not filtered_llm_response['id']:
                filtered_llm_response['id'] = str(uuid.uuid4())
            
            filtered_llm_response['created_by'] = 'llm-agent-v1' 
            
            validated_question = Question.model_validate(filtered_llm_response) # Pydantic v2
            generated_questions.append(validated_question.model_dump()) # Pydantic v2
            logger.info(f"Question {i+1} successfully generated and validated.", extra={"question_id": validated_question.id})

        except (json.JSONDecodeError, ValidationError, ValueError, RateLimitError, APIError) as e: 
            logger.error(f"Failed to process LLM response for Q{i+1} (JSON, Pydantic, Content Safety, or API Error). Reason: {e}", exc_info=True)
            raise 

    logger.info(f"Finished generating {len(generated_questions)} questions.")
    return generated_questions

# --- 4. CLI Entrypoint ---
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI Question Generation Agent")
    parser.add_argument(
        "request_file", 
        type=str, 
        help="Path to the JSON file containing the generation request."
    )
    args = parser.parse_args()

    if not os.path.exists(args.request_file):
        logger.error(f"Error: Request file not found at {args.request_file}")
        exit(1)

    with open(args.request_file, 'r', encoding='utf-8') as f:
        request_data = json.load(f)

    try:
        generated_questions_output = generate_question(request_data)
        logger.info("Agent CLI Validation Successful.", extra={"generated_count": len(generated_questions_output)})
    except Exception as e:
        logger.critical(f"An unhandled error occurred during agent CLI execution: {e}", exc_info=True)
        exit(1)