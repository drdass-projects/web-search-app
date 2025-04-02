import os
import json
import uuid
import logging
import hashlib
import time
import pymongo
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from pydantic import BaseModel, create_model

# Import your agent modules and search tools (used in chat mode)
from phi.agent import Agent
from openai import OpenAI
from phi.model.openai import OpenAIChat
from phi.tools.duckduckgo import DuckDuckGo
from phi.tools.googlesearch import GoogleSearch
from pymongo import MongoClient

# =============================================================================
#Health Check
# =============================================================================
# Load the dotenv file
load_dotenv()

# Configure logging to output debug details to the Streamlit app.
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s %(levelname)s: %(message)s')

# =============================================================================
# Sidebar Configuration & Utility Functions
# =============================================================================

def mongo_init():
    MONGO_URI = os.getenv("MONGO_URI")
    if not MONGO_URI:
        st.error("MONGO_URI not set. Check configuration.")
        logging.error("Environment variable MONGO_URI is missing.")
        return None
    try:
        client = pymongo.MongoClient(MONGO_URI)
        logging.debug("MongoDB client created successfully.")
        return client
    except pymongo.errors.ConnectionError as e:
        st.error("Failed to connect to MongoDB.")
        logging.error(f"MongoDB Connection Error: {e}")
        return None

def is_valid_username(username):
    '''Validate username format'''
    if not username or len(username) < 3 or len(username) > 32:
        logging.debug("Username failed length validation.")
        return False
    # Allow only alphanumeric characters and underscores
    valid = all(c.isalnum() or c == '_' for c in username)
    if not valid:
        logging.debug("Username contains invalid characters.")
    return valid

def get_users_collection():
    client = mongo_init()
    if client is None:
        return None
    MONGO_USERS_DATABASE = os.getenv("MONGO_USERS_DATABASE")
    MONGO_USERS_COLLECTION = os.getenv("MONGO_USERS_COLLECTION")
    if not MONGO_USERS_DATABASE or not MONGO_USERS_COLLECTION:
        st.error("MongoDB database or collection configuration missing.")
        logging.error("MONGO_USERS_DATABASE or MONGO_USERS_COLLECTION is missing.")
        return None
    db = client[MONGO_USERS_DATABASE]
    collection = db[MONGO_USERS_COLLECTION]
    logging.debug("Users collection acquired.")
    return collection

def hash_password(password):
    ''' Hash the password using SHA-256 '''
    hashed = hashlib.sha256(password.encode()).hexdigest()
    logging.debug("Password hashed successfully.")
    return hashed

def check_password(password, hashed_password):
    ''' Check if the password matches the hashed password '''
    valid = hash_password(password) == hashed_password
    logging.debug(f"Password match: {valid}.")
    return valid

def authenticate(username, password):
    ''' Authenticate the user by checking the username and password '''
    logging.debug(f"Attempting authentication for username: {username}")
    if not username or not password:
        st.error("Username and password are required.")
        logging.debug("Missing username or password.")
        return False

    if not is_valid_username(username):
        st.error("Invalid username format.")
        logging.debug(f"Username '{username}' failed validation.")
        return False

    users = get_users_collection()
    if users is None:
        logging.error("Unable to get users collection.")
        return False

    # Use the correctly defined username variable in the query.
    user = users.find_one(
        {"username": username},
        {"username": 1, "password": 1, "end_date": 1, "is_admin": 1, "name": 1}
    )
    logging.debug(f"User lookup result: {user}")
    if user:
        try:
            if check_password(password, user["password"]):
                if user["end_date"] > time.time():
                    st.session_state['logged_in'] = True
                    st.session_state['name'] = user["name"]
                    st.session_state['username'] = user["username"]
                    st.session_state['is_admin'] = user["is_admin"]
                    st.success(f"Welcome, {user['name']}!")
                    logging.info(f"User {user['username']} logged in successfully.")
                    return True
                else:
                    st.error("User access has expired. Please contact the admin to extend access.")
                    logging.warning(f"Expired access attempt for user {user['username']}.")
                    return False
            else:
                st.error("Invalid username or password.")
                logging.warning(f"Password mismatch for user {username}.")
                return False
        except Exception as e:
            st.error("Authentication error.")
            logging.error(f"Error during authentication for user {username}: {e}")
            return False
    else:
        st.error("Invalid username or password.")
        logging.warning(f"User not found for username: {username}")
        return False

def login_page():
    ''' Login Page '''
    if st.session_state.get('logged_in'):
        home()
    st.title("Login Page")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    if st.button("Login"):
        if authenticate(username, password):
            st.session_state['login_attempts'] = 0
            home()
            st.rerun()
        else:
            st.session_state['login_attempts'] = st.session_state.get('login_attempts', 0) + 1
            logging.debug(f"Failed login attempts: {st.session_state['login_attempts']}")
            if st.session_state['login_attempts'] >= 5:
                st.error("Too many failed login attempts. Please try again later.")
                logging.warning(f"Account locked due to too many failed attempts for username: {username}")
                st.stop()

def logout():
    '''Handle logout and clear session state'''
    logging.debug("Logging out. Clearing session state.")
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state['logged_in'] = False
    st.rerun()

# =============================================================================
# Global Checkpoint Setup
# =============================================================================

def write_checkpoint(result: dict, checkpoint_file: str):
    """Append a processed row to the checkpoint file."""
    file_exists = os.path.exists(checkpoint_file)
    try:
        df = pd.DataFrame([result])
        df.to_csv(checkpoint_file, mode="a", header=not file_exists, index=False)
        logging.debug(f"Checkpoint updated for id: {result.get('id')}")
    except Exception as e:
        logging.error(f"Error writing checkpoint for {result.get('id')}: {e}")

# =============================================================================
# Helper Functions (used in both modes)
# =============================================================================

def ask_gpt(prompt, response_model, system_instruction):
    """Call GPT with a system instruction and a user prompt and parse using a Pydantic model."""
    logging.debug("Calling GPT with provided prompt.")
    client = OpenAI()
    try:
        response = client.beta.chat.completions.parse(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            response_format=response_model,  # Expecting a Pydantic model for parsing
        )
        logging.debug("GPT call succeeded.")
        return response.choices[0].message.parsed
    except Exception as e:
        st.error(f"Error in GPT call: {e}")
        logging.error(f"GPT call error: {e}")
        return None

def refine_query(query: str) -> str:
    logging.debug("Refining query.")
    client = OpenAI()
    with st.spinner("Refining query..."):
        try:
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{
                    "role": "user",
                    "content": (
                        "Refine the text and make it optimal for searching in a search engine. "
                        "If unclear, return the same query back. Query: " + query
                    )
                }],
                stream=False
            )
            refined_query = response.choices[0].message.content.strip()
            logging.debug(f"Refined query: {refined_query}")
            return refined_query if refined_query else query
        except Exception as e:
            st.error(f"Error refining query: {e}")
            logging.error(f"Refine query error: {e}")
            return query

def web_agent_init():
    logging.debug("Initializing web agent with search tools.")
    tools = []
    selected_engines = st.session_state.get('selected_engines', [])
    if "DuckDuckGo" in selected_engines:
        tools.append(DuckDuckGo())
    if "GoogleSearch" in selected_engines:
        tools.append(GoogleSearch())
    agent = Agent(
        name="Web Agent",
        model=OpenAIChat(id="gpt-4o", api_key=os.getenv("OPENAI_API_KEY")),
        tools=tools,
        instructions=["Provide accurate data without any modification."],
        markdown=True,
    )
    logging.debug("Web agent initialized.")
    return agent

def web_agent_run(web_agent, query):
    logging.debug(f"Running web agent for query: {query}")
    try:
        response = web_agent.run(query)
        logging.debug("Web agent response received.")
        return response.content
    except Exception as e:
        error_msg = f"⚠️ An error occurred during search: {e}"
        st.error(error_msg)
        logging.error(f"Web agent error: {e} | Query: {query}")
        return error_msg

# =============================================================================
# CSV Mode: Process a Single CSV Row Using Custom Prompt/Output Fields
# =============================================================================

def process_row(row: dict, checkpoint_file: str, search_required: bool) -> dict:
    logging.debug("Processing a CSV row.")
    input_value = row.get(query_column)
    row_id = row.get("deal_id") or str(uuid.uuid4())
    result = {"id": row_id, "input_value": input_value}

    if pd.notna(input_value) and str(input_value).strip() != "":
        if search_required:
            logging.debug("CSV processing in search mode enabled.")
            search_agent = web_agent_init()
            search_result = web_agent_run(search_agent, str(input_value))
            logging.debug(f"Search result: {search_result}")
            if "{search}" in csv_analysis_prompt:
                prompt_to_use = csv_analysis_prompt.replace("{input}", str(input_value)).replace("{search}", search_result)
            else:
                prompt_to_use = csv_analysis_prompt.replace("{input}", str(input_value))
                prompt_to_use += f"\n\nSearch Results:\n{search_result}"
        else:
            logging.debug("CSV processing in no-search mode.")
            prompt_to_use = csv_analysis_prompt.replace("{input}", str(input_value))

        system_instruction = (
            f"You are a helpful assistant. Provide the answer in JSON format with the following keys: "
            f"{', '.join(csv_output_fields)}."
        )
        gpt_response = ask_gpt(prompt_to_use, DynamicOutputModel, system_instruction)
        if gpt_response:
            for field in csv_output_fields:
                try:
                    result[field] = getattr(gpt_response, field)
                except Exception as e:
                    result[field] = f"Parsing error: {e}"
                    logging.error(f"Error parsing field {field}: {e}")
        else:
            for field in csv_output_fields:
                result[field] = "GPT error"
    else:
        result["error"] = "No valid input value provided."
        logging.warning("CSV row missing a valid input value.")
    write_checkpoint(result, checkpoint_file)
    return result

# =============================================================================
# Main Application Function
# =============================================================================

def home():
    '''Home page with all functionalities'''
    if not st.session_state.get('logged_in', False):
        login_page()
        return

    if 'selected_engines' not in st.session_state:
        st.session_state['selected_engines'] = ["DuckDuckGo", "GoogleSearch"]

    st.sidebar.title(f"Welcome, {st.session_state.get('name', '')}")

    if st.sidebar.button('Logout', key='logout_button'):
        logout()
        return

    st.sidebar.header("Search Engine Options (For Chat Mode)")
    st.session_state['selected_engines'] = st.sidebar.multiselect(
        "Select search engine(s) to use for chat queries:",
        options=["DuckDuckGo", "GoogleSearch"],
        default=st.session_state['selected_engines']
    )
    st.session_state['refine_query_checkbox'] = st.sidebar.checkbox(
        "Enable query refinement",
        help="Refine the user query for better search results."
    )
    # --- CSV Configuration ---
    csv_name = st.sidebar.text_input("Enter CSV file name", "sample.csv",
                                     help="Used to create a checkpoint file for partial results.").replace(".csv", "")
    clear_checkpoint = st.sidebar.button("Clear Checkpoint", help="Clears the checkpoint file.")
    if clear_checkpoint and csv_name:
        checkpoint_file = f"{os.path.splitext(csv_name)[0]}_partial_results.csv"
        if os.path.exists(checkpoint_file):
            os.remove(checkpoint_file)
            logging.info("Checkpoint file cleared.")
        st.success("Checkpoint file cleared.")
    elif clear_checkpoint:
        st.error("Please enter a CSV file name to clear the checkpoint file.")

    st.sidebar.header("CSV File Processing")
    uploaded_file = st.sidebar.file_uploader("Upload CSV file", type="csv", key="csv_file")
    global query_column, csv_analysis_prompt, csv_output_fields, DynamicOutputModel
    query_column = st.sidebar.text_input(
        "Enter the column name containing input values",
        "input_value",
        help="Column’s value will be substituted into your prompt where {input} appears."
    )

    csv_analysis_prompt = st.sidebar.text_area(
        "Enter CSV analysis prompt (for each row):",
        help="Include {input} as a placeholder; optionally include {search} for search results."
    )
    csv_output_fields_input = st.sidebar.text_input(
        "Enter CSV output field names (comma separated):",
        help="For example: summary, score, recommendation"
    )
    if csv_output_fields_input:
        csv_output_fields = [field.strip() for field in csv_output_fields_input.split(",") if field.strip()]
        DynamicOutputModel = create_model("DynamicOutputModel", **{field: (str, ...) for field in csv_output_fields})
    else:
        csv_output_fields = []
        class DefaultOutputModel(BaseModel):
            result: str
        DynamicOutputModel = DefaultOutputModel

    csv_search_required = st.sidebar.checkbox(
        "Search Required",
        value=True,
        help="If checked, each CSV row will perform an online search using the input value."
    )
    st.sidebar.button('Logout', on_click=logout)

    st.title("Chat and CSV Analysis App")

    if "messages" not in st.session_state:
        st.session_state["messages"] = []

    for msg in st.session_state["messages"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if prompt := st.chat_input("Enter a message..."):
        st.session_state["messages"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        if prompt.strip().lower() in ["csv", "file_mode"]:
            if uploaded_file is None:
                st.error("CSV mode activated. Please upload a CSV file in the sidebar for processing.")
            else:
                if not csv_analysis_prompt or not csv_output_fields_input:
                    st.error("For CSV processing, please provide both the CSV analysis prompt and output field names.")
                else:
                    try:
                        df = pd.read_csv(uploaded_file)
                    except Exception as e:
                        st.error(f"Error reading CSV file: {e}")
                        logging.error(f"CSV read error: {e}")
                        df = None
                    if df is not None:
                        if query_column not in df.columns:
                            st.error(f"Column '{query_column}' not found in the CSV file.")
                        else:
                            if "id" not in df.columns:
                                df["id"] = [str(uuid.uuid4()) for _ in range(len(df))]
                            csv_file_name = uploaded_file.name
                            checkpoint_file = f"{os.path.splitext(csv_file_name)[0]}_partial_results.csv"
                            if os.path.exists(checkpoint_file):
                                try:
                                    checkpoint_df = pd.read_csv(checkpoint_file, dtype=str)
                                    processed_ids = set(checkpoint_df["id"].astype(str))
                                    df_to_process = df[~df["id"].astype(str).isin(processed_ids)]
                                    if len(df_to_process) < len(df):
                                        st.info(f"Resuming processing. {len(df)-len(df_to_process)} row(s) already processed.")
                                    else:
                                        st.info("No new rows to process.")
                                except Exception as e:
                                    st.error(f"Error loading checkpoint: {e}")
                                    logging.error(f"Checkpoint read error: {e}")
                                    df_to_process = df
                            else:
                                df_to_process = df

                            results = []
                            progress_bar = st.progress(0)
                            total_rows = len(df_to_process)
                            processed_count = 0

                            with st.spinner("Processing CSV file..."):
                                for _, row in df_to_process.iterrows():
                                    try:
                                        result = process_row(row, checkpoint_file, csv_search_required)
                                        logging.debug(f"Processed CSV row id: {result.get('id')}")
                                        results.append(result)
                                    except Exception as e:
                                        st.error(f"Error processing a row: {e}")
                                        logging.error(f"Row processing error: {e}")
                                    processed_count += 1
                                    progress_bar.progress(min(processed_count / total_rows, 1.0))

                            try:
                                checkpoint_df = pd.read_csv(checkpoint_file, dtype=str) if os.path.exists(checkpoint_file) else pd.DataFrame()
                            except Exception as e:
                                st.error(f"Error reading checkpoint file: {e}")
                                logging.error(f"Checkpoint file error: {e}")
                                checkpoint_df = pd.DataFrame()

                            new_df = pd.DataFrame(results)
                            final_df = pd.concat([checkpoint_df, new_df]).drop_duplicates(subset=["id"], keep="last")
                            csv_output = final_df.to_csv(index=False)
                            st.download_button(
                                label="Download Updated CSV",
                                data=csv_output,
                                file_name="updated_results.csv",
                                mime="text/csv"
                            )
                            st.success("CSV processing complete.")
        else:
            refined_prompt = prompt
            if st.session_state.get("refine_query_checkbox"):
                try:
                    refined_prompt = refine_query(prompt)
                except Exception as e:
                    st.error(f"Error refining prompt: {e}")
                    refined_prompt = prompt
            web_agent = web_agent_init()
            with st.spinner("Thinking..."):
                assistant_response = web_agent_run(web_agent, refined_prompt)
            with st.chat_message("assistant"):
                st.markdown(assistant_response)
            st.session_state["messages"].append({"role": "assistant", "content": assistant_response})

if not st.session_state.get('logged_in', False):
    login_page()
elif st.session_state.get('logged_in') and st.session_state.get('name', "") != "":
    home()