from typing import Dict, Any, List
from prompt_synthesis_engine.models import Question # Import Pydantic models to work with structured data
from base_exporter import BaseExporter # Import the base exporter class

class MarkdownExporter(BaseExporter):
    """
    Exports a list of Question objects into a single formatted Markdown string.
    """
    def export_questions(self, questions_data: List[Dict[str, Any]]) -> str:
        markdown_parts = []
        
        for i, question_data in enumerate(questions_data):
            try:
                # Validate the input data using the Pydantic model to ensure it's a valid Question
                question = Question.model_validate(question_data)
            except Exception as e:
                # Log the error, but for export, we might just skip the problematic question or mark it.
                # For this MVP, we'll return an error for the whole export.
                return f"Error: Invalid question data provided for export. {e}"

            markdown_parts.append(f"## Question {i + 1}") # Add a question number

            # 1. Question Stem
            markdown_parts.append(f"**题目 (ID: {question.id})**")
            markdown_parts.append(question.stem)
            markdown_parts.append("\n")

            # 2. Options (for multiple choice)
            if question.question_type in ["SINGLE_CHOICE", "MULTIPLE_CHOICE"]:
                if question.answer and question.answer.options:
                    for option in question.answer.options:
                        markdown_parts.append(f"- **{option.key}**: {option.value}")
                    markdown_parts.append("\n")

            # 3. Correct Answer
            markdown_parts.append("**答案**")
            if question.answer:
                if hasattr(question.answer, 'correct_key') and question.answer.correct_key is not None:
                    markdown_parts.append(f"正确答案是 **{question.answer.correct_key}**。")
                elif hasattr(question.answer, 'reference_answer') and question.answer.reference_answer is not None:
                    markdown_parts.append(question.answer.reference_answer)
                else:
                    markdown_parts.append("未提供标准答案。")
            markdown_parts.append("\n")

            # 4. Analysis
            markdown_parts.append("**解析**")
            if question.analysis and question.analysis.stem:
                markdown_parts.append(question.analysis.stem)
                if question.analysis.steps:
                    markdown_parts.append("\n**解题步骤:**")
                    for j, step in enumerate(question.analysis.steps, 1):
                        markdown_parts.append(f"{j}. {step}")
            else:
                markdown_parts.append("未提供解析。")
            markdown_parts.append("\n")
            
            # 5. Knowledge Points
            if question.knowledge_points:
                markdown_parts.append("**涉及知识点:**")
                k_points_str = ", ".join([kp.name for kp in question.knowledge_points])
                markdown_parts.append(k_points_str)
            markdown_parts.append("\n---\n") # Separator between questions
        
        return "\n".join(markdown_parts)

if __name__ == '__main__':
    # Example Usage for direct testing
    sample_question_data = {
        "id": "q_mock_uuid_12345",
        "question_type": "SINGLE_CHOICE",
        "stem": "对于函数 f(x) = x^3 - 3x，其单调递减区间是？",
        "knowledge_points": [{
            "id": "math-k-001",
            "name": "函数单调性",
            "subject": "高中数学"
        }],
        "answer": {
            "options": [
                {"key": "A", "value": "(-∞, -1)"},
                {"key": "B", "value": "(-1, 1)"},
                {"key": "C", "value": "(1, +∞)"},
                {"key": "D", "value": "(-∞, +∞)"}
            ],
            "correct_key": "B"
        },
        "analysis": {
            "stem": "求导数 f'(x) = 3x^2 - 3。令 f'(x) < 0，解得 -1 < x < 1。",
            "steps": [
                "第一步：计算函数 f(x) 的导数，f'(x) = 3x^2 - 3。",
                "第二步：为了找到单调递减区间，令导数 f'(x) < 0。",
                "第三步：解不等式 3x^2 - 3 < 0，得到 x^2 < 1。",
                "第四步：解得 -1 < x < 1。因此，单调递减区间为 (-1, 1)。"
            ]
        },
        "created_by": "test-user"
    }
    
    exporter = MarkdownExporter()
    markdown_output = exporter.export_questions([sample_question_data])
    print("--- Generated Markdown ---")
    print(markdown_output)
    print("--------------------------")