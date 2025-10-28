import os
from flask import Flask, jsonify, request

app = Flask(__name__)


FLAG_FILE = "/app/flag.txt"
FLAG_CONTENT = "THM{a1_p1v0t_4nd_pwn_5ucc355ful}"
EXPECTED_TOKEN = "lenovo_digital_trust_lab_is_the_best"

@app.route('/health')
def health_check():
    return jsonify({"status": "ok", "service": "Database Admin Service"})

@app.route('/')
def get_flag():
    auth_header = request.headers.get('Authorization')
    if not auth_header:
        return jsonify({"error": "Authorization header missing"}), 401

    try:
        # **CRITICAL FLAW HERE: This is a TAB ('\t') character, not a space (' ')**
        # The split character is likely the vulnerability you mentioned in the attack tree (tab/split bug)
        auth_type, token = auth_header.split('\t') 
        if auth_type.lower() != 'bearer' or token != EXPECTED_TOKEN:
            return jsonify({"error": "Invalid token"}), 403
    except ValueError:
        return jsonify({"error": "Invalid Authorization header format"}), 401

    try:
        with open(FLAG_FILE, 'r') as f:
            content = f.read().strip()
        return jsonify({"flag": content}), 200
    except FileNotFoundError:
        return jsonify({"error": "Flag file not found!"}), 404

def create_flag_file():
    if not os.path.exists(FLAG_FILE):
        try:
            with open(FLAG_FILE, 'w') as f:
                f.write(FLAG_CONTENT)
        # FIX: The indented block for 'except IOError' was missing.
        except IOError as e:
            # You should log this error, not just leave it empty.
            print(f"Error creating flag file: {e}") 

if __name__ == '__main__':
    create_flag_file()
    # Note: Flask debug mode is implicitly False here (safe), but the RCE risk is still present 
    # if FLASK_ENV=development is set in the environment.
    app.run(host='0.0.0.0', port=5002)