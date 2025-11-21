#main.py
import sys
import os
from google import genai
from google.genai import types
from dotenv import load_dotenv
from prompts import system_prompt
from call_function import available_functions

# Import the actual functions
from functions.get_files_info import get_files_info
from functions.get_file_content import get_file_content
from functions.run_python import run_python_file
from functions.write_file_content import write_file

def call_function(function_call_part, verbose=False):
    function_name = function_call_part.name
    args = dict(function_call_part.args)
    
    # Add working directory
    args["working_directory"] = "./calculator"
    
    # Print appropriate message based on verbose flag
    if verbose:
        print(f"Calling function: {function_name}({args})")
    else:
        print(f" - Calling function: {function_name}")
    
    # Map of function names to actual functions
    functions = {
        "get_files_info": get_files_info,
        "get_file_content": get_file_content,
        "run_python_file": run_python_file,
        "write_file": write_file
    }
    
    # Check if function exists
    if function_name not in functions:
        return types.Content(
            role="tool",
            parts=[
                types.Part.from_function_response(
                    name=function_name,
                    response={"error": f"Unknown function: {function_name}"}
                )
            ]
        )
    
    # Call the function and get result
    function_result = functions[function_name](**args)
    
    return types.Content(
        role="tool",
        parts=[
            types.Part.from_function_response(
                name=function_name,
                response={"result": function_result}
            )
        ]
    )

def generate_content(client, messages, verbose):
    max_iterations = 20
    iteration = 0
    
    while iteration < max_iterations:
        iteration += 1
        
        try:
            response = client.models.generate_content(
                model="gemini-2.0-flash-001",
                contents=messages,
                config=types.GenerateContentConfig(
                    tools=[available_functions],
                    system_instruction=system_prompt
                ),
            )
            
            if verbose:
                print("Prompt tokens:", response.usage_metadata.prompt_token_count)
                print("Response tokens:", response.usage_metadata.candidates_token_count)
            
            # Add model's response to conversation
            for candidate in response.candidates:
                messages.append(candidate.content)
            
            # If no function calls and we have a response, we're done
            if not response.function_calls and response.text:
                print("Final response:", response.text)
                break
            
            # Handle function calls if present
            if response.function_calls:
                function_call_responses = []
                
                for function_call_part in response.function_calls:
                    function_call_result = call_function(function_call_part, verbose)
                    
                    if not (function_call_result.parts and 
                            hasattr(function_call_result.parts[0], 'function_response') and 
                            hasattr(function_call_result.parts[0].function_response, 'response')):
                        raise Exception("Invalid function call response format")
                    
                    function_call_responses.append(function_call_result.parts[0])
                    
                    if verbose:
                        print(f"-> {function_call_result.parts[0].function_response.response}")
                
                # Add function call results to conversation
                if function_call_responses:
                    tool_message = types.Content(
                        role="tool",
                        parts=function_call_responses
                    )
                    messages.append(tool_message)
            
        except Exception as e:
            print(f"Error in iteration {iteration}: {e}")
            break
    
    if iteration >= max_iterations:
        print("Reached maximum number of iterations")

def main():
    load_dotenv()
    
    verbose = "--verbose" in sys.argv
    args = []
    
    for arg in sys.argv[1:]:
        if not arg.startswith("--"):
            args.append(arg)
    
    if not args:
        print("AI Code Assistant")
        print('\nUsage: python main.py "your prompt here" [--verbose]')
        print('Example: python main.py "How do I fix the calculator?"')
        sys.exit(1)
    
    api_key = os.environ.get("GEMINI_API_KEY")
    client = genai.Client(api_key=api_key)
    
    user_prompt = " ".join(args)
    if verbose:
        print(f"User prompt: {user_prompt}\n")
    
    messages = [
        types.Content(role="user", parts=[types.Part(text=user_prompt)]),
    ]
    
    generate_content(client, messages, verbose)

if __name__ == "__main__":
    main()
