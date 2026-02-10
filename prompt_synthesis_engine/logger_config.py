import logging
import sys
import uuid # For generating trace IDs

# Configure basic logging for the application
# For a more robust solution, especially in production, consider a dedicated logging library
# or more advanced configuration.
def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format='{"time": "%(asctime)s", "level": "%(levelname)s", "message": "%(message)s", "trace_id": "%(trace_id)s"}',
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )
    # Add custom trace_id to Logger.
    # This allows us to pass trace_id throughout the call stack easily.
    old_factory = logging.getLogRecordFactory()
    def record_factory(*args, **kwargs):
        record = old_factory(*args, **kwargs)
        record.trace_id = getattr(logging, 'current_trace_id', 'N/A')
        return record
    logging.setLogRecordFactory(record_factory)

# Function to set the current trace ID in the logging context
def set_current_trace_id(trace_id: str):
    logging.current_trace_id = trace_id

# Function to clear the current trace ID
def clear_current_trace_id():
    if hasattr(logging, 'current_trace_id'):
        del logging.current_trace_id

# Initialize logging when this module is imported
setup_logging()

# Global logger instance
logger = logging.getLogger(__name__)

if __name__ == '__main__':
    # Example usage
    setup_logging()
    
    # Test without trace ID
    logger.info("This is a log message without a specific trace ID.")

    # Test with trace ID
    new_trace_id = str(uuid.uuid4())
    set_current_trace_id(new_trace_id)
    logger.info("This is a log message with a specific trace ID.")
    logger.warning("A warning occurred within the traced context.")
    clear_current_trace_id()

    logger.info("This is another log message after clearing the trace ID.")
