## Project Overview

This is a small Student Management application demonstrating how an AI

assistant can interact with a database through the Model Context

Protocol (MCP).

The user asks a question in natural language. Groq's LLM interprets the

request and selects an available operation. The Python MCP client

executes that operation against the MCP server. The server provides

database actions through Tools, database information through Resources,

and reusable instructions through Prompts. The result is then returned

to the LLM to produce a natural-language answer.

**This POC demonstrates MCP Tools, Resources, Prompts, an MCP

client/server connection, SQLite, and Groq tool calling.**

## Technologies Used

  Python: Implements the server and client.

  MCP Python SDK: Provides MCP server/client functionality.

  SQLite: Stores student records locally.

  Groq API: Hosts the LLM inference endpoint used by the client.

  dotenv: Loads configuration such as the API key from .env.

  MCP Inspector: Helps inspect and test the server's tools,

    resources and prompts.

  STDIO transport: Connects the client to the locally launched

    server process.

## Project Structure

MCP_Student_Demo/

├── server.py

├── ai_client.py

├── students.db

├── .env

└── venv/

  server.py: Creates the database table and exposes MCP Tools,

    Resources and Prompts.

  ai_client.py: Connects to the MCP server, discovers tools,

    presents MCP operations to Groq, routes selected operations, and

    displays the final response.

  students.db: SQLite database created/initialized by the server.

  .env: Holds the Groq API key and model name.

  venv/: Python virtual environment.

## Setup

Create and activate the virtual environment

python -m venv venv

.\venv\Scripts\Activate.ps1

Install dependencies

Install the packages used by the project (use the versions/requirements

file if you have one):

pip install mcp groq python-dotenv

Configure .env

Create .env in the project directory:

GROQ_API_KEY=your_groq_api_key

GROQ_MODEL=openai/gpt-oss-20b

Do not commit or share the API key. Add .env to .gitignore.

Run the POC

python ai_client.py

The client launches the server process using the Python interpreter and

the server script path. You do not need to launch server.py in a

separate terminal for the normal client flow.

## MCP in Simple Terms

MCP (Model Context Protocol) is a protocol that standardizes how an AI

application connects to external tools and contextual information.

In this POC: - The MCP host/application is the AI client application

you run (ai_client.py together with the LLM interaction logic). - The

MCP client is the protocol client created by the MCP SDK in

ai_client.py. - The MCP server is server.py, which exposes

student-management capabilities. - The LLM is the Groq-served model.

It interprets the request and chooses operations based on the

descriptions/schema provided. - SQLite is the underlying data store.

MCP is not the LLM. It is the protocol used by the application to

communicate with the MCP server.

## The Three Main MCP Features

A. Tools --- perform actions

Tools are functions the server exposes for an AI application to call.

Tools in this POC:

  Tool                                 Purpose

  ------------------------------------ -------------------------------------

  add_student(name, course, email)   Insert a student record

  get_students()                     Return all student records

  search_student(student_id)         Find a student by ID

  count_students()                   Return the total number of students

Tools are appropriate for operations or actions. The server performs the

requested operation and returns a result.

## Resources --- provide data/context

Resources provide information to the MCP application. They are not the

same as action-oriented tools.

  Resource URI           Data

  ---------------------- ---------------------------------------------

  students://all       All student records

  students://summary   Total students and counts grouped by course

In this POC, the client reads Resources with read_resource(...). The

server's resource handler queries SQLite and returns the data.

## Prompts --- reusable instructions

Prompts are reusable instruction templates that an MCP server can expose

to the client.

  -----------------------------------------------------------------------

  Prompt                  Input                   Purpose

  ----------------------- ----------------------- -----------------------

  student_summary       course                Instructions for

                                                  preparing a

                                                  course-specific student

                                                  summary

  student_report        student_name          Instructions for

                                                  preparing an individual

                                                  student report

  -----------------------------------------------------------------------

Prompts return instructions/messages. A prompt does not automatically

query the database or run an LLM. The application uses the prompt and

separately retrieves the necessary data, then sends the relevant

information to the LLM.

## Server (server.py) --- What It Does

Database initialization

The server initializes the students table if it does not exist. The

table contains:

  Column     Description

  ---------- ----------------------------------------------

  id       Integer primary key, automatically generated

  name     Student name

  course   Course name

  email    Unique student email

SQLite stores the records in students.db. Parameterized SQL is used

for database input, rather than constructing SQL with string

concatenation.

Tool logic

  `add_student`: Inserts the supplied name, course and email. A

    duplicate email is handled through an integrity-error response.

  `get_students`: Selects student records and returns them as

    structured rows/dictionaries.

  `search_student`: Uses a student ID to look up a record. If no

    record is found, it returns a not-found message.

  `count_students`: Counts the records and returns the total.

Resource logic

  `students://all`: Reads the records and returns the student

    data.

  `students://summary`: Retrieves the total count and groups

    records by course.

Prompt logic

  `student_summary(course)`: Returns instructions to summarize

    students for the requested course, including student names and

    emails, while prohibiting invented information.

  `student_report(student_name)`: Returns instructions to prepare

    an individual report from available records and to clearly state

    when information is missing.

Server startup

The server initializes the database, then runs the MCP server when

server.py is launched as the main script. When the client starts the

server process, the MCP SDK communicates through STDIO.

## Client (ai_client.py) --- What It Does

Step 1: Load configuration

The client loads the .env file and obtains the Groq API key and model

name. It creates a Groq client.

Step 2: Launch and connect to the MCP server

The client uses StdioServerParameters with the current Python

executable and the server.py path. The MCP SDK launches and connects

to the server process.

Step 3: Discover MCP Tools

The client calls list_tools() and receives the tools exposed by the

server. It converts their names, descriptions and input schemas into the

function/tool format expected by the Groq API.

This is discovery: the client doesn't need to hardcode the server's four

database tools as the only source of tool definitions.

Step 4: Add client-side Resource and Prompt operations to the LLM's choices

This POC also defines client-side function schemas that represent

operations to read the Resources and retrieve Prompts. These are routing

functions available to the LLM through the Groq tool-calling interface;

they are not additional MCP server Tools.

When the LLM selects one of these operations, the client routes it to

the actual MCP method: - Resource selection →

client.read_resource(resource_uri) - Prompt selection →

client.get_prompt(prompt_name, arguments=...)

The actual MCP server still exposes four Tools, two Resources and two

Prompts. The client-side routing functions make Resource and Prompt

access available in this LLM interaction loop.

Step 5: Send the user's question to Groq

The client sends: - System instructions - The user's query - Available

tool/function definitions

The model may respond with a final answer directly, or it may request

one or more operations.

Step 6: Execute selected operations

For each requested operation, the client parses the JSON arguments and

routes it through execute_mcp_operation().

  ---------------------------------------------------------------------------

  Selected operation                  Client action

  ----------------------------------- ---------------------------------------

  add_student                       MCP call_tool()

  get_students                      MCP call_tool()

  search_student                    MCP call_tool()

  count_students                    MCP call_tool()

  read_all_students                 MCP read_resource("students://all")

  read_student_summary              MCP

                                      read_resource("students://summary")

  get_student_summary_prompt        MCP

                                      get_prompt("student_summary", ...)

  get_student_report_prompt         MCP get_prompt("student_report", ...)

  ---------------------------------------------------------------------------

The result is added to the conversation as a tool result. Groq can then

select another operation or produce the final response. The client

limits the operation loop to avoid an unbounded tool-call cycle.

Step 7: Generate the final response

After receiving the MCP result(s), the LLM generates a user-friendly

response. System instructions require it to rely on actual records and

avoid inventing attendance, participation, performance or other

unsupported details.

9. Complete Flow Examples

Example 1: Find a student

User:

Find student with ID 1

Flow:

1.  User query is sent to Groq.

2.  Groq selects search_student and supplies student_id: 1.

3.  Client calls the MCP Tool search_student.

4.  Server queries SQLite.

5.  Server returns the record.

6.  Client sends the tool result back to Groq.

7.  Groq presents the student details.

Example 2: Overall database summary

User:

Give me the student database summary

Flow:

1.  Groq selects read_student_summary.

2.  Client reads students://summary through MCP.

3.  Server queries SQLite for total and course-wise counts.

4.  The Resource data is returned to Groq.

5.  Groq presents the summary.

Example 3: Course-specific summary

User:

Prepare a summary of Python students

Flow:

1.  Groq selects get_student_summary_prompt with course: Python.

2.  Client retrieves the student_summary prompt through MCP.

3.  Groq selects read_all_students.

4.  Client reads students://all through MCP.

5.  The LLM uses the instructions and records, filters by the requested

    course, and generates a summary.

6.  The response should count only records matching Python.

Example 4: Individual report

User:

Prepare a report for Ruchi

Flow:

1.  Groq selects get_student_report_prompt with student_name: Ruchi.

2.  Client retrieves the student_report prompt.

3.  Groq selects read_all_students.

4.  Client reads students://all.

5.  The LLM finds the matching record and uses only the information

    available.

6.  The LLM generates the report.

10. Why Arguments: {} Appears

An empty dictionary ({}) means that the operation requires no

additional arguments.

Examples:

  read_all_students: needs no input because the Resource URI

    identifies what to read.

  read_student_summary: needs no input because it retrieves the

    complete summary.

  search_student: requires a student_id.

  get_student_summary_prompt: requires a course.

  get_student_report_prompt: requires a student_name.

Arguments: {} is valid and is not an error.

11. MCP Inspector

MCP Inspector is a developer tool used to inspect and test an MCP server

independently from the AI client.

In this project, Inspector was used to verify:

  Server connection and initialization.

  Tools discovery and execution.

  Resources discovery and reading.

  Prompts discovery and retrieval.

  Protocol requests and responses.

Inspector helped confirm that the server exposed the intended

capabilities before/alongside client integration.

## Important MCP Protocol Concepts

  Initialize: Client and server negotiate protocol version and

    capabilities when they connect.

  Tools discovery: Client asks which Tools the server exposes.

  Tool call: Client requests the server to execute a Tool.

  Resources discovery/read: Client discovers and reads Resource

    data.

  Prompts discovery/get: Client discovers prompt templates and

    retrieves them with arguments.

  STDIO: Local communication through the server process's standard

    input/output streams. Server diagnostic logs should not corrupt

    protocol output.

MCP uses JSON-RPC-style messages as part of its protocol communication.

## Testing Checklist

  [x] Server connection through the client

  [x] Tools discovery

  [x] Add student

  [x] Get all students

  [x] Search student by ID

  [x] Count students

  [x] Read students://all

  [x] Read students://summary

  [x] Retrieve student_summary prompt

  [x] Retrieve student_report prompt

  [x] Groq tool calling

  [x] Course summary workflow

  [x] Individual student report workflow

  [x] Overall database summary workflow

The checklist reflects the tests performed in this POC conversation. It

is not a formal production test suite.

## Security and Limitations

This is a learning POC, not a production-ready service.

  Keep the API key in .env and never expose it in code, logs or Git.

  Use .gitignore to exclude .env, the virtual environment and any

    files you don't intend to commit.

  Validate inputs and enforce authorization before allowing sensitive

    database actions in production.

  Consider confirmation for destructive or sensitive operations.

  Add robust exception handling and resource cleanup.

  Limit data exposure; don't return sensitive student data

    unnecessarily.

  The LLM's tool selection is probabilistic and must be validated.

    Instructions alone are not a security boundary.

  SQLite is appropriate for a small demo, but a production system may

    require a more robust database and concurrency strategy.

  Groq/API usage is subject to provider limits and availability.

  The current report and summary workflows use the existing fields;

    they cannot accurately report attendance, performance or activities

    that aren't stored.

## Interview Explanation

"I built a Student Management POC using the Model Context Protocol. I

created an MCP server in Python with SQLite and exposed student

CRUD-style operations as Tools. I also added Resources to read all

students and course-wise summaries, and Prompts for reusable

student-summary and individual-report instructions. I connected the

server to an MCP client, which discovers the available Tools and

integrates them with a Groq LLM using tool calling. The client also

routes LLM-selected Resource and Prompt operations to the corresponding

MCP protocol methods. I tested the server using MCP Inspector and then

verified the end-to-end flow through natural-language queries."

## Quick Revision

  MCP concept        In this POC

  ------------------ -------------------------------------------

  MCP Server         server.py

  MCP Client         SDK client in ai_client.py

  LLM                Groq-served model

  Database           SQLite

  Transport          STDIO

  Tools              Add, list, search, count students

  Resources          All students, database summary

  Prompts            Course summary, student report

  Inspector          MCP server testing

  Tool calling       LLM selects operation; client executes it

  Resource read      Client reads a Resource URI

  Prompt retrieval   Client retrieves reusable instructions

Core takeaway: Tools perform actions, Resources provide data, and

Prompts provide reusable instructions. The LLM decides what it needs;

the MCP client executes the selected operation through the protocol and

returns the result to the LLM.