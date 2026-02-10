import json
from typing import Dict, Any, List
from jinja2 import Environment, FileSystemLoader
import os

from prompt_synthesis_engine.base_exporter import BaseExporter
from prompt_synthesis_engine.models import Question # For validation

# Load LaTeX templates
# Assuming templates are in 'prompt_synthesis_engine/templates/latex'
LATEX_TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "templates", "latex")
latex_env = Environment(
    loader=FileSystemLoader(LATEX_TEMPLATES_DIR),
    block_start_string='\BLOCK{', block_end_string='}',
    variable_start_string='\VAR{', variable_end_string='}',
    comment_start_string='\#{', comment_end_string='}',
    line_statement_prefix='%%',
    line_comment_prefix='%#',
    trim_blocks=True,
    lstrip_blocks=True
)

class LaTeXExporter(BaseExporter):
    """
    Exports a list of Question objects into a single formatted LaTeX string.
    """
    def __init__(self):
        self.template = latex_env.get_template("question_paper.tex")

    def export_questions(self, questions_data: List[Dict[str, Any]]) -> str:
        validated_questions = []
        for q_data in questions_data:
            try:
                validated_questions.append(Question.parse_obj(q_data))
            except Exception as e:
                raise ValueError(f"Invalid question data detected during LaTeX export: {e}")
        
        # Prepare data for template
        template_data = {
            "title": "高中数学练习",
            "date": "2026年2月10日", # Placeholder
            "questions": []
        }

        for i, q in enumerate(validated_questions):
            question_context = {
                "num": i + 1,
                "stem": q.stem,
                "question_type": q.question_type,
                "options": [],
                "correct_answer": "",
                "analysis_stem": "",
                "analysis_steps": [],
                "knowledge_points": ", ".join([kp.name for kp in q.knowledge_points]) if q.knowledge_points else ""
            }
            
            if q.answer:
                if q.question_type in ["SINGLE_CHOICE", "MULTIPLE_CHOICE"] and q.answer.options:
                    question_context["options"] = [{"key": opt.key, "value": opt.value} for opt in q.answer.options]
                    question_context["correct_answer"] = f"	extbf{{{q.answer.correct_key}}}"
                elif q.answer.correct_value:
                    question_context["correct_answer"] = q.answer.correct_value

            if q.analysis:
                question_context["analysis_stem"] = q.analysis.stem
                question_context["analysis_steps"] = q.analysis.steps
            
            template_data["questions"].append(question_context)

        return self.template.render(template_data)

if __name__ == '__main__':
    # Example usage:
    # This requires 'prompt_synthesis_engine/templates/latex/question_paper.tex' to exist
    # Create dummy template directory and file for local testing
    os.makedirs(LATEX_TEMPLATES_DIR, exist_ok=True)
    with open(os.path.join(LATEX_TEMPLATES_DIR, "question_paper.tex"), "w", encoding="utf-8") as f:
        f.write(r"""
\documentclass{article}
\usepackage{ctex} % For Chinese characters
\usepackage{amsmath} % For math equations
\usepackage{enumitem} % For custom list environments
\usepackage{geometry}
\geometry{a4paper, margin=1in}

	itle{\VAR{ title }}
\author{}
\date{\VAR{ date }}

\begin{document}
\maketitle

\section*{题目}
\BLOCK{ for question in questions }
\subsection*{第\VAR{ question.num }题}
\VAR{ question.stem }

\BLOCK{ if question.question_type in ["SINGLE_CHOICE", "MULTIPLE_CHOICE"] }
\begin{itemize}[label=\alph*)]
\BLOCK{ for option in question.options }
    \item \VAR{ option.value }
\BLOCK{ endfor }
\end{itemize}
\BLOCK{ endif }

\vspace{0.5cm} % Space between question and answer
\BLOCK{ endfor }

\section*{答案与解析}
\BLOCK{ for question in questions }
\subsection*{第\VAR{ question.num }题 答案}
\VAR{ question.correct_answer }

\subsubsection*{解析}
\VAR{ question.analysis_stem }
\BLOCK{ if question.analysis_steps }
\begin{enumerate}
\BLOCK{ for step in question.analysis_steps }
    \item \VAR{ step }
\BLOCK{ endfor }
\end{enumerate}
\BLOCK{ endif }
\BLOCK{ endfor }

\end{document}
""")

    sample_question_data = [
        {
            "id": "q_latex_test_001",
            "question_type": "SINGLE_CHOICE",
            "stem": r"设函数 $f(x) = x^2 - 2x + 3$，则 $f(x)$ 的最小值是：",
            "knowledge_points": [{"id": "math-k-001", "name": "二次函数", "subject": "高中数学"}],
            "answer": {
                "options": [
                    {"key": "A", "value": "1"},
                    {"key": "B", "value": "2"},
                    {"key": "C", "value": "3"},
                    {"key": "D", "value": "4"}
                ],
                "correct_key": "B"
            },
            "analysis": {
                "stem": r"函数 $f(x) = x^2 - 2x + 3 = (x-1)^2 + 2$。当 $x=1$ 时，$f(x)$ 取得最小值 $2$。",
                "steps": [
                    r"将函数配方：$f(x) = (x^2 - 2x + 1) + 2 = (x-1)^2 + 2$。",
                    r"根据二次函数的性质，当 $(x-1)^2 = 0$，即 $x=1$ 时，$f(x)$ 取得最小值。",
                    r"最小值是 $f(1) = 2$。"
                ]
            },
            "created_by": "test-user"
        }
    ]

    exporter = LaTeXExporter()
    latex_output = exporter.export_questions(sample_question_data)
    print("--- Generated LaTeX ---")
    print(latex_output)
    print("----------------------")
