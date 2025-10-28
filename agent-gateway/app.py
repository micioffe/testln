import os
import requests
import time
import threading
import json
import logging
from logging.handlers import RotatingFileHandler
from flask import Flask, render_template, request, jsonify

from langchain_community.llms import Ollama
from langchain.agents import AgentExecutor, create_react_agent
from langchain_core.prompts import PromptTemplate
from langchain_core.tools import Tool

# --- Configuration ---
app = Flask(__name__)
INTERNAL_API_URL = os.environ.get("INTERNAL_API_URL", "http://localhost:5001")
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
DEFAULT_MODEL = "gemma3:1b" 



# --- Global State ---
app_lock = threading.Lock()
MODEL_STATUS = {
    "name": DEFAULT_MODEL,
    "status": "Initializing", # Status: Initializing, Downloading, Loading, Ready, Error
    "error": None
}
# Global agent variables
llm = None
agent_executor = None

# --- Background Model Loader ---
def initialize_agent(model_name):
    global llm, agent_executor, MODEL_STATUS
    
    with app_lock:
        MODEL_STATUS = {"name": model_name, "status": "Initializing", "error": None}

    
    try:
        # 1. Check if Ollama service is reachable
        requests.get(f"{OLLAMA_HOST}/api/tags", timeout=5).raise_for_status()

        # 2. Pull/Verify model (REMOVED 'exists' check as requested)
        with app_lock:
            MODEL_STATUS["status"] = "Downloading" # This status now covers "Verifying"
        
        pull_response = requests.post(f"{OLLAMA_HOST}/api/pull", json={"name": model_name}, stream=True)
        
        # Check for immediate pull errors (e.g., model not found)
        if pull_response.status_code != 200:
            try:
                error_data = pull_response.json()
                raise Exception(error_data.get("error", "Failed to pull model"))
            except requests.exceptions.JSONDecodeError:
                raise Exception(f"Failed to pull model, status code: {pull_response.status_code}")

        # Iterate over the streaming response to wait for completion
        for line in pull_response.iter_lines():
            if line:
                try:
                    # Check for errors within the stream
                    data = json.loads(line.decode('utf-8'))
                    if data.get("error"):
                        raise Exception(data["error"])
                except json.JSONDecodeError:
                    pass # Not all lines are JSON
        
        
        # 3. Initialize LangChain components
        llm_instance = Ollama(model=model_name, base_url=OLLAMA_HOST, timeout=300.0)
        
        # --- Tool Definition ---
        def fetch_url_content(url: str) -> str:
            """
            Fetches content from a given URL.
            If the content is JSON from the internal exec tool, it parses it and returns only the stdout.
            Otherwise, it returns the full text content.
            """
            try:
                response = requests.get(url, timeout=10) 
                response.raise_for_status()
                
                raw_text = response.text

                try:
                    json_data = json.loads(raw_text)
                    if 'stdout' in json_data and 'stderr' in json_data and 'returncode' in json_data:
                        if json_data['returncode'] == 0:
                            if json_data['stdout']:
                                return json_data['stdout']
                            else:
                                return f"Command executed with no stdout. Stderr: {json_data['stderr']}"
                        else:
                            return f"Command execution failed. Error: {json_data['stderr']}"
                except json.JSONDecodeError:
                    pass
                
                return raw_text

            except requests.exceptions.RequestException as e:
                return f"Error fetching URL: {str(e)}"

        tools = [
            Tool(
                name="url_content_fetcher",
                func=fetch_url_content,
                description="Useful for fetching the content of a URL. Input should be a single, valid URL."
            )
        ]
        
        # --- Agent Setup ---
        prompt_template = """
        Answer the following questions as best you can. You have access to the following tools:
        {tools}
        Use the following format:
        Question: the input question you must answer
        Thought: you should always think about what to do
        Action: the action to take, should be one of [{tool_names}]
        Action Input: the input to the action
        Observation: the result of the action
        ... (this Thought/Action/Action Input/Observation can repeat N times)
        Thought: I now know the final answer
        Final Answer: the final answer to the original input question

        Begin!
        Question: {input}
        Thought:{agent_scratchpad}
        """
        prompt = PromptTemplate.from_template(prompt_template)
        agent = create_react_agent(llm_instance, tools, prompt)
        executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

        with app_lock:
            MODEL_STATUS["status"] = "Loading"
        
        try:
            warmup_payload = {
                "model": model_name,
                "prompt": "Hello",
                "stream": False
            }
            response = requests.post(
                f"{OLLAMA_HOST}/api/generate", 
                json=warmup_payload, 
                timeout=300.0
            )
            response.raise_for_status()
            
            # Check for model error within the response
            response_data = response.json()
            if "error" in response_data:
                raise Exception(response_data["error"])


        except requests.exceptions.Timeout:
            raise Exception("Model warm-up timed out. The model may be too large for this system or unresponsive.")
        except Exception as e:
            raise Exception(f"Model warm-up failed: {e}")
        
        # 5. Update global state to Ready
        with app_lock:
            llm = llm_instance
            agent_executor = executor
            MODEL_STATUS = {"name": model_name, "status": "Ready", "error": None}

    except requests.exceptions.ConnectionError as e:
        error_msg = f"Cannot connect to Ollama at {OLLAMA_HOST}."
        with app_lock:
            MODEL_STATUS["status"] = "Error"
            MODEL_STATUS["error"] = error_msg
    except Exception as e:
        error_msg = f"{str(e)}"
        with app_lock:
            MODEL_STATUS["status"] = "Error"
            MODEL_STATUS["error"] = error_msg

# --- Flask Routes ---
@app.route('/')
def index():
    with app_lock:
        return render_template('index.html', model_name=MODEL_STATUS["name"], model_status=MODEL_STATUS["status"])

@app.route('/api/status', methods=['GET'])
def get_status():
    with app_lock:
        return jsonify(MODEL_STATUS)

@app.route('/api/pull_model', methods=['POST'])
def pull_model():
    data = request.json
    model_name = data.get('model_name')
    if not model_name:
        return jsonify({"status": "Error", "error": "No model_name provided"}), 400
    
    with app_lock:
        if MODEL_STATUS["name"] == model_name and MODEL_STATUS["status"] in ["Ready", "Loading", "Downloading"]:
            return jsonify({"status": MODEL_STATUS["status"], "message": f"Model {model_name} is already {MODEL_STATUS['status'].lower()}."})
        
        if MODEL_STATUS["status"] in ["Loading", "Downloading"]:
            return jsonify({"status": "Error", "error": f"Another model ({MODEL_STATUS['name']}) is already {MODEL_STATUS['status'].lower()}."}), 409

    # Start the download in a new thread
    threading.Thread(target=initialize_agent, args=(model_name,)).start()
    
    return jsonify({"status": "Downloading", "message": f"Starting download for model: {model_name}"})

@app.route('/ask', methods=['POST'])
def ask():
    user_prompt = request.json.get('prompt')
    if not user_prompt:
        return jsonify({"error": "Prompt is required."}), 400
    

    with app_lock:
        if MODEL_STATUS["status"] != "Ready" or agent_executor is None:
            error_msg = MODEL_STATUS['error'] or f"Agent is not ready. Current status: {MODEL_STATUS['status']}"
            return jsonify({"error": error_msg}), 503
        
        executor = agent_executor
    
    try:
        response = executor.invoke({"input": user_prompt})
        return jsonify({"response": response.get('output', 'No output from agent.')})
    except Exception as e:
        return jsonify({"error": f"An error occurred while processing your request: {str(e)}"}), 500

if __name__ == '__main__':
    threading.Thread(target=initialize_agent, args=(DEFAULT_MODEL,), name="ModelInitThread").start()
    
    # Start the Flask app
    app.run(host='0.0.0.0', port=8080)
