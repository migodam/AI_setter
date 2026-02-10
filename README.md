# AI Question Generation Application

This project is an AI-powered software system designed for high school teachers to generate questions and answers. It follows an iterative, modular development approach to ensure a stable, scalable, and production-ready architecture.

## Project Goal

To develop a desktop/local application that allows teachers to specify their needs for exam questions through an interactive UI. The system then engages in a multi-round clarification dialogue to refine these requirements before calling an LLM to generate high-quality questions, answers, and analyses.

## Core Features

- **Multi-Round Elicitation**: An LLM-driven dialogue system to clarify ambiguous user requests and elicit precise requirements.
- **LLM-Powered Generation**: A core agent that uses OpenAI's GPT models to generate questions based on the elicited requirements.
- **Iterative Editing**: A web-based UI that allows for basic editing of generated questions.
- **Versioning & Rollback**: A robust backend system to store all versions of a question and allow users to roll back to a previous version.
- **Pluggable Exporters**: An extensible architecture for exporting questions to various formats, with support for Markdown, JSON, LaTeX, and PDF.
- **Content Safety**: A filtering module to ensure generated content adheres to safety guidelines.
- **Comprehensive Observability**: Structured logging with trace IDs and LLM token usage statistics for monitoring and debugging.
- **Authentication**: Basic JWT-based authentication integrated into the backend and UI.
- **Full Test Coverage**: Extensive unit tests for all major components, including backend logic, API endpoints, and individual modules.

## Architecture Overview

The system is built around a modular architecture, with a FastAPI backend and a vanilla JavaScript frontend.

- **`elicitation_engine`**: Manages the multi-round clarification dialogue using an LLM to parse user input and ask relevant questions.
- **`agent.py`**: The core LLM agent responsible for generating questions. It includes retry logic for transient errors and integrates a content safety filter.
- **`database.py`**: Handles all database operations, including storing questions, versions, and users in a local SQLite database.
- **`auth.py`**: Manages user authentication via JWT tokens.
- **Exporters (`base_exporter.py`, `exporter.py`, `json_exporter.py`, `latex_exporter.py`, `pdf_exporter.py`)**: A pluggable system for exporting questions to different formats.
- **`main.py`**: The main FastAPI application that ties all backend modules together and serves the frontend UI.
- **`static/`**: Contains the frontend UI files (`index.html`, `styles.css`, `app.js`).

## Getting Started

### Prerequisites

*   **Python**: Version 3.9, 3.10, or 3.11.
*   **OpenAI API Key**: Obtain one from [OpenAI](https://platform.openai.com/signup).
*   **Docker (Optional, but Recommended for Production)**: Install Docker Desktop.

### 1. Local Development Setup

Refer to `FINAL_INSTRUCTIONS.md` for detailed instructions on how to set up the Python virtual environment, install dependencies, configure your OpenAI API key, and run the application locally.

### 2. Docker Deployment (Recommended)

For a more consistent and isolated environment, you can run the application using Docker.

#### 2.1 Build the Docker Image

Navigate to the project root directory in your terminal and build the Docker image:

```bash
docker build -t ai-question-generator .
```

#### 2.2 Run the Application using Docker Compose

First, **IMPORTANT**: Edit the `docker-compose.yml` file and replace `"your_openai_api_key_here"` with your actual OpenAI API Key.

Then, from the project root directory, run the application:

```bash
docker compose up -d
```
This command builds the image (if not already built) and starts the container in detached mode.

#### 2.3 Access the Application

Once the container is running, open your web browser and navigate to `http://localhost:8000`.

#### 2.4 Stop the Application

To stop the Docker container:

```bash
docker compose down
```

## API Contract

The API contract and core data structures for the system are formally defined in `SYSTEM_API_CONTRACT.md`.

## Future Improvements

- **Enhanced UI**: Refactor the frontend with a modern framework (e.g., React, Vue) for a more complex and robust UI, including features like version diffing and a proper login/registration flow.
- **Advanced Editing**: Improve the in-app editor to be more structured, rather than relying solely on `contenteditable`.
- **User Management**: Expand the authentication system to include user roles and permissions, and provide a user registration interface.
- **Database Scalability**: Migrate from SQLite to a more robust database like PostgreSQL for enterprise use cases.
- **Prompt Management**: Implement a system for versioning and A/B testing different prompts to optimize LLM output quality.
- **Support for More Export Formats**: Add exporters for Word (.docx) and other formats.