# Instructions for Running the AI Question Generation Agent

Please follow these steps to run the agent.

## Step 1: Install Dependencies

Make sure your Python virtual environment is active. Your terminal prompt should show `(.venv)` at the beginning. If it is, run the following command to install the required Python libraries:

```powershell
pip install -r prompt_synthesis_engine/requirements.txt
```

## Step 2: Set Your OpenAI API Key

In your PowerShell terminal, run the following command. **Important:** Replace `your_actual_api_key_here` with your real secret key from OpenAI.

```powershell
$env:OPENAI_API_KEY = 'your_actual_api_key_here'
```
*Note: This API key is only set for your current terminal session. You will need to set it again if you open a new terminal.*

## Step 3: Run the Agent

Once the dependencies are installed and the API key is set, run the agent using the following command:

```powershell
python prompt_synthesis_engine/agent.py prompt_synthesis_engine/sample_generation_request.json
```

## Step 4: Report the Outcome

Please run these commands and then copy and paste the full output from your terminal. This will show me whether the agent successfully generated a question and if there were any errors.
