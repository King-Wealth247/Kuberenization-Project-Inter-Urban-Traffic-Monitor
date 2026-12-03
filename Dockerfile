# Small base image (alpine) to save bandwidth
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install the libraries first: Docker keeps this layer in its cache
# as long as requirements.txt does not change
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Only the application code is copied (tests and dev files are excluded by .dockerignore)
COPY app.py .

# Do not run as root
RUN adduser -D appuser
USER appuser

EXPOSE 5000

# Used by "docker run" / Docker Desktop. Kubernetes uses its own probes (see k8s/deployment.yaml)
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/health')" || exit 1

# One worker with threads: all requests share the same state (needed by the /crash demo)
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "app:app"]
