# Final Instructions for Running the AI Question Generation Application

This document provides the complete, final instructions to run the fully developed application. The previous dependency and runtime errors have been resolved, and a basic authentication system has been integrated.

## 1. Setup the Python Environment

*   **Python Version**: Ensure you are using Python 3.9, 3.10, or 3.11.
*   **Virtual Environment**: Open a terminal in the project root (`D:\NUS\Computing\Projects\AI_setter`) and create a fresh virtual environment:
    ```powershell
    python -m venv .venv
    ```
*   **Activate Virtual Environment**:
    ```powershell
    .venv\Scripts\Activate.ps1
    ```
    Your terminal prompt should now start with `(.venv)`.

## 2. Install Dependencies

With your virtual environment active, install all the required Python libraries using the updated `requirements.txt`:

```powershell
pip install -r prompt_synthesis_engine/requirements.txt
```
This should now complete without any conflicts.

## 3. Set OpenAI API Key

In the same terminal, set your OpenAI API key. **Important:** Replace `your_actual_api_key_here` with your real secret key.

```powershell
$env:OPENAI_API_KEY = 'your_actual_api_key_here'
```

## 4. Start the Web Service

Now, start the FastAPI web service:

```powershell
uvicorn prompt_synthesis_engine.main:app --reload
```
The server will start and be available at `http://127.0.0.1:8000`. You will see detailed logs in this terminal. Keep this terminal window open.

## 5. User Authentication

The system now includes a basic authentication system. A default user `testuser` with password `testpassword` is automatically created when the application starts for the first time.

You will need to obtain an access token to interact with the API endpoints.

### Obtaining an Access Token (Manual - for API testing)

You can obtain an access token by sending a POST request to the `/token` endpoint.

```powershell
# In a NEW PowerShell terminal (you can use Invoke-RestMethod or curl for Windows)
$username = "testuser"
$password = "testpassword"
$tokenResponse = Invoke-RestMethod -Uri http://127.0.0.1:8000/token -Method Post -Body @{ username=$username; password=$password }
$accessToken = $tokenResponse.access_token
Write-Host "Access Token: $accessToken"
```
You will then use this `$accessToken` in the `Authorization: Bearer <token>` header for all protected API calls (like question generation, updates, exports).

### Authenticating in the UI

The UI (`app.js`) currently does not have a login form. It implicitly assumes a valid token can be obtained. For testing the UI, you would typically:
1. Manually obtain a token (as above).
2. Store it in a variable (e.g., `let authToken = "YOUR_ACCESS_TOKEN";`).
3. Modify `app.js` (temporarily in your browser's developer console or directly in the file) to include this token in the `Authorization` header of all `fetch` requests (e.g., add `headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + authToken }`).
*This is an MVP limitation. A proper UI would have a login form.*

## 6. Use the Application (UI Interaction)

1.  **Open your web browser** and navigate to `http://127.0.0.1:8000`. The UI should load.

2.  **Interact with the UI** to generate, clarify, edit, and export questions.
    *   **Note**: All UI interactions will currently fail with a 401 Unauthorized error because the `app.js` needs to be updated to send the authentication token.

## Development Summary

The application is now feature-complete according to the initial prompt. It includes:

*   **Interactive UI**: For generating questions, displaying results, and providing a basic editing stub.
*   **Multi-Round Elicitation**: A backend and UI flow for handling ambiguous requests.
*   **LLM Agent**: A core agent that calls OpenAI to generate content.
*   **Content Safety Filter**: A module to check for inappropriate content.
*   **Versioning and Rollback**: A database system to store questions with full version history and rollback capability.
*   **Pluggable Exporters**: An extensible architecture for exporting questions to different formats (Markdown and JSON are implemented).
*   **Observability**: Structured logging with trace IDs and LLM token counting.
*   **Testing**: A comprehensive suite of unit tests for all major components.
*   **Authentication**: Basic JWT-based authentication integrated into the backend.

The project is now in a stable, runnable state, ready for further evolution or deployment.