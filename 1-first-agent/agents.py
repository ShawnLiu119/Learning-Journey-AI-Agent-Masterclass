import asana
from asana.rest import ApiException
from openai import OpenAI
from dotenv import load_dotenv
from datetime import datetime
import json
import os

#test the environment variables are loaded
# Force remove any cached OpenAI API key from environment
if "OPENAI_API_KEY" in os.environ:
    del os.environ["OPENAI_API_KEY"]

# Now load fresh from . env
load_dotenv(override=True)  # Force override any existing values

# Verify it loaded
api_key = os.getenv("OPENAI_API_KEY")
print(f"✅ API Key loaded: {api_key[: 20] if api_key else 'None'}...  {api_key[-20:] if api_key else 'None'}")

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
# test api valid
response = client.models.list()
print("✅ API Key is valid!")
print(f"Available models: {len(response.data)}")



model = os.getenv('OPENAI_MODEL', 'gpt-4o')

configuration = asana.Configuration()
configuration.access_token = os.getenv('ASANA_ACCESS_TOKEN', '')
api_client = asana.ApiClient(configuration)

tasks_api_instance = asana.TasksApi(api_client)

def create_asana_task(task_name, due_on="today"):
    """
    Creates a task in Asana given the name of the task and when it is due

    Example call:

    create_asana_task("Test Task", "2024-06-24")
    Args:
        task_name (str): The name of the task in Asana
        due_on (str): The date the task is due in the format YYYY-MM-DD. If not given, the current day is used
    Returns:
        str: The API response of adding the task to Asana or an error message if the API call threw an error
    """
    if due_on == "today":
        due_on = str(datetime.now().date())

    task_body = {
        "data": {
            "name": task_name,
            "due_on": due_on,
            "projects": [os.getenv("ASANA_PROJECT_ID", "")]
        }
    }

    try:
        api_response = tasks_api_instance.create_task(task_body, {})
        return json.dumps(api_response, indent=2)
    except ApiException as e:
        return f"Exception when calling TasksApi->create_task: {e}"
    
#function for updating task
def update_asana_task(task_name, due_on, notes, color):
    body = {"data": 
        {
            "name": task_name,
            "due_on": due_on,
            "notes": notes,
            
        }
    }

    project_gid = [os.getenv("ASANA_PROJECT_ID", "")]
    try:
        api_response = tasks_api_instance.update_project(body, project_gid, {})
    except ApiException as e:
        print("Exception when calling ProjectsApi->update_project: %s\n" % e)

def get_tools():
    tools = [
        {
            "type": "function",
            "function": {
                "name": "create_asana_task",
                "description": "Creates a task in Asana given the name of the task and when it is due",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "task_name": {
                            "type": "string",
                            "description": "The name of the task in Asana"
                        },
                        "due_on": {
                            "type": "string",
                            "description": "The date the task is due in the format YYYY-MM-DD. If not given, the current day is used"
                        },
                    },
                    "required": ["task_name"]
                },
            },
        }
    ]

    return tools     

def prompt_ai(messages):
    # First, prompt the AI with the latest user message
    completion = client.chat.completions.create(
        model=model,
        messages=messages,
        tools=get_tools()
    )

    response_message = completion.choices[0].message
    tool_calls = response_message.tool_calls

    # Second, see if the AI decided it needs to invoke a tool
    if tool_calls:
        # If the AI decided to invoke a tool, invoke it
        available_functions = {
            "create_asana_task": create_asana_task
        }

        # Add the tool request to the list of messages so the AI knows later it invoked the tool
        messages.append(response_message)

        # Next, for each tool the AI wanted to call, call it and add the tool result to the list of messages
        for tool_call in tool_calls:
            function_name = tool_call.function.name
            function_to_call = available_functions[function_name]
            function_args = json.loads(tool_call.function.arguments)
            function_response = function_to_call(**function_args)

            messages.append({
                "tool_call_id": tool_call.id,
                "role": "tool",
                "name": function_name,
                "content": function_response
            })

        # Call the AI again so it can produce a response with the result of calling the tool(s)
        second_response = client.chat.completions.create(
            model=model,
            messages=messages,
        )

        return second_response.choices[0].message.content

    return response_message.content

def main():

    # each message has 3 roles:
    # -- system: background context for the Agent, mostly define the AI's identity('you are a coach'); tone('profession, casual'), and constraint('do not provide medical advice')
    # -- User: message command from user
    # -- assistant:reply from the AI, forming the conversation flow
    messages = [
        {
            "role": "system",
            "content": f"You are a personal assistant who helps manage tasks in Asana. The current date is: {datetime.now().date()}"
        }
    ]

    while True:
        user_input = input("Chat with AI (q to quit): ").strip()
        #input() pauses your program and waits for the user to type something in the terminal/console
        #The "Chat... (q to quit):" will be display to the user before they type
        #.strip(), remove extra spaces before/after what user types in
        
        if user_input == 'q':
            break  

        messages.append({"role": "user", "content": user_input})
        # systme + user input was feed prompting to the AI
        ai_response = prompt_ai(messages)

        print(ai_response)
        messages.append({"role": "assistant", "content": ai_response})


if __name__ == "__main__":
    main()