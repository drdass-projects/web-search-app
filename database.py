"""
Database utilities for MongoDB operations.
Handles connection management and database operations.
"""
import logging
import pymongo
import streamlit as st
from typing import Optional
from pymongo import MongoClient
from config import config

logger = logging.getLogger(__name__)

class DatabaseManager:
    """Handles MongoDB connections and operations"""
    
    def __init__(self):
        self._client: Optional[MongoClient] = None
    
    def get_client(self) -> Optional[MongoClient]:
        """Get MongoDB client with connection retry logic"""
        if self._client is None:
            try:
                self._client = pymongo.MongoClient(config.MONGO_URI)
                # Test the connection
                self._client.admin.command('ping')
                logger.debug("MongoDB client created successfully.")
            except pymongo.errors.ConnectionError as e:
                logger.error(f"MongoDB Connection Error: {e}")
                st.error("Failed to connect to MongoDB. Please check your connection.")
                return None
            except Exception as e:
                logger.error(f"Unexpected MongoDB error: {e}")
                st.error("Database connection failed.")
                return None
        
        return self._client
    
    def get_users_collection(self):
        """Get the users collection"""
        client = self.get_client()
        if client is None:
            return None
        
        try:
            db = client[config.MONGO_USERS_DATABASE]
            collection = db[config.MONGO_USERS_COLLECTION]
            logger.debug("Users collection acquired.")
            return collection
        except Exception as e:
            logger.error(f"Error accessing users collection: {e}")
            st.error("Failed to access user data.")
            return None
    
    def get_tasks_collection(self):
        """Get the background tasks collection"""
        client = self.get_client()
        if client is None:
            return None
        
        try:
            db = client[config.MONGO_TASKS_DATABASE]
            collection = db[config.MONGO_TASKS_COLLECTION]
            logger.debug("Tasks collection acquired.")
            return collection
        except Exception as e:
            logger.error(f"Error accessing tasks collection: {e}")
            st.error("Failed to access task data.")
            return None
    
    def close_connection(self):
        """Close the MongoDB connection"""
        if self._client:
            self._client.close()
            self._client = None
            logger.debug("MongoDB connection closed.")

# Global database manager instance
db_manager = DatabaseManager()