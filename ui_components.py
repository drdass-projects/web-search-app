"""
UI components for task management and monitoring.
Provides Streamlit widgets for viewing and managing background tasks.
"""
import json
import time
from datetime import datetime
from typing import List, Optional
import streamlit as st
import pandas as pd
from background_tasks import task_manager, TaskStatus, TaskType

class TaskUI:
    """UI components for task management"""
    
    @staticmethod
    def display_task_status_badge(status: TaskStatus) -> str:
        """Return a colored badge for task status"""
        status_colors = {
            TaskStatus.PENDING: "🟡",
            TaskStatus.RUNNING: "🔵",
            TaskStatus.COMPLETED: "✅",
            TaskStatus.FAILED: "❌",
            TaskStatus.CANCELLED: "⚫"
        }
        return status_colors.get(status, "⚪")
    
    @staticmethod
    def display_task_type_icon(task_type: TaskType) -> str:
        """Return an icon for task type"""
        type_icons = {
            TaskType.CSV_PROCESSING: "📊",
            TaskType.WEB_SEARCH: "🔍",
            TaskType.BULK_SEARCH: "🔍📋"
        }
        return type_icons.get(task_type, "📋")
    
    @staticmethod
    def format_duration(start_time: Optional[float], end_time: Optional[float] = None) -> str:
        """Format duration between timestamps"""
        if not start_time:
            return "Not started"
        
        end = end_time or time.time()
        duration = end - start_time
        
        if duration < 60:
            return f"{duration:.1f}s"
        elif duration < 3600:
            return f"{duration/60:.1f}m"
        else:
            return f"{duration/3600:.1f}h"
    
    @staticmethod
    def format_timestamp(timestamp: Optional[float]) -> str:
        """Format timestamp for display"""
        if not timestamp:
            return "N/A"
        return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")
    
    def display_task_list(self, user_id: str, status_filter: Optional[List[TaskStatus]] = None):
        """Display a list of user tasks"""
        st.subheader("📋 Background Tasks")
        
        # Get user tasks
        tasks = task_manager.get_user_tasks(user_id, limit=100, status_filter=status_filter)
        
        if not tasks:
            st.info("No tasks found.")
            return
        
        # Create task summary
        status_counts = {}
        for task in tasks:
            status_counts[task.status] = status_counts.get(task.status, 0) + 1
        
        # Display summary
        col1, col2, col3, col4, col5 = st.columns(5)
        with col1:
            st.metric("Pending", status_counts.get(TaskStatus.PENDING, 0))
        with col2:
            st.metric("Running", status_counts.get(TaskStatus.RUNNING, 0))
        with col3:
            st.metric("Completed", status_counts.get(TaskStatus.COMPLETED, 0))
        with col4:
            st.metric("Failed", status_counts.get(TaskStatus.FAILED, 0))
        with col5:
            st.metric("Cancelled", status_counts.get(TaskStatus.CANCELLED, 0))
        
        st.divider()
        
        # Display tasks
        for task in tasks:
            with st.container():
                col1, col2, col3, col4 = st.columns([1, 3, 2, 1])
                
                with col1:
                    st.write(f"{self.display_task_type_icon(task.task_type)} {self.display_task_status_badge(task.status)}")
                
                with col2:
                    st.write(f"**{task.title}**")
                    if task.description:
                        st.caption(task.description[:100] + "..." if len(task.description) > 100 else task.description)
                
                with col3:
                    st.caption(f"Created: {self.format_timestamp(task.created_at)}")
                    if task.status == TaskStatus.RUNNING and task.progress > 0:
                        st.progress(task.progress / 100.0)
                        st.caption(task.progress_message)
                    elif task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
                        duration = self.format_duration(task.started_at, task.completed_at)
                        st.caption(f"Duration: {duration}")
                
                with col4:
                    if st.button("Details", key=f"details_{task.id}"):
                        self.show_task_details(task)
                    
                    if task.status in [TaskStatus.PENDING, TaskStatus.RUNNING]:
                        if st.button("Cancel", key=f"cancel_{task.id}"):
                            if task_manager.cancel_task(task.id, user_id):
                                st.success("Task cancelled successfully!")
                                st.rerun()
                            else:
                                st.error("Failed to cancel task.")
                
                st.divider()
    
    def show_task_details(self, task):
        """Show detailed task information in a modal"""
        st.subheader(f"Task Details: {task.title}")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Basic Information:**")
            st.write(f"• ID: `{task.id}`")
            st.write(f"• Type: {self.display_task_type_icon(task.task_type)} {task.task_type.value}")
            st.write(f"• Status: {self.display_task_status_badge(task.status)} {task.status.value}")
            st.write(f"• Progress: {task.progress:.1f}%")
            if task.progress_message:
                st.write(f"• Message: {task.progress_message}")
        
        with col2:
            st.write("**Timeline:**")
            st.write(f"• Created: {self.format_timestamp(task.created_at)}")
            st.write(f"• Started: {self.format_timestamp(task.started_at)}")
            st.write(f"• Completed: {self.format_timestamp(task.completed_at)}")
            if task.started_at and task.completed_at:
                duration = self.format_duration(task.started_at, task.completed_at)
                st.write(f"• Duration: {duration}")
        
        if task.description:
            st.write("**Description:**")
            st.write(task.description)
        
        if task.error_message:
            st.error(f"**Error:** {task.error_message}")
        
        if task.result:
            st.write("**Results:**")
            with st.expander("View Results"):
                if isinstance(task.result, dict):
                    st.json(task.result)
                else:
                    st.write(task.result)
        
        if task.metadata:
            with st.expander("View Metadata"):
                st.json(task.metadata)
    
    def display_running_tasks_widget(self, user_id: str):
        """Display a compact widget showing currently running tasks"""
        running_tasks = task_manager.get_user_tasks(
            user_id, 
            limit=10, 
            status_filter=[TaskStatus.RUNNING]
        )
        
        if running_tasks:
            with st.sidebar:
                st.subheader("🔄 Running Tasks")
                for task in running_tasks:
                    with st.container():
                        st.write(f"{self.display_task_type_icon(task.task_type)} **{task.title[:30]}{'...' if len(task.title) > 30 else ''}**")
                        if task.progress > 0:
                            st.progress(task.progress / 100.0)
                            if task.progress_message:
                                st.caption(task.progress_message[:50] + "..." if len(task.progress_message) > 50 else task.progress_message)
                        st.divider()
    
    def display_task_filter_controls(self) -> Optional[List[TaskStatus]]:
        """Display filter controls and return selected status filter"""
        st.subheader("🔽 Filter Tasks")
        
        col1, col2 = st.columns(2)
        
        with col1:
            show_completed = st.checkbox("Show Completed", value=True)
            show_failed = st.checkbox("Show Failed", value=True)
        
        with col2:
            show_pending = st.checkbox("Show Pending", value=True)
            show_running = st.checkbox("Show Running", value=True)
            show_cancelled = st.checkbox("Show Cancelled", value=False)
        
        status_filter = []
        if show_pending:
            status_filter.append(TaskStatus.PENDING)
        if show_running:
            status_filter.append(TaskStatus.RUNNING)
        if show_completed:
            status_filter.append(TaskStatus.COMPLETED)
        if show_failed:
            status_filter.append(TaskStatus.FAILED)
        if show_cancelled:
            status_filter.append(TaskStatus.CANCELLED)
        
        return status_filter if status_filter else None
    
    def display_task_management_page(self, user_id: str):
        """Display the main task management page"""
        st.title("🎯 Task Management")
        
        # Auto-refresh option
        auto_refresh = st.checkbox("Auto-refresh (30s)", value=False)
        if auto_refresh:
            st.empty()  # This will cause the page to refresh
            time.sleep(30)
            st.rerun()
        
        # Manual refresh button
        if st.button("🔄 Refresh Tasks"):
            st.rerun()
        
        st.divider()
        
        # Filter controls
        status_filter = self.display_task_filter_controls()
        
        st.divider()
        
        # Task list
        self.display_task_list(user_id, status_filter)
        
        # Cleanup old tasks button (admin only)
        if st.session_state.get('is_admin', False):
            st.divider()
            if st.button("🧹 Cleanup Old Tasks"):
                with st.spinner("Cleaning up old tasks..."):
                    task_manager.cleanup_old_tasks()
                st.success("Old tasks cleaned up successfully!")

# Global task UI instance
task_ui = TaskUI()