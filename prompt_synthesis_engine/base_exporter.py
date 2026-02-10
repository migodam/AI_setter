from abc import ABC, abstractmethod
from typing import Dict, Any, List

class BaseExporter(ABC):
    """
    Abstract Base Class for all question exporters.
    All concrete exporters must implement the export_questions method.
    """
    @abstractmethod
    def export_questions(self, questions_data: List[Dict[str, Any]]) -> str:
        """
        Exports a list of question data dictionaries into a specific format (e.g., Markdown, LaTeX).
        
        Args:
            questions_data: A list of question dictionaries, each conforming to the Question schema.
        
        Returns:
            A string representing the exported content in the desired format.
        """
        pass

class ExporterNotFound(Exception):
    """Custom exception raised when a requested exporter is not found."""
    pass

def load_exporter(format_name: str) -> BaseExporter:
    """
    Dynamically loads an exporter based on its format name.
    
    Args:
        format_name: The name of the exporter format (e.g., "markdown", "json", "latex").
        
    Returns:
        An instance of a concrete BaseExporter subclass.
        
    Raises:
        ExporterNotFound: If no exporter is found for the given format name.
    """
    # This is a placeholder for a more sophisticated plugin loading mechanism.
    # For now, we'll hardcode known exporters.
    if format_name.lower() == "markdown":
        from exporter import MarkdownExporter # Existing MarkdownExporter
        return MarkdownExporter()
    elif format_name.lower() == "json":
        from json_exporter import JSONExporter # Existing JSONExporter
        return JSONExporter()
    elif format_name.lower() == "latex":
        from latex_exporter import LaTeXExporter # New LaTeX Exporter
        return LaTeXExporter()
    elif format_name.lower() == "pdf":
        from pdf_exporter import PDFExporter # New PDF Exporter
        return PDFExporter()
    # Add more formats here
    else:
        raise ExporterNotFound(f"No exporter found for format: {format_name}")

if __name__ == '__main__':
    # Example usage for testing
    class MockQuestion:
        def __init__(self, q_id):
            self.id = q_id
            self.question_type = "SINGLE_CHOICE"
            self.stem = "Sample Stem"
            self.knowledge_points = []
            self.answer = {}
            self.analysis = {}
            self.created_by = "mock"
        
        def dict(self):
            return {"id": self.id, "question_type": self.question_type, "stem": self.stem, 
                    "knowledge_points": self.knowledge_points, "answer": self.answer, 
                    "analysis": self.analysis, "created_by": self.created_by}

    # Dummy MarkdownExporter for testing load_exporter
    class MarkdownExporter(BaseExporter):
        def export_questions(self, questions_data: List[Dict[str, Any]]) -> str:
            return f"Mock Markdown Export for {len(questions_data)} questions."

    # Dummy JSONExporter for testing load_exporter
    class JSONExporter(BaseExporter):
        def export_questions(self, questions_data: List[Dict[str, Any]]) -> str:
            return json.dumps({"exported_format": "json", "questions": questions_data})

    # Test load_exporter
    try:
        md_exporter = load_exporter("markdown")
        print(md_exporter.export_questions([MockQuestion("q1").dict()]))
        
        json_exporter = load_exporter("json")
        print(json_exporter.export_questions([MockQuestion("q2").dict()]))

        load_exporter("pdf") # Should raise ExporterNotFound
    except ExporterNotFound as e:
        print(f"Caught expected error: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")
