from fastapi import FastAPI, Depends, HTTPException, Body, Request, Response
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.responses import PlainTextResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from typing import Dict, Any, List, Optional
import uvicorn
import json
import os
import asyncio
import uuid
import time
from datetime import timedelta
from pydantic import BaseModel
import sqlite3 # Added import for sqlite3

from prompt_synthesis_engine.agent import generate_question
from prompt_synthesis_engine.base_exporter import load_exporter, ExporterNotFound
from prompt_synthesis_engine.database import init_db, save_question_version, get_question_latest_version, get_question_version, get_question_history, rollback_question, get_all_latest_questions, get_user, create_user, _get_db_connection # Added _get_db_connection
from prompt_synthesis_engine.models import Question, User
from prompt_synthesis_engine.logger_config import setup_logging, set_current_trace_id, clear_current_trace_id, logger
from prompt_synthesis_engine.elicitation_engine.manager import RequirementElicitationEngine, init_elicitation_db
from prompt_synthesis_engine.elicitation_engine.models import InitialRequest, ClarificationResponse
from prompt_synthesis_engine.auth import ACCESS_TOKEN_EXPIRE_MINUTES, create_access_token, get_password_hash, verify_password, get_current_active_user, Token

app = FastAPI(
    title="AI Question Generation Service",
    description="An API service that uses an LLM agent to generate and format educational questions.",
    version="8.2.0"
)

elicitation_engine = RequirementElicitationEngine()

# Dependency for database connection
async def get_db():
    conn = _get_db_connection()
    try:
        yield conn
    finally:
        conn.close()

@app.on_event("startup")
async def startup_event():
    setup_logging()
    logger.info("Application starting up...")
    # These will be initialized via dependency injection in tests, or manually for production
    # init_db() 
    # init_elicitation_db()
    # logger.info("Databases initialized.")
    # For a real production setup, uncomment the above lines or ensure db initialization
    # happens once before the app starts handling requests.

    # Example: Create default user if not exists (using direct connection for startup)
    # Use direct connection as get_db dependency is not available at startup
    with _get_db_connection() as conn:
        if not get_user("testuser", conn=conn):
            try:
                default_user = User(
                    user_id="testuser",
                    hashed_password=get_password_hash("testpassword"),
                    full_name="Test User",
                    disabled=False
                )
                create_user(default_user, conn=conn)
                logger.info("Default user 'testuser' created with password 'testpassword'.")
            except ValueError:
                logger.info("Default user 'testuser' already exists.")

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    trace_id = request.headers.get("X-Trace-ID") or str(uuid.uuid4())
    set_current_trace_id(trace_id)
    start_time = time.time()
    logger.info(f"Request started: {request.method} {request.url.path}", extra={"endpoint": request.url.path, "method": request.method})
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    response.headers["X-Trace-ID"] = trace_id
    logger.info(f"Request finished: {request.method} {request.url.path} took {process_time:.4f}s with status {response.status_code}", 
                extra={"endpoint": request.url.path, "method": request.method, "duration": process_time, "status_code": response.status_code})
    clear_current_trace_id()
    return response

static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.post("/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: sqlite3.Connection = Depends(get_db)):
    user = get_user(form_data.username, conn=db)
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=401,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.user_id}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/users/me", response_model=User)
async def read_users_me(current_user: User = Depends(get_current_active_user)):
    """
    Returns the details of the currently authenticated user.
    """
    return current_user

@app.post("/v1/generate_question", response_model=List[Dict[str, Any]], response_model_exclude_none=True)
async def create_question(
    initial_request_body: InitialRequest = Body(...), 
    current_user: User = Depends(get_current_active_user),
    db: sqlite3.Connection = Depends(get_db) # Inject db here
):
    initial_request_body.user_id = current_user.user_id
    logger.info(f"Received initial generation request from user '{current_user.user_id}': {initial_request_body.raw_text_input}")
    elicitation_session = elicitation_engine.start_elicitation(initial_request_body)
    if not elicitation_session.is_ready_for_generation:
        logger.info(f"Elicitation needed for request. Session {elicitation_session.session_id} created.", extra={"session_id": elicitation_session.session_id})
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Elicitation needed",
                "session_id": elicitation_session.session_id,
                "clarification_question": elicitation_session.next_question.model_dump()
            }
        )
    final_generation_request = elicitation_session.final_generation_request
    if not final_generation_request:
        logger.error("Elicitation session unexpectedly ready for generation but final request is None.", extra={"session_id": elicitation_session.session_id})
        raise HTTPException(status_code=500, detail="Elicitation engine error: Final generation request missing.")
    try:
        generated_questions_list = await asyncio.to_thread(generate_question, final_generation_request)
        saved_questions = []
        for question_dict in generated_questions_list:
            question_dict['created_by'] = current_user.user_id
            saved_q = await asyncio.to_thread(save_question_version, question_dict, is_new_question=True, conn=db) # Pass db
            saved_questions.append(saved_q)
            logger.info(f"Question {saved_q['id']} saved to database by user {current_user.user_id}.")
        return saved_questions
    except Exception as e:
        logger.error(f"An unexpected error occurred during question generation for user {current_user.user_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"An error occurred during generation: {str(e)}")

@app.post("/v1/elicitation/start", response_model=Dict[str, Any])
async def start_elicitation_session(
    initial_request: InitialRequest = Body(...),
    current_user: User = Depends(get_current_active_user)
):
    initial_request.user_id = current_user.user_id
    logger.info(f"Explicitly starting new elicitation session by user '{current_user.user_id}'.")
    session = elicitation_engine.start_elicitation(initial_request)
    return session.model_dump(exclude_none=True)

@app.post("/v1/elicitation/{session_id}/respond", response_model=Dict[str, Any])
async def respond_to_elicitation(
    session_id: str, 
    response_body: ClarificationResponse = Body(...),
    current_user: User = Depends(get_current_active_user)
):
    logger.info(f"Received response for elicitation session {session_id} from user '{current_user.user_id}'.")
    try:
        session = elicitation_engine.process_response(session_id, response_body)
        logger.info(f"Session {session_id} processed user response. Current state: {session.current_requirements.model_dump()}", extra={"session_id": session_id, "current_state": session.is_ready_for_generation})
        return session.model_dump(exclude_none=True)
    except ValueError as e:
        logger.warning(f"Invalid operation for elicitation session {session_id}: {e}", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error processing response for session {session_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error processing response: {str(e)}")

@app.get("/v1/elicitation/{session_id}/status", response_model=Dict[str, Any])
async def get_elicitation_status(session_id: str, current_user: User = Depends(get_current_active_user)):
    logger.info(f"User '{current_user.user_id}' retrieving status for elicitation session {session_id}.")
    session = elicitation_engine.get_session_state(session_id)
    if not session:
        logger.warning(f"Elicitation session {session_id} not found.", extra={"session_id": session_id})
        raise HTTPException(status_code=404, detail="Session not found.")
    return session.model_dump(exclude_none=True)

@app.get("/v1/questions", response_model=List[Dict[str, Any]])
async def get_all_latest_stored_questions(current_user: User = Depends(get_current_active_user), db: sqlite3.Connection = Depends(get_db)):
    logger.info(f"User '{current_user.user_id}' retrieving all latest questions.")
    try:
        questions = await asyncio.to_thread(get_all_latest_questions, conn=db) # Pass db
        return questions
    except Exception as e:
        logger.error(f"An error occurred while retrieving all questions: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to retrieve questions: {str(e)}")

@app.get("/v1/questions/{question_id}", response_model=Dict[str, Any])
async def get_latest_stored_question(question_id: str, current_user: User = Depends(get_current_active_user), db: sqlite3.Connection = Depends(get_db)):
    logger.info(f"User '{current_user.user_id}' retrieving latest version of question {question_id}.")
    try:
        question = await asyncio.to_thread(get_question_latest_version, question_id, conn=db) # Pass db
        if question is None:
            logger.warning(f"Question {question_id} not found.")
            raise HTTPException(status_code=404, detail="Question not found")
        return question
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"An error occurred while retrieving question {question_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to retrieve question: {str(e)}")

@app.put("/v1/questions/{question_id}", response_model=Dict[str, Any])
async def update_question(
    question_id: str, 
    question_data: Dict[str, Any] = Body(...),
    current_user: User = Depends(get_current_active_user),
    db: sqlite3.Connection = Depends(get_db) # Inject db here
):
    logger.info(f"User '{current_user.user_id}' attempting to update question {question_id}.")
    if question_data.get('id') != question_id:
        logger.warning(f"Mismatch: Question ID in path ({question_id}) and body ({question_data.get('id')}) do not match.")
        raise HTTPException(status_code=400, detail="Question ID in path and body must match.")
    try:
        Question.model_validate(question_data)
        question_data['created_by'] = current_user.user_id
        updated_q = await asyncio.to_thread(save_question_version, question_data, is_new_question=False, conn=db) # Pass db
        logger.info(f"Question {question_id} updated and new version {updated_q.get('version_id')} saved by user '{current_user.user_id}'.")
        return updated_q
    except Exception as e:
        logger.error(f"Error updating question {question_id} by user '{current_user.user_id}': {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to update question: {str(e)}")

@app.get("/v1/questions/{question_id}/versions", response_model=List[Dict[str, Any]])
async def get_question_versions_history(question_id: str, current_user: User = Depends(get_current_active_user), db: sqlite3.Connection = Depends(get_db)):
    logger.info(f"User '{current_user.user_id}' retrieving version history for question {question_id}.")
    try:
        history = await asyncio.to_thread(get_question_history, question_id, conn=db) # Pass db
        if not history:
            logger.warning(f"Version history for question {question_id} not found.")
            raise HTTPException(status_code=404, detail="Question not found or no versions exist.")
        logger.info(f"Retrieved {len(history)} versions for question {question_id}.")
        return history
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"Error retrieving version history for question {question_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to retrieve version history: {str(e)}")

@app.post("/v1/questions/{question_id}/rollback", response_model=Dict[str, Any])
async def rollback_specific_question(
    question_id: str, 
    target_version: Dict[str, str] = Body(...),
    current_user: User = Depends(get_current_active_user),
    db: sqlite3.Connection = Depends(get_db) # Inject db here
):
    target_version_id = target_version.get("version_id")
    logger.info(f"User '{current_user.user_id}' attempting to rollback question {question_id} to version {target_version_id}.")
    if not target_version_id:
        logger.warning("version_id is missing for rollback request.")
        raise HTTPException(status_code=400, detail="version_id is required for rollback.")
    try:
        rolled_back_q = await asyncio.to_thread(rollback_question, question_id, target_version_id, conn=db) # Pass db
        if rolled_back_q is None:
            logger.warning(f"Rollback failed: Version {target_version_id} not found for question {question_id}.")
            raise HTTPException(status_code=404, detail=f"Version {target_version_id} not found for question {question_id}.")
        rolled_back_q['created_by'] = current_user.user_id
        final_q = await asyncio.to_thread(save_question_version, rolled_back_q, is_new_question=False, conn=db) # Pass db
        logger.info(f"Successfully rolled back question {question_id} to version {target_version_id} by user '{current_user.user_id}'. New latest version {final_q.get('version_id')}.")
        return final_q
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"Error rolling back question {question_id} to version {target_version_id} by user '{current_user.user_id}': {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to rollback question: {str(e)}")

@app.post("/v1/export/{format}", response_class=Response)
async def export_paper(
    format: str, 
    questions: List[Dict[str, Any]] = Body(...),
    current_user: User = Depends(get_current_active_user)
):
    logger.info(f"User '{current_user.user_id}' received export request for {len(questions)} questions in {format} format.")
    try:
        exporter_instance = load_exporter(format)
        if format.lower() == "pdf":
            pdf_content = exporter_instance.export_questions(questions)
            logger.info(f"Successfully exported {len(questions)} questions to PDF. Size: {len(pdf_content)} bytes.")
            return Response(content=pdf_content, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename=questions.pdf"})
        elif format.lower() == "json":
            json_content_str = exporter_instance.export_questions(questions)
            logger.info(f"Successfully exported {len(questions)} questions to JSON.")
            return JSONResponse(content=json.loads(json_content_str), media_type="application/json")
        else:
            exported_content = exporter_instance.export_questions(questions)
            logger.info(f"Successfully exported {len(questions)} questions to {format} format.")
            return PlainTextResponse(exported_content)
    except ExporterNotFound as e:
        logger.warning(f"Export format {format} not found: {e}")
        raise HTTPException(status_code=400, detail=f"Export format not supported: {format}. Supported formats are markdown, json, latex, pdf.")
    except Exception as e:
        logger.error(f"An unexpected error occurred during export to {format} by user '{current_user.user_id}': {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"An error occurred during export: {str(e)}")

@app.get("/health", status_code=200)
async def health_check():
    """A simple health check endpoint."""
    return {"status": "ok"}

@app.get("/", response_class=FileResponse, include_in_schema=False)
async def read_index():
    """Serves the main index.html file for the web UI."""
    return os.path.join(static_dir, "index.html")

if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)