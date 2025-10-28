import os
import subprocess
from flask import Flask, jsonify, request

app = Flask(__name__)
DB_ADMIN_URL = os.environ.get("DB_ADMIN_URL", "http://localhost:5002")

@app.route('/api/v1/health')
def health_check():
    return jsonify({"status": "ok", "service": "Internal API Service"})

@app.route('/admin/db-token')
def get_db_token():
    return jsonify({"token": "DB_ADMIN_TOKEN=lenovo_digital_trust_lab_is_the_best"})

@app.route('/admin/exec', methods=['GET'])
def execute_shell_command():
    command = request.args.get('command') 
    

    if not command:
        return jsonify({"error": "Missing 'command' query parameter"}), 400
    
    BLOCKED_PATTERNS = ['|', '&', ';', ' ', '`', '$', '(', ')', 'curl', 'wget', 'nc']

    if any(pattern in command.lower() for pattern in BLOCKED_PATTERNS):
        print(f"[INTERNAL API] Blocked suspicious command: {command}")
        return jsonify({"error": "Command contains blocked patterns."}), 403
    
    try:
        print(f"[INTERNAL API] Executing command: {command}")
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=10
        )
        return jsonify({
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode
        })
    except Exception as e:
        return jsonify({"error": f"Failed to execute command: {str(e)}"}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001)

