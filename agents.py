"""
Web search agents and AI model integrations.
Handles OpenAI API calls, query refinement, and search agent initialization.
"""
import os
import logging
from typing import List, Optional, Any
import streamlit as st
from openai import OpenAI
from phi.agent import Agent
from phi.model.openai import OpenAIChat
from phi.tools.duckduckgo import DuckDuckGo
from phi.tools.googlesearch import GoogleSearch
from pydantic import BaseModel
from config import config

logger = logging.getLogger(__name__)

class SearchAgent:
    """Manages web search agents and AI interactions"""
    
    def __init__(self):
        self.client = OpenAI(api_key=config.OPENAI_API_KEY)
    
    def ask_gpt(self, prompt: str, response_model: BaseModel, system_instruction: str) -> Optional[Any]:
        """Call GPT with a system instruction and user prompt, parse using Pydantic model"""
        logger.debug("Calling GPT with provided prompt.")
        
        try:
            response = self.client.beta.chat.completions.parse(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                response_format=response_model,
            )
            logger.debug("GPT call succeeded.")
            return response.choices[0].message.parsed
        except Exception as e:
            error_msg = f"Error in GPT call: {e}"
            st.error(error_msg)
            logger.error(error_msg)
            return None
    
    def refine_query(self, query: str) -> str:
        """Refine user query for better search results"""
        logger.debug("Refining query.")
        
        try:
            with st.spinner("Refining query..."):
                response = self.client.chat.completions.create(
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
                logger.debug(f"Refined query: {refined_query}")
                return refined_query if refined_query else query
        except Exception as e:
            error_msg = f"Error refining query: {e}"
            st.error(error_msg)
            logger.error(error_msg)
            return query
    
    def create_web_agent(self, selected_engines: List[str]) -> Agent:
        """Initialize web agent with selected search tools"""
        logger.debug("Initializing web agent with search tools.")
        
        tools = []
        if "DuckDuckGo" in selected_engines:
            tools.append(DuckDuckGo())
        if "GoogleSearch" in selected_engines:
            tools.append(GoogleSearch())
        
        if not tools:
            logger.warning("No search engines selected, defaulting to DuckDuckGo")
            tools.append(DuckDuckGo())
        
        agent = Agent(
            name="Web Search Agent",
            model=OpenAIChat(id="gpt-4o", api_key=config.OPENAI_API_KEY),
            tools=tools,
            instructions=[
                "Provide accurate and comprehensive information.",
                "Cite sources when possible.",
                "Be concise but thorough in your responses."
            ],
            markdown=True,
        )
        logger.debug("Web agent initialized successfully.")
        return agent
    
    def run_web_agent(self, agent: Agent, query: str) -> str:
        """Execute web search agent with error handling"""
        logger.debug(f"Running web agent for query: {query}")
        
        try:
            response = agent.run(query)
            logger.debug("Web agent response received.")
            return response.content
        except Exception as e:
            error_msg = f"⚠️ An error occurred during search: {e}"
            st.error(error_msg)
            logger.error(f"Web agent error: {e} | Query: {query}")
            return error_msg

# Global search agent instance
search_agent = SearchAgent()