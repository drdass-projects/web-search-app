"""
Authentication module for user login/logout and session management.
Handles user validation, password checking, and session state.
"""
import hashlib
import logging
import time
from typing import Optional, Dict, Any
import streamlit as st
from database import db_manager
from config import config

logger = logging.getLogger(__name__)

class AuthManager:
    """Handles user authentication and session management"""
    
    @staticmethod
    def is_valid_username(username: str) -> bool:
        """Validate username format"""
        if not username or len(username) < 3 or len(username) > 32:
            logger.debug("Username failed length validation.")
            return False
        
        # Allow only alphanumeric characters and underscores
        valid = all(c.isalnum() or c == '_' for c in username)
        if not valid:
            logger.debug("Username contains invalid characters.")
        return valid
    
    @staticmethod
    def hash_password(password: str) -> str:
        """Hash the password using SHA-256"""
        hashed = hashlib.sha256(password.encode()).hexdigest()
        logger.debug("Password hashed successfully.")
        return hashed
    
    @staticmethod
    def check_password(password: str, hashed_password: str) -> bool:
        """Check if the password matches the hashed password"""
        valid = AuthManager.hash_password(password) == hashed_password
        logger.debug(f"Password match: {valid}.")
        return valid
    
    def authenticate(self, username: str, password: str) -> bool:
        """Authenticate the user by checking the username and password"""
        logger.debug(f"Attempting authentication for username: {username}")
        
        if not username or not password:
            st.error("Username and password are required.")
            logger.debug("Missing username or password.")
            return False

        if not self.is_valid_username(username):
            st.error("Invalid username format.")
            logger.debug(f"Username '{username}' failed validation.")
            return False

        users = db_manager.get_users_collection()
        if users is None:
            logger.error("Unable to get users collection.")
            return False

        try:
            user = users.find_one(
                {"username": username},
                {"username": 1, "password": 1, "end_date": 1, "is_admin": 1, "name": 1}
            )
            logger.debug(f"User lookup result: {user}")
            
            if user:
                if self.check_password(password, user["password"]):
                    if user["end_date"] > time.time():
                        self._set_session_data(user)
                        st.success(f"Welcome, {user['name']}!")
                        logger.info(f"User {user['username']} logged in successfully.")
                        return True
                    else:
                        st.error("User access has expired. Please contact the admin to extend access.")
                        logger.warning(f"Expired access attempt for user {user['username']}.")
                        return False
                else:
                    st.error("Invalid username or password.")
                    logger.warning(f"Password mismatch for user {username}.")
                    return False
            else:
                st.error("Invalid username or password.")
                logger.warning(f"User not found for username: {username}")
                return False
                
        except Exception as e:
            st.error("Authentication error. Please try again.")
            logger.error(f"Error during authentication for user {username}: {e}")
            return False
    
    @staticmethod
    def _set_session_data(user: Dict[str, Any]) -> None:
        """Set user session data"""
        st.session_state['logged_in'] = True
        st.session_state['name'] = user["name"]
        st.session_state['username'] = user["username"]
        st.session_state['is_admin'] = user.get("is_admin", False)
        st.session_state['login_time'] = time.time()
        st.session_state['login_attempts'] = 0
    
    @staticmethod
    def logout() -> None:
        """Handle logout and clear session state"""
        logger.debug("Logging out. Clearing session state.")
        username = st.session_state.get('username', 'Unknown')
        
        # Clear all session state
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        
        st.session_state['logged_in'] = False
        logger.info(f"User {username} logged out.")
    
    @staticmethod
    def is_session_valid() -> bool:
        """Check if the current session is valid (not expired)"""
        if not st.session_state.get('logged_in', False):
            return False
        
        login_time = st.session_state.get('login_time', 0)
        session_timeout = config.SESSION_TIMEOUT_MINUTES * 60
        
        if time.time() - login_time > session_timeout:
            logger.info("Session expired due to timeout.")
            AuthManager.logout()
            st.warning("Session expired. Please log in again.")
            return False
        
        return True
    
    def handle_failed_login(self, username: str) -> bool:
        """Handle failed login attempts and account lockout"""
        attempts = st.session_state.get('login_attempts', 0) + 1
        st.session_state['login_attempts'] = attempts
        
        logger.debug(f"Failed login attempts: {attempts} for user: {username}")
        
        if attempts >= config.MAX_LOGIN_ATTEMPTS:
            st.error(f"Too many failed login attempts. Please try again later.")
            logger.warning(f"Account locked due to too many failed attempts for username: {username}")
            return True  # Account is locked
        
        return False  # Not locked yet

# Global auth manager instance
auth_manager = AuthManager()