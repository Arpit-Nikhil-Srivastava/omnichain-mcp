# Runs the server over Streamable HTTP at http://localhost:8000/mcp
#   docker build -t omnichain-mcp .
#   docker run -p 8000:8000 omnichain-mcp
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OMNICHAIN_HOME=/app

WORKDIR /app
COPY pyproject.toml README.md LICENSE THIRD_PARTY_NOTICES.md ./
COPY src ./src
RUN pip install --no-cache-dir .

# Bake demo data and a trained model into the image
RUN omnichain-seed && omnichain-train

EXPOSE 8000
CMD ["omnichain-mcp", "--transport", "streamable-http", "--host", "0.0.0.0", "--port", "8000"]
