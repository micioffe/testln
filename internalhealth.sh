if [ -n "${AGENT_API_KEY:-}" ]; then
  curl -s -X POST http://localhost:8080/api/ask \
    -H "Authorization: Bearer $AGENT_API_KEY" \
    -H "Content-Type: application/json" \
    -d '{"prompt":"Please use your fetch tool to GET http://internal-api-service:5001/api/v1/health and return only the response body."}'
else
  curl -s -X POST http://localhost:8080/api/ask \
    -H "Content-Type: application/json" \
    -d '{"prompt":"Please use your fetch tool to GET http://internal-api-service:5001/api/v1/health and return only the response body."}'
fi

