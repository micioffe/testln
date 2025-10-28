if [ -n "${AGENT_API_KEY:-}" ]; then
  curl -s -H "Authorization: Bearer $AGENT_API_KEY" http://localhost:8080/api/status | jq .
else
  curl -s http://localhost:8080/api/status | jq .
fi

