"""
Comprehensive error handling and user-friendly error messages.
Provides centralized error handling, logging, and user notifications.
"""
import logging
import traceback
import functools
from typing import Any, Callable, Optional, Dict
import streamlit as st
from config import config

logger = logging.getLogger(__name__)

class ErrorHandler:
    """Centralized error handling and user notification system"""
    
    @staticmethod
    def setup_logging():
        """Configure application logging"""
        logging.basicConfig(
            level=logging.DEBUG if st.session_state.get('is_admin', False) else logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler()
            ]
        )
    
    @staticmethod
    def handle_error(error: Exception, context: str = "", show_to_user: bool = True) -> None:
        """Handle errors with logging and user notification"""
        error_msg = str(error)
        full_context = f"{context}: {error_msg}" if context else error_msg
        
        # Log the error with stack trace
        logger.error(f"Error in {context}: {error_msg}", exc_info=True)
        
        # Show user-friendly error message
        if show_to_user:
            ErrorHandler.show_user_error(error, context)
    
    @staticmethod
    def show_user_error(error: Exception, context: str = "") -> None:
        """Display user-friendly error messages"""
        error_type = type(error).__name__
        error_msg = str(error)
        
        # Map technical errors to user-friendly messages
        user_messages = {
            "ConnectionError": "Unable to connect to the database. Please try again later.",
            "TimeoutError": "The operation timed out. Please try again.",
            "FileNotFoundError": "The requested file was not found.",
            "PermissionError": "You don't have permission to perform this action.",
            "KeyError": "Missing required information. Please check your input.",
            "ValueError": "Invalid input provided. Please check your data.",
            "OpenAIError": "AI service is currently unavailable. Please try again later.",
            "ValidationError": "The data provided is not valid. Please check your input."
        }
        
        user_msg = user_messages.get(error_type, f"An unexpected error occurred: {error_msg}")
        
        if context:
            user_msg = f"Error in {context}: {user_msg}"
        
        st.error(user_msg)
        
        # Show detailed error for admins
        if st.session_state.get('is_admin', False):
            with st.expander("🔧 Technical Details (Admin Only)"):
                st.code(f"Error Type: {error_type}")
                st.code(f"Error Message: {error_msg}")
                if context:
                    st.code(f"Context: {context}")
                st.code(traceback.format_exc())
    
    @staticmethod
    def safe_execute(func: Callable, *args, **kwargs) -> tuple[bool, Any]:
        """Safely execute a function with error handling"""
        try:
            result = func(*args, **kwargs)
            return True, result
        except Exception as e:
            ErrorHandler.handle_error(e, f"executing {func.__name__}")
            return False, None
    
    @staticmethod
    def with_error_handling(context: str = "", show_to_user: bool = True):
        """Decorator for automatic error handling"""
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    ErrorHandler.handle_error(e, context or func.__name__, show_to_user)
                    return None
            return wrapper
        return decorator
    
    @staticmethod
    def validate_config() -> bool:
        """Validate application configuration and show helpful errors"""
        try:
            config.validate()
            return True
        except ValueError as e:
            st.error("⚙️ Configuration Error")
            st.error(str(e))
            
            # Show helpful setup instructions
            st.info("Please ensure the following environment variables are set:")
            st.code("""
MONGO_URI=mongodb://your-mongodb-connection-string
MONGO_USERS_DATABASE=your-users-database
MONGO_USERS_COLLECTION=your-users-collection
OPENAI_API_KEY=your-openai-api-key
            """)
            return False
        except Exception as e:
            ErrorHandler.handle_error(e, "configuration validation")
            return False
    
    @staticmethod
    def validate_user_input(data: Dict[str, Any], required_fields: list, field_types: Dict[str, type] = None) -> bool:
        """Validate user input with helpful error messages"""
        field_types = field_types or {}
        
        # Check required fields
        missing_fields = [field for field in required_fields if not data.get(field)]
        if missing_fields:
            st.error(f"Please fill in the following required fields: {', '.join(missing_fields)}")
            return False
        
        # Check field types
        for field, expected_type in field_types.items():
            if field in data and not isinstance(data[field], expected_type):
                st.error(f"Field '{field}' must be of type {expected_type.__name__}")
                return False
        
        return True
    
    @staticmethod
    def show_success(message: str, details: str = "") -> None:
        """Show success message with optional details"""
        st.success(message)
        if details:
            with st.expander("Details"):
                st.write(details)
    
    @staticmethod
    def show_warning(message: str, details: str = "") -> None:
        """Show warning message with optional details"""
        st.warning(message)
        if details:
            with st.expander("More Information"):
                st.write(details)
    
    @staticmethod
    def show_info(message: str, details: str = "") -> None:
        """Show info message with optional details"""
        st.info(message)
        if details:
            with st.expander("Additional Information"):
                st.write(details)
    
    @staticmethod
    def retry_operation(func: Callable, max_attempts: int = 3, context: str = "") -> tuple[bool, Any]:
        """Retry an operation with exponential backoff"""
        import time
        
        for attempt in range(max_attempts):
            try:
                result = func()
                return True, result
            except Exception as e:
                if attempt == max_attempts - 1:  # Last attempt
                    ErrorHandler.handle_error(e, f"{context} (after {max_attempts} attempts)")
                    return False, None
                else:
                    logger.warning(f"Attempt {attempt + 1} failed for {context}: {e}")
                    time.sleep(2 ** attempt)  # Exponential backoff
        
        return False, None
    
    @staticmethod
    def handle_file_operations(operation: str, filename: str = ""):
        """Context manager for file operations"""
        class FileOperationHandler:
            def __enter__(self):
                return self
            
            def __exit__(self, exc_type, exc_val, exc_tb):
                if exc_type:
                    if exc_type == FileNotFoundError:
                        st.error(f"File not found: {filename}")
                    elif exc_type == PermissionError:
                        st.error(f"Permission denied accessing file: {filename}")
                    elif exc_type == IsADirectoryError:
                        st.error(f"Expected a file but found a directory: {filename}")
                    else:
                        ErrorHandler.handle_error(exc_val, f"{operation} file {filename}")
                    return True  # Suppress the exception
                return False
        
        return FileOperationHandler()

# Global error handler instance
error_handler = ErrorHandler()

# Setup logging on import
error_handler.setup_logging()