# Instructions for Running the AI Question Generation Service (V2)

I have now integrated the question generation logic into a proper web service. You can run this service on your machine and interact with it.

Please follow these steps:

## Step 1: Check Dependencies and API Key

*   **Activate Virtual Environment**: Make sure your terminal prompt shows `(.venv)`.
*   **Install Dependencies**: If you haven't already, run `pip install -r prompt_synthesis_engine/requirements.txt`.
*   **Set API Key**: In your PowerShell terminal, set your OpenAI API key. Remember to replace `your_actual_api_key_here` with your real key.
    ```powershell
    $env:OPENAI_API_KEY = 'your_actual_api_key_here'
    ```

## Step 2: Run the Web Service

In your terminal (with the virtual environment active and API key set), run the following command to start the web service:

```powershell
uvicorn prompt_synthesis_engine.main:app --reload
```

You should see output indicating that the server is running, usually on `http://127.0.0.1:8000`.

## Step 3: Interact with the Service

Now, **open a new, separate PowerShell terminal**. In this new terminal, you can send a request to your running service.

Copy and paste the entire multi-line command below into your **new** terminal and press Enter. This command sends the content of `sample_generation_request.json` to the service.

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/v1/generate_question -Method Post -ContentType 'application/json' -Body (Get-Content -Raw -Path prompt_synthesis_engine/sample_generation_request.json)
```

## Step 4: Report the Outcome

You should see a JSON response in your terminal containing the generated question.

*   Please paste the output from the **second terminal** (the one where you ran `Invoke-RestMethod`).
*   Also, let me know if you see any errors in the **first terminal** where the `uvicorn` server is running.

This will confirm that the entire end-to-end flow is working.
