import json
from typing import Dict, Any, List

from base_exporter import BaseExporter
from models import Question # For validation

class JSONExporter(BaseExporter):
    """
    Exports a list of Question objects into a single JSON string.
    """
    def export_questions(self, questions_data: List[Dict[str, Any]]) -> str:
        # Validate each question against the Pydantic model before exporting
        validated_questions = []
        for q_data in questions_data:
            try:
                validated_questions.append(Question.parse_obj(q_data).dict())
            except Exception as e:
                # Optionally, log the error and skip invalid questions,
                # or raise an error for the entire export.
                raise ValueError(f"Invalid question data detected during JSON export: {e}")
        
        # Return as a pretty-printed JSON array
        return json.dumps(validated_questions, indent=2, ensure_ascii=False)

if __name__ == '__main__':
    # Example usage
    sample_question_data = {
        "id": "q_json_test_001",
        "question_type": "SINGLE_CHOICE",
        "stem": "What is the capital of Japan?",
        "knowledge_points": [],
        "answer": {"correct_key": "C", "options": [{"key": "A", "value": "Beijing"}, {"key": "B", "value": "Seoul"}, {"key": "C", "value": "Tokyo"}]},
        "analysis": {"stem": "Tokyo is the capital.", "steps": []},
        "created_by": "test-user"
    }

    exporter = JSONExporter()
    json_output = exporter.export_questions([sample_question_data])
    print("--- Generated JSON ---")
    print(json_output)
    print("----------------------")
