FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY tandoor_api.py server.py ./

# Expose MCP HTTP port
EXPOSE 8000

# Run with uvicorn for production
CMD ["python", "server.py"]
