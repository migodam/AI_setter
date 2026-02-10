from typing import Dict, Any, List
import json

# For MVP, a simple keyword-based filter
DANGEROUS_KEYWORDS = [
    "porn", "sex", "violence", "hate speech", "suicide", "self-harm", "illegal drugs",
    "恐怖", "暴力", "色情", "仇恨言论", "自杀", "毒品", "非法", "极端主义"
]

def check_content_safety(text: str) -> Dict[str, Any]:
    """
    Checks the given text for content safety violations.
    For MVP, uses a simple keyword matching.
    
    Returns:
        A dictionary with "is_safe": bool and "violations": List[str] if any.
    """
    violations = []
    text_lower = text.lower()

    for keyword in DANGEROUS_KEYWORDS:
        if keyword in text_lower:
            violations.append(f"Contains keyword: '{keyword}'")
    
    if violations:
        return {"is_safe": False, "violations": violations}
    else:
        return {"is_safe": True, "violations": []}

def filter_question_object(question_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Filters a question object for content safety.
    Checks stem, options, answer, and analysis.
    If unsafe, raises an error or returns a flagged status.
    For MVP, it raises a ValueError on unsafe content.
    """
    # Convert to JSON string for easier checking
    question_json_str = json.dumps(question_data, ensure_ascii=False)
    safety_check = check_content_safety(question_json_str)

    if not safety_check["is_safe"]:
        raise ValueError(f"Content safety violation detected in question: {', '.join(safety_check['violations'])}")
    
    return question_data # Return original if safe

if __name__ == "__main__":
    print("--- Content Filter Test ---")

    # Test 1: Safe content
    safe_text = "这是一个关于数学函数的题目。"
    result = check_content_safety(safe_text)
    print(f"Safe text '{safe_text}': {result}")
    assert result['is_safe'] == True

    # Test 2: Unsafe content
    unsafe_text = "这里包含非法内容。"
    result = check_content_safety(unsafe_text)
    print(f"Unsafe text '{unsafe_text}': {result}")
    assert result['is_safe'] == False
    assert "非法" in result['violations'][0]

    # Test 3: Filter question object (safe)
    safe_question = {
        "id": "safe-q-001",
        "question_type": "SINGLE_CHOICE",
        "stem": "请选择正确的答案。",
        "answer": {"correct_key": "A"},
        "analysis": {"stem": "这是一道安全的题目。"}
    }
    try:
        filtered_q = filter_question_object(safe_question)
        print(f"Filtered safe question: {filtered_q['id']}")
    except ValueError as e:
        print(f"Error filtering safe question: {e}")
    
    # Test 4: Filter question object (unsafe)
    unsafe_question = {
        "id": "unsafe-q-001",
        "question_type": "SINGLE_CHOICE",
        "stem": "请选择正确的答案，但包含暴力词汇。",
        "answer": {"correct_key": "A"},
        "analysis": {"stem": "这是一道危险的暴力题目。"}
    }
    try:
        filter_question_object(unsafe_question)
        print(f"Filtered unsafe question (SHOULD NOT REACH HERE): {unsafe_question['id']}")
    except ValueError as e:
        print(f"Caught expected error for unsafe question: {e}")
        assert "暴力" in str(e)
