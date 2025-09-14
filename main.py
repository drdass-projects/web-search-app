"""
Enhanced Web Search Application with Background Tasks and Improved UI
Main application file that coordinates all components.
"""
import os
import json
import uuid
import logging
import pandas as pd
import streamlit as st
from typing import Optional, List

# Import our modular components
from config import config
from auth import auth_manager
from database import db_manager
from agents import search_agent
from csv_processor import csv_processor
from background_tasks import task_manager, TaskType
from ui_components import task_ui
from error_handling import error_handler

logger = logging.getLogger(__name__)

class WebSearchApp:
    """Main application class coordinating all components"""
    
    def __init__(self):
        self.initialize_session_state()
        self.setup_page_config()
    
    def initialize_session_state(self):
        """Initialize session state variables"""
        if 'logged_in' not in st.session_state:
            st.session_state['logged_in'] = False
        
        if 'selected_engines' not in st.session_state:
            st.session_state['selected_engines'] = ["DuckDuckGo", "GoogleSearch"]
        
        if 'refine_query_checkbox' not in st.session_state:
            st.session_state['refine_query_checkbox'] = True
        
        if "messages" not in st.session_state:
            st.session_state["messages"] = []
        
        if 'current_page' not in st.session_state:
            st.session_state['current_page'] = 'home'
    
    def setup_page_config(self):
        """Configure Streamlit page settings"""
        st.set_page_config(
            page_title="Web Search & Analysis App",
            page_icon="🔍",
            layout="wide",
            initial_sidebar_state="expanded"
        )
    
    @error_handler.with_error_handling("validating configuration")
    def validate_configuration(self) -> bool:
        """Validate application configuration"""
        return error_handler.validate_config()
    
    def render_login_page(self):
        """Render the login page"""
        st.title("🔐 Web Search & Analysis App")
        st.subheader("Please log in to continue")
        
        # Center the login form
        col1, col2, col3 = st.columns([1, 2, 1])
        
        with col2:
            with st.form("login_form"):
                st.markdown("### Login")
                username = st.text_input("Username", placeholder="Enter your username")
                password = st.text_input("Password", type="password", placeholder="Enter your password")
                submit_button = st.form_submit_button("Login", use_container_width=True)
                
                if submit_button:
                    if not username or not password:
                        st.error("Please enter both username and password.")
                    else:
                        if auth_manager.authenticate(username, password):
                            st.success("Login successful! Redirecting...")
                            st.rerun()
                        else:
                            if auth_manager.handle_failed_login(username):
                                st.stop()  # Stop execution if account is locked
        
        # Show app information
        st.divider()
        st.info("This application provides AI-powered web search and CSV analysis capabilities.")
    
    def render_sidebar(self):
        """Render the sidebar with navigation and settings"""
        with st.sidebar:
            st.title(f"👋 Welcome, {st.session_state.get('name', '')}")
            
            # Navigation menu
            st.subheader("📱 Navigation")
            pages = {
                "🏠 Home": "home",
                "💬 Chat": "chat",
                "📊 CSV Analysis": "csv",
                "🎯 Task Management": "tasks"
            }
            
            selected_page = st.radio("Go to:", list(pages.keys()), key="page_selector")
            st.session_state['current_page'] = pages[selected_page]
            
            st.divider()
            
            # Search engine settings
            st.subheader("🔧 Search Settings")
            st.session_state['selected_engines'] = st.multiselect(
                "Search engines:",
                options=["DuckDuckGo", "GoogleSearch"],
                default=st.session_state['selected_engines'],
                help="Select which search engines to use"
            )
            
            st.session_state['refine_query_checkbox'] = st.checkbox(
                "🎯 Enable query refinement",
                value=st.session_state['refine_query_checkbox'],
                help="Use AI to optimize your queries for better search results"
            )
            
            st.divider()
            
            # Running tasks widget
            task_ui.display_running_tasks_widget(st.session_state.get('username', ''))
            
            # Logout button
            if st.button("🚪 Logout", use_container_width=True):
                auth_manager.logout()
                st.rerun()
    
    def render_home_page(self):
        """Render the home page with overview"""
        st.title("🏠 Web Search & Analysis Dashboard")
        
        # Quick stats
        col1, col2, col3, col4 = st.columns(4)
        user_id = st.session_state.get('username', '')
        
        with col1:
            running_tasks = task_manager.get_user_tasks(user_id, limit=100, status_filter=[])
            st.metric("Total Tasks", len(running_tasks))
        
        with col2:
            from background_tasks import TaskStatus
            running_count = len(task_manager.get_user_tasks(user_id, status_filter=[TaskStatus.RUNNING]))
            st.metric("Running Tasks", running_count)
        
        with col3:
            completed_count = len(task_manager.get_user_tasks(user_id, status_filter=[TaskStatus.COMPLETED]))
            st.metric("Completed Tasks", completed_count)
        
        with col4:
            failed_count = len(task_manager.get_user_tasks(user_id, status_filter=[TaskStatus.FAILED]))
            st.metric("Failed Tasks", failed_count)
        
        st.divider()
        
        # Recent activity
        st.subheader("📈 Recent Activity")
        recent_tasks = task_manager.get_user_tasks(user_id, limit=5)
        
        if recent_tasks:
            for task in recent_tasks:
                col1, col2, col3 = st.columns([1, 3, 1])
                with col1:
                    st.write(f"{task_ui.display_task_type_icon(task.task_type)} {task_ui.display_task_status_badge(task.status)}")
                with col2:
                    st.write(f"**{task.title}**")
                    st.caption(f"Created: {task_ui.format_timestamp(task.created_at)}")
                with col3:
                    if task.status == TaskStatus.RUNNING and task.progress > 0:
                        st.progress(task.progress / 100.0)
        else:
            st.info("No recent tasks found. Start by using the Chat or CSV Analysis features!")
        
        st.divider()
        
        # Quick actions
        st.subheader("⚡ Quick Actions")
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("💬 Start Chat Session", use_container_width=True):
                st.session_state['current_page'] = 'chat'
                st.rerun()
        
        with col2:
            if st.button("📊 Upload CSV for Analysis", use_container_width=True):
                st.session_state['current_page'] = 'csv'
                st.rerun()
        
        with col3:
            if st.button("🎯 View All Tasks", use_container_width=True):
                st.session_state['current_page'] = 'tasks'
                st.rerun()
    
    def render_chat_page(self):
        """Render the chat interface"""
        st.title("💬 AI Chat with Web Search")
        
        # Display chat messages
        for msg in st.session_state["messages"]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
        
        # Chat input
        if prompt := st.chat_input("Ask me anything..."):
            # Add user message to chat history
            st.session_state["messages"].append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)
            
            # Process the query
            with st.chat_message("assistant"):
                with st.spinner("Searching and thinking..."):
                    try:
                        # Refine query if enabled
                        refined_prompt = prompt
                        if st.session_state.get("refine_query_checkbox"):
                            refined_prompt = search_agent.refine_query(prompt)
                            if refined_prompt != prompt:
                                st.caption(f"🎯 Refined query: {refined_prompt}")
                        
                        # Create and run web agent
                        web_agent = search_agent.create_web_agent(st.session_state['selected_engines'])
                        assistant_response = search_agent.run_web_agent(web_agent, refined_prompt)
                        
                        # Display response
                        st.markdown(assistant_response)
                        
                        # Add assistant response to chat history
                        st.session_state["messages"].append({"role": "assistant", "content": assistant_response})
                        
                    except Exception as e:
                        error_handler.handle_error(e, "processing chat query")
        
        # Clear chat button
        if st.button("🗑️ Clear Chat History"):
            st.session_state["messages"] = []
            st.rerun()
    
    def render_csv_page(self):
        """Render the CSV analysis page"""
        st.title("📊 CSV Analysis with AI")
        
        # File upload
        uploaded_file = st.file_uploader(
            "📁 Upload CSV file", 
            type="csv", 
            help="Upload a CSV file to analyze with AI"
        )
        
        if uploaded_file:
            try:
                df = pd.read_csv(uploaded_file)
                st.success(f"✅ File uploaded successfully! Found {len(df)} rows and {len(df.columns)} columns.")
                
                # Show preview
                with st.expander("📋 Data Preview"):
                    st.dataframe(df.head())
                
                # Configuration section
                st.subheader("⚙️ Analysis Configuration")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    query_column = st.selectbox(
                        "Input column:",
                        options=df.columns.tolist(),
                        help="Select the column containing values to analyze"
                    )
                    
                    search_required = st.checkbox(
                        "🔍 Include web search",
                        value=True,
                        help="Enable web search for each row (slower but more comprehensive)"
                    )
                
                with col2:
                    output_fields_input = st.text_input(
                        "Output fields (comma-separated):",
                        placeholder="summary, score, recommendation",
                        help="Specify what fields you want in the analysis results"
                    )
                
                analysis_prompt = st.text_area(
                    "Analysis prompt:",
                    placeholder="Analyze the following input: {input}\n\nProvide a summary and recommendation.",
                    help="Use {input} as placeholder for the column value. Optionally use {search} for search results.",
                    height=100
                )
                
                # Validation and processing
                if st.button("🚀 Start Analysis", type="primary"):
                    config_data = {
                        "query_column": query_column,
                        "analysis_prompt": analysis_prompt,
                        "output_fields_input": output_fields_input,
                        "search_required": search_required
                    }
                    
                    validation = csv_processor.validate_csv_config(
                        df, query_column, analysis_prompt, output_fields_input
                    )
                    
                    if validation["valid"]:
                        if validation["warnings"]:
                            for warning in validation["warnings"]:
                                st.warning(warning)
                        
                        # Create background task
                        try:
                            config_for_task = {
                                "query_column": query_column,
                                "analysis_prompt": analysis_prompt,
                                "output_fields": validation["output_fields"],
                                "search_required": search_required
                            }
                            
                            task_id = csv_processor.create_csv_processing_task(
                                user_id=st.session_state.get('username', ''),
                                file_name=uploaded_file.name,
                                df=df,
                                config=config_for_task
                            )
                            
                            st.success(f"✅ Analysis task created! Task ID: {task_id}")
                            st.info("You can monitor the progress in the Task Management page.")
                            
                            if st.button("📊 View Task Progress"):
                                st.session_state['current_page'] = 'tasks'
                                st.rerun()
                                
                        except Exception as e:
                            error_handler.handle_error(e, "creating CSV analysis task")
                    else:
                        for error in validation["errors"]:
                            st.error(error)
            
            except Exception as e:
                error_handler.handle_error(e, "reading CSV file")
        else:
            # Show instructions
            st.info("""
            📝 **Instructions:**
            1. Upload a CSV file using the file uploader above
            2. Select the column you want to analyze
            3. Configure the analysis prompt and output fields
            4. Start the analysis - it will run in the background
            5. Monitor progress in the Task Management page
            """)
    
    def render_tasks_page(self):
        """Render the task management page"""
        user_id = st.session_state.get('username', '')
        task_ui.display_task_management_page(user_id)
    
    @error_handler.with_error_handling("running main application")
    def run(self):
        """Main application entry point"""
        # Validate configuration first
        if not self.validate_configuration():
            st.stop()
        
        # Check if user is logged in and session is valid
        if not st.session_state.get('logged_in') or not auth_manager.is_session_valid():
            self.render_login_page()
            return
        
        # Render sidebar
        self.render_sidebar()
        
        # Render main content based on current page
        page = st.session_state.get('current_page', 'home')
        
        if page == 'home':
            self.render_home_page()
        elif page == 'chat':
            self.render_chat_page()
        elif page == 'csv':
            self.render_csv_page()
        elif page == 'tasks':
            self.render_tasks_page()
        else:
            st.error("Unknown page selected")

# Application entry point
if __name__ == "__main__":
    app = WebSearchApp()
    app.run()