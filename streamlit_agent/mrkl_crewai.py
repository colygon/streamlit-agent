from pathlib import Path
from typing import List, Dict
import streamlit as st
from crewai import Agent, Task, Crew, Process
from langchain_openai import ChatOpenAI
from langchain_community.utilities import DuckDuckGoSearchAPIWrapper
from langchain_community.tools import DuckDuckGoSearchRun
from langchain.tools import Tool
from langchain_experimental.utilities import PythonREPL
from langchain import SQLDatabase
from streamlit_agent.clear_results import with_clear_container

DB_PATH = (Path(__file__).parent / "Chinook.db").absolute()

SAVED_SESSIONS = {
    "Who is Leo DiCaprio's girlfriend? What is her current age raised to the 0.43 power?": "Research and mathematical computation",
    "What is the full name of the artist who recently released an album called "
    "'The Storm Before the Calm' and are they in the FooBar database? If so, what albums of theirs "
    "are in the FooBar database?": "Artist research and database query",
}

st.set_page_config(
    page_title="MRKL with CrewAI", page_icon="🦜", layout="wide", initial_sidebar_state="collapsed"
)

"# 🦜🔗 MRKL with CrewAI"
"## Powered by 3 Specialized Reasoning Agents"

# Setup credentials in Streamlit
user_openai_api_key = st.sidebar.text_input(
    "OpenAI API Key", type="password", help="Set this to run your own custom questions."
)

if user_openai_api_key:
    openai_api_key = user_openai_api_key
    enable_custom = True
else:
    openai_api_key = "not_supplied"
    enable_custom = False

# Initialize LLM
llm = ChatOpenAI(temperature=0, openai_api_key=openai_api_key, model="gpt-4")

# Setup tools
search_wrapper = DuckDuckGoSearchAPIWrapper()
search_tool = DuckDuckGoSearchRun(api_wrapper=search_wrapper)

# Python REPL for calculations
python_repl = PythonREPL()

# Database setup
db = SQLDatabase.from_uri(f"sqlite:///{DB_PATH}")

def search_web(query: str) -> str:
    """Search the web for current information."""
    try:
        return search_tool.run(query)
    except Exception as e:
        return f"Search error: {str(e)}"

def calculate_math(expression: str) -> str:
    """Calculate mathematical expressions using Python."""
    try:
        # Clean the expression
        expression = expression.strip()
        result = python_repl.run(f"print({expression})")
        return str(result)
    except Exception as e:
        return f"Calculation error: {str(e)}"

def query_database(question: str) -> str:
    """Query the FooBar database for information about artists and albums."""
    try:
        # Generate SQL query from natural language
        sql_query = f"""
        SELECT * FROM Artist WHERE Name LIKE '%{question}%'
        UNION
        SELECT * FROM Album WHERE Title LIKE '%{question}%'
        LIMIT 10
        """
        result = db.run(sql_query)
        return result if result else "No results found in database"
    except Exception as e:
        return f"Database error: {str(e)}"

# Define CrewAI Agents
research_agent = Agent(
    role='Research Specialist',
    goal='Find accurate and current information from web searches',
    backstory="""You are an expert researcher with exceptional skills in finding
    relevant information online. You know how to formulate effective search queries
    and extract the most important facts from search results.""",
    verbose=True,
    allow_delegation=False,
    llm=llm
)

math_agent = Agent(
    role='Mathematical Analyst',
    goal='Perform accurate mathematical calculations and analyses',
    backstory="""You are a mathematical expert who can solve complex calculations
    with precision. You understand mathematical expressions and can compute results
    accurately using Python.""",
    verbose=True,
    allow_delegation=False,
    llm=llm
)

database_agent = Agent(
    role='Database Specialist',
    goal='Query and retrieve information from the FooBar database',
    backstory="""You are a database expert who specializes in querying SQL databases
    to find information about artists, albums, and music collections. You understand
    how to translate natural language questions into effective database queries.""",
    verbose=True,
    allow_delegation=False,
    llm=llm
)

def process_query_with_crew(user_query: str, status_container) -> str:
    """Process user query using CrewAI agents."""

    # Determine which agents are needed based on query analysis
    query_lower = user_query.lower()

    tasks = []
    agents_used = []

    # Create tasks based on query content
    if any(keyword in query_lower for keyword in ['who is', 'what is', 'current', 'recent', 'girlfriend', 'boyfriend']):
        agents_used.append("Research Specialist")
        research_task = Task(
            description=f"""Research the following query and provide factual information: {user_query}
            Focus on finding current and accurate information.""",
            agent=research_agent,
            expected_output="Detailed factual information based on web research"
        )
        tasks.append(research_task)

    if any(keyword in query_lower for keyword in ['power', 'calculate', 'age', 'raised', 'math', 'compute']):
        agents_used.append("Mathematical Analyst")
        math_task = Task(
            description=f"""Analyze this query for mathematical operations: {user_query}
            If calculations are needed, perform them accurately. Extract numbers and operations from the context.""",
            agent=math_agent,
            expected_output="Mathematical calculation results with step-by-step solution"
        )
        tasks.append(math_task)

    if any(keyword in query_lower for keyword in ['database', 'foobar', 'album', 'artist', 'db']):
        agents_used.append("Database Specialist")
        db_task = Task(
            description=f"""Query the FooBar database to answer: {user_query}
            Search for relevant artists and albums in the database.""",
            agent=database_agent,
            expected_output="Database query results with relevant information"
        )
        tasks.append(db_task)

    # If no specific agents identified, use research agent as default
    if not tasks:
        agents_used.append("Research Specialist (Default)")
        default_task = Task(
            description=f"""Answer the following query: {user_query}""",
            agent=research_agent,
            expected_output="Comprehensive answer to the query"
        )
        tasks.append(default_task)

    status_container.write(f"**Agents deployed:** {', '.join(agents_used)}")

    # Create and run the crew
    crew = Crew(
        agents=[research_agent, math_agent, database_agent],
        tasks=tasks,
        verbose=True,
        process=Process.sequential
    )

    with status_container:
        with st.spinner('Crew is working on your query...'):
            result = crew.kickoff()

    return str(result)

# UI Form
with st.form(key="form"):
    if not enable_custom:
        "Ask one of the sample questions, or enter your API Key in the sidebar to ask your own custom questions."
    prefilled = st.selectbox("Sample questions", sorted(SAVED_SESSIONS.keys())) or ""
    user_input = ""

    if enable_custom:
        user_input = st.text_input("Or, ask your own question")
    if not user_input:
        user_input = prefilled
    submit_clicked = st.form_submit_button("Submit Question")

output_container = st.empty()
if with_clear_container(submit_clicked):
    output_container = output_container.container()
    output_container.chat_message("user").write(user_input)

    answer_container = output_container.chat_message("assistant", avatar="🦜")
    status_container = answer_container.container()

    try:
        answer = process_query_with_crew(user_input, status_container)
        answer_container.write("### Answer")
        answer_container.write(answer)
    except Exception as e:
        answer_container.error(f"Error processing query: {str(e)}")
        answer_container.write("Please check your OpenAI API key and try again.")
