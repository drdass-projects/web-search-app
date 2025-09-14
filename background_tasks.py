"""
Background task management system using MongoDB.
Handles task queue, status tracking, and progress monitoring.
"""
import json
import time
import uuid
import logging
import threading
from enum import Enum
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from config import config
from database import db_manager

logger = logging.getLogger(__name__)

class TaskStatus(Enum):
    """Task status enumeration"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class TaskType(Enum):
    """Task type enumeration"""
    CSV_PROCESSING = "csv_processing"
    WEB_SEARCH = "web_search"
    BULK_SEARCH = "bulk_search"

@dataclass
class Task:
    """Task data structure"""
    id: str
    task_type: TaskType
    status: TaskStatus
    title: str
    description: str
    user_id: str
    created_at: float
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    progress: float = 0.0
    progress_message: str = ""
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

class TaskManager:
    """Manages background tasks with MongoDB storage"""
    
    def __init__(self):
        self.running_tasks: Dict[str, threading.Thread] = {}
        self.task_handlers: Dict[TaskType, Callable] = {}
        self._ensure_indexes()
    
    def _ensure_indexes(self):
        """Ensure database indexes for better performance"""
        try:
            tasks_collection = db_manager.get_tasks_collection()
            if tasks_collection:
                # Create indexes for better query performance
                tasks_collection.create_index("user_id")
                tasks_collection.create_index("status")
                tasks_collection.create_index("created_at")
                tasks_collection.create_index([("user_id", 1), ("status", 1)])
                logger.debug("Task collection indexes ensured")
        except Exception as e:
            logger.error(f"Failed to create task indexes: {e}")
    
    def register_handler(self, task_type: TaskType, handler: Callable):
        """Register a task handler function"""
        self.task_handlers[task_type] = handler
        logger.debug(f"Registered handler for task type: {task_type}")
    
    def create_task(
        self,
        task_type: TaskType,
        title: str,
        description: str,
        user_id: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Create a new background task"""
        task_id = str(uuid.uuid4())
        task = Task(
            id=task_id,
            task_type=task_type,
            status=TaskStatus.PENDING,
            title=title,
            description=description,
            user_id=user_id,
            created_at=time.time(),
            metadata=metadata or {}
        )
        
        try:
            self._save_task(task)
            logger.info(f"Created task {task_id}: {title}")
            
            # Start the task immediately if under the concurrent limit
            if len(self.running_tasks) < config.MAX_CONCURRENT_TASKS:
                self._start_task(task_id)
            
            return task_id
        except Exception as e:
            logger.error(f"Failed to create task: {e}")
            raise
    
    def _save_task(self, task: Task):
        """Save task to MongoDB"""
        try:
            tasks_collection = db_manager.get_tasks_collection()
            if tasks_collection:
                task_dict = {
                    "_id": task.id,
                    "task_type": task.task_type.value,
                    "status": task.status.value,
                    "title": task.title,
                    "description": task.description,
                    "user_id": task.user_id,
                    "created_at": task.created_at,
                    "started_at": task.started_at,
                    "completed_at": task.completed_at,
                    "progress": task.progress,
                    "progress_message": task.progress_message,
                    "result": task.result,
                    "error_message": task.error_message,
                    "metadata": task.metadata
                }
                tasks_collection.replace_one({"_id": task.id}, task_dict, upsert=True)
                logger.debug(f"Task {task.id} saved to MongoDB")
        except Exception as e:
            logger.error(f"Failed to save task {task.id}: {e}")
            raise
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get task by ID from MongoDB"""
        try:
            tasks_collection = db_manager.get_tasks_collection()
            if tasks_collection:
                doc = tasks_collection.find_one({"_id": task_id})
                
                if doc:
                    return Task(
                        id=doc['_id'],
                        task_type=TaskType(doc['task_type']),
                        status=TaskStatus(doc['status']),
                        title=doc['title'],
                        description=doc.get('description', ''),
                        user_id=doc['user_id'],
                        created_at=doc['created_at'],
                        started_at=doc.get('started_at'),
                        completed_at=doc.get('completed_at'),
                        progress=doc.get('progress', 0.0),
                        progress_message=doc.get('progress_message', ''),
                        result=doc.get('result'),
                        error_message=doc.get('error_message'),
                        metadata=doc.get('metadata')
                    )
        except Exception as e:
            logger.error(f"Failed to get task {task_id}: {e}")
        return None
    
    def get_user_tasks(
        self,
        user_id: str,
        limit: int = 50,
        status_filter: Optional[List[TaskStatus]] = None
    ) -> List[Task]:
        """Get tasks for a specific user from MongoDB"""
        try:
            tasks_collection = db_manager.get_tasks_collection()
            if tasks_collection:
                query = {"user_id": user_id}
                
                if status_filter:
                    status_values = [status.value for status in status_filter]
                    query["status"] = {"$in": status_values}
                
                cursor = tasks_collection.find(query).sort("created_at", -1).limit(limit)
                
                tasks = []
                for doc in cursor:
                    tasks.append(Task(
                        id=doc['_id'],
                        task_type=TaskType(doc['task_type']),
                        status=TaskStatus(doc['status']),
                        title=doc['title'],
                        description=doc.get('description', ''),
                        user_id=doc['user_id'],
                        created_at=doc['created_at'],
                        started_at=doc.get('started_at'),
                        completed_at=doc.get('completed_at'),
                        progress=doc.get('progress', 0.0),
                        progress_message=doc.get('progress_message', ''),
                        result=doc.get('result'),
                        error_message=doc.get('error_message'),
                        metadata=doc.get('metadata')
                    ))
                
                return tasks
        except Exception as e:
            logger.error(f"Failed to get user tasks: {e}")
        return []
    
    def update_task_progress(self, task_id: str, progress: float, message: str = ""):
        """Update task progress in MongoDB"""
        try:
            tasks_collection = db_manager.get_tasks_collection()
            if tasks_collection:
                tasks_collection.update_one(
                    {"_id": task_id},
                    {"$set": {"progress": progress, "progress_message": message}}
                )
                logger.debug(f"Updated progress for task {task_id}: {progress}%")
        except Exception as e:
            logger.error(f"Failed to update task progress: {e}")
    
    def _start_task(self, task_id: str):
        """Start executing a task in a background thread"""
        task = self.get_task(task_id)
        if not task or task.status != TaskStatus.PENDING:
            return
        
        if task.task_type not in self.task_handlers:
            logger.error(f"No handler registered for task type: {task.task_type}")
            self._mark_task_failed(task_id, "No handler available for this task type")
            return
        
        # Mark task as running
        task.status = TaskStatus.RUNNING
        task.started_at = time.time()
        self._save_task(task)
        
        # Start task in background thread
        thread = threading.Thread(target=self._execute_task, args=(task_id,))
        thread.daemon = True
        self.running_tasks[task_id] = thread
        thread.start()
        
        logger.info(f"Started task {task_id}")
    
    def _execute_task(self, task_id: str):
        """Execute a task (runs in background thread)"""
        try:
            task = self.get_task(task_id)
            if not task:
                return
            
            handler = self.task_handlers[task.task_type]
            result = handler(task_id, task.metadata)
            
            # Mark task as completed
            task.status = TaskStatus.COMPLETED
            task.completed_at = time.time()
            task.progress = 100.0
            task.progress_message = "Task completed successfully"
            task.result = result
            self._save_task(task)
            
            logger.info(f"Task {task_id} completed successfully")
            
        except Exception as e:
            logger.error(f"Task {task_id} failed: {e}")
            self._mark_task_failed(task_id, str(e))
        
        finally:
            # Remove from running tasks
            self.running_tasks.pop(task_id, None)
            # Start next pending task if any
            self._start_next_pending_task()
    
    def _mark_task_failed(self, task_id: str, error_message: str):
        """Mark a task as failed"""
        task = self.get_task(task_id)
        if task:
            task.status = TaskStatus.FAILED
            task.completed_at = time.time()
            task.error_message = error_message
            self._save_task(task)
    
    def _start_next_pending_task(self):
        """Start the next pending task if under the concurrent limit"""
        if len(self.running_tasks) >= config.MAX_CONCURRENT_TASKS:
            return
        
        try:
            tasks_collection = db_manager.get_tasks_collection()
            if tasks_collection:
                doc = tasks_collection.find_one(
                    {"status": TaskStatus.PENDING.value},
                    sort=[("created_at", 1)]
                )
                
                if doc:
                    self._start_task(doc['_id'])
        except Exception as e:
            logger.error(f"Failed to start next pending task: {e}")
    
    def cancel_task(self, task_id: str, user_id: str) -> bool:
        """Cancel a task (only if it belongs to the user)"""
        task = self.get_task(task_id)
        if not task or task.user_id != user_id:
            return False
        
        if task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
            return False
        
        task.status = TaskStatus.CANCELLED
        task.completed_at = time.time()
        task.error_message = "Task cancelled by user"
        self._save_task(task)
        
        # Remove from running tasks if it's currently running
        if task_id in self.running_tasks:
            self.running_tasks.pop(task_id, None)
        
        logger.info(f"Task {task_id} cancelled by user {user_id}")
        return True
    
    def cleanup_old_tasks(self):
        """Clean up old completed/failed tasks from MongoDB"""
        cutoff_time = time.time() - (config.TASK_CLEANUP_HOURS * 3600)
        
        try:
            tasks_collection = db_manager.get_tasks_collection()
            if tasks_collection:
                result = tasks_collection.delete_many({
                    "completed_at": {"$lt": cutoff_time},
                    "status": {"$in": [TaskStatus.COMPLETED.value, TaskStatus.FAILED.value, TaskStatus.CANCELLED.value]}
                })
                
                deleted_count = result.deleted_count
                if deleted_count > 0:
                    logger.info(f"Cleaned up {deleted_count} old tasks")
        except Exception as e:
            logger.error(f"Failed to cleanup old tasks: {e}")

# Global task manager instance
task_manager = TaskManager()