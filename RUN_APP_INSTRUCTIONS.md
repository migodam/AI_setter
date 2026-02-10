# Instructions for Running the AI Question Generation Application

This document provides instructions to start and interact with the fully developed AI Question Generation Application.

## 1. Ensure Your Environment is Ready

*   **Python Version**: Make sure you are using Python 3.9, 3.10, or 3.11.
*   **Virtual Environment**: Ensure your virtual environment is active. Your terminal prompt should show `(.venv)` at the beginning. If not, navigate to the project root (`D:\NUS\Computing\Projects\AI_setter`) and activate it:
    *   `python -m venv .venv`
    *   `.venv\Scripts\Activate.ps1` (for PowerShell)
    *   `.venv\Scripts\activate.bat` (for Command Prompt)
*   **Install Dependencies**: If you haven't already, install all required Python libraries:
    ```powershell
    pip install -r prompt_synthesis_engine/requirements.txt
    ```
*   **Set OpenAI API Key**: In your terminal, set your OpenAI API key. **Important:** Replace `your_actual_api_key_here` with your real secret key from OpenAI.
    ```powershell
    $env:OPENAI_API_KEY = "YOUR_KEY"
    ```
    *Note: This API key is only set for your current terminal session. You will need to set it again if you open a new terminal.*

## 2. Start the Web Service

Open your terminal (with the virtual environment active and API key set) and run the following command to start the FastAPI web service:

```powershell
uvicorn prompt_synthesis_engine.main:app --reload
```
You should see output indicating that the server is running, usually on `http://127.0.0.1:8000`. Keep this terminal window open.

## 3. Interact with the User Interface

1.  **Open your web browser** and navigate to `http://127.0.0.1:8000`. You should see the AI Question Generator UI.

2.  **Generate a Question (Normal Flow)**:
    *   In the UI, enter "函数单调性" in the "知识点" field.
    *   Leave "题目类型" as "单选题" and "难度" as "3".
    *   Set "生成数量" to `2`.
    *   Click the "生成" button.
    *   The generated questions should appear in the "生成结果" section.

3.  **Trigger Clarification Flow**:
    *   In the UI, clear the "知识点" field (leave it empty).
    *   Set "生成数量" to `1`.
    *   Click the "生成" button.
    *   You should see a message indicating "需要澄清才能生成题目。" and a clarification question asking for the topic.
    *   In the "澄清回答" field, type "三角函数" and click "发送回答".
    *   The system should then proceed to generate a question based on "三角函数".

4.  **Export Questions**:
    *   After generating questions, click the "导出为 Markdown" button. The Markdown representation of the displayed questions should appear in the "导出" section.

5.  **Basic In-App Editing**:
    *   Click the "编辑题目" button. The displayed questions should become editable. You can now make changes directly in the browser. Click "保存编辑" to exit edit mode (note: changes are not yet persisted back to the backend in this MVP).

## 4. Observe Logs

In the terminal window where `uvicorn` is running, you should observe detailed structured logs for each API request, LLM call, database operation, and token usage, all correlated with a `trace_id`.

## 5. Completed Development

The application now provides a comprehensive MVP as specified in the original prompt, including:
*   **Interactive UI**: Generation, display, basic editing, and multi-round clarification.
*   **Backend Services**: Multi-question generation via LLM, robust persistence (versioning & rollback), pluggable Markdown/JSON export, content safety filtering.
*   **Observability**: Comprehensive structured logging with trace IDs and LLM token statistics.
*   **Robustness**: Extensive unit test coverage across all layers.

The development of the core features requested in the initial prompt is now complete.
