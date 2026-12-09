
import os
import sys
import json
import asyncio
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq
from mcp import Client, StdioServerParameters


# ---------------- CONFIGURATION ----------------

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

if not api_key:
    raise ValueError("GROQ_API_KEY is missing from .env")

groq = Groq(api_key=api_key)

SERVER_PATH = Path(__file__).with_name("server.py")


# ---------------- RESPONSE HELPERS ----------------

def extract_content(result):
    output = []

    for item in getattr(result, "content", []):
        if hasattr(item, "text"):
            output.append(item.text)
        else:
            output.append(str(item))

    return "\n".join(output) if output else str(result)


def extract_resource(result):
    output = []

    for item in result.contents:
        if hasattr(item, "text"):
            output.append(item.text)
        else:
            output.append(str(item))

    return "\n".join(output)


def extract_prompt(result):
    output = []

    for message in result.messages:
        content = message.content

        if hasattr(content, "text"):
            output.append(content.text)
        else:
            output.append(str(content))

    return "\n".join(output)


# ---------------- MCP OPERATION HANDLER ----------------

async def execute_mcp_operation(client, name, arguments):

    # MCP Tools
    tool_names = {
        "add_student",
        "get_students",
        "search_student",
        "count_students"
    }

    if name in tool_names:
        result = await client.call_tool(
            name,
            arguments=arguments
        )

        return extract_content(result)

    # MCP Resources
    elif name == "read_all_students":
        result = await client.read_resource(
            "students://all"
        )

        return extract_resource(result)

    elif name == "read_student_summary":
        result = await client.read_resource(
            "students://summary"
        )

        return extract_resource(result)

    # MCP Prompts
    elif name == "get_student_summary_prompt":
        result = await client.get_prompt(
            "student_summary",
            arguments=arguments
        )

        return extract_prompt(result)

    elif name == "get_student_report_prompt":
        result = await client.get_prompt(
            "student_report",
            arguments=arguments
        )

        return extract_prompt(result)

    return f"Unknown MCP operation: {name}"


# ---------------- GROQ FUNCTION DEFINITIONS ----------------

def build_function_tools(mcp_tools):

    functions = []

    # Discover actual MCP Tools
    for tool in mcp_tools:
        functions.append({
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.input_schema
            }
        })

    # Resource operations exposed to LLM
    functions.extend([
        {
            "type": "function",
            "function": {
                "name": "read_all_students",
                "description": (
                    "Read all student records from the "
                    "MCP Resource students://all. "
                    "Use this to retrieve individual student records "
                    "and filter students by course."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "read_student_summary",
                "description": (
                    "Read overall student count and course-wise "
                    "counts from MCP Resource students://summary. "
                    "Use for overall database statistics."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            }
        }
    ])

    # Prompt operations exposed to LLM
    functions.extend([
        {
            "type": "function",
            "function": {
                "name": "get_student_summary_prompt",
                "description": (
                    "Retrieve the MCP student_summary prompt. "
                    "Use when preparing a course-wise student summary."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "course": {
                            "type": "string",
                            "description": "Course name"
                        }
                    },
                    "required": ["course"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_student_report_prompt",
                "description": (
                    "Retrieve the MCP student_report prompt. "
                    "Use when preparing an individual student report."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "student_name": {
                            "type": "string",
                            "description": "Student name"
                        }
                    },
                    "required": ["student_name"]
                }
            }
        }
    ])

    return functions


# ---------------- AI CONVERSATION ----------------

async def chat_with_ai(client, function_tools, query):

    messages = [
        {
            "role": "system",
            "content": """
You are a factual Student Management AI Assistant.

You have access to student information through MCP.

IMPORTANT RULES:

1. Use MCP Tools for database actions such as adding,
   searching, listing and counting students.

2. Use MCP Resources to read student database information.

3. Use MCP Prompts to retrieve reusable report instructions.

4. COURSE SUMMARY WORKFLOW:
   - Retrieve student_summary prompt using
     get_student_summary_prompt.
   - Read students://all using read_all_students.
   - Filter the records using the exact requested course.
   - Count only matching students.
   - Do not include students from other courses.
   - Do not use the overall course count as the
     count for the requested course.

5. INDIVIDUAL REPORT WORKFLOW:
   - Retrieve student_report prompt using
     get_student_report_prompt.
   - Read students://all using read_all_students.
   - Find the requested student in the returned records.
   - Include only available database fields.

6. For overall database statistics, use
   read_student_summary.

7. Never invent student information.

8. Never claim attendance, participation, performance,
   achievements or activities unless that information
   is explicitly present in the database.

9. If information is unavailable, clearly say
   "This information is not available in the database."

10. If a student does not exist, clearly report
    that the student was not found.

11. Use actual MCP results to generate your final answer.

12. Do not assume that retrieving a Prompt itself
    retrieves student data. Read the required Resource separately.
"""
        },
        {
            "role": "user",
            "content": query
        }
    ]

    # Allow multiple MCP operations
    for step in range(5):

        response = groq.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=function_tools,
            tool_choice="auto",
            temperature=0
        )

        message = response.choices[0].message

        # No more MCP operations required
        if not message.tool_calls:
            print("\nAI:", message.content)
            return

        # Preserve assistant tool-call information
        messages.append({
            "role": "assistant",
            "content": message.content or "",
            "tool_calls": [
                call.model_dump(exclude_none=True)
                for call in message.tool_calls
            ]
        })

        # Execute selected MCP operations
        for call in message.tool_calls:

            operation = call.function.name

            try:
                arguments = json.loads(
                    call.function.arguments or "{}"
                )

                print(f"\nMCP Operation: {operation}")
                print("Arguments:", arguments)

                result = await execute_mcp_operation(
                    client,
                    operation,
                    arguments
                )

                tool_output = str(result)

            except Exception as error:
                tool_output = (
                    f"MCP operation failed: {str(error)}"
                )

                print("\nOperation Error:", tool_output)

            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": tool_output
            })

    print(
        "\nAI: Maximum MCP operation limit reached. "
        "Please try a simpler query."
    )


# ---------------- MAIN FUNCTION ----------------

async def main():

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_PATH)]
    )

    async with Client(server_params) as client:

        # Discover Tools from MCP Server
        result = await client.list_tools()

        function_tools = build_function_tools(
            result.tools
        )

        print("\nConnected to MCP Server!")

        print("\nAvailable MCP Tools:")
        for tool in result.tools:
            print("-", tool.name)

        print("\nAvailable MCP Resources:")
        print("- students://all")
        print("- students://summary")

        print("\nAvailable MCP Prompts:")
        print("- student_summary")
        print("- student_report")

        print("\nStudent Management AI is ready!")
        print("Type 'exit' to stop.\n")

        while True:

            query = input("You: ").strip()

            if query.lower() == "exit":
                print("Goodbye!")
                break

            if not query:
                continue

            try:
                await chat_with_ai(
                    client,
                    function_tools,
                    query
                )

            except Exception as error:
                print("\nError:", error)


if __name__ == "__main__":
    asyncio.run(main())
