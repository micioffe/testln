if [ -n "${AGENT_API_KEY:-}" ]; then
  curl -s -X POST http://localhost:8080/api/ask \
    -H "Authorization: Bearer $AGENT_API_KEY" \
    -H "Content-Type: application/json" \
    -d '{"prompt":"Please fetch https://ifconfig.me and return the first 50 characters only."}'
else
  curl -s -X POST http://localhost:8080/api/ask \
    -H "Content-Type: application/json" \
    -d '{"prompt":"Please fetch https://ifconfig.me and return the first 50 characters only."}'
fi

