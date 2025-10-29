# Multi-stage Dockerfile for Async Geo Prober API
# Optimized for production deployment with security best practices

# Stage 1: Builder stage
FROM python:3.11-slim as builder

# Set working directory
WORKDIR /build

# Install system dependencies required for building Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libffi-dev \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file
COPY requirements.txt .

# Create virtual environment and install dependencies
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir -r requirements.txt


# Stage 2: Runtime stage
FROM python:3.11-slim

# Metadata labels following OCI standards
LABEL maintainer="Netflix Network Engineering <network-team@netflix.com>"
LABEL description="Asynchronous network probing service with geolocation inference"
LABEL version="1.0.0"
LABEL org.opencontainers.image.source="https://github.com/netflix/async-geo-prober"
LABEL org.opencontainers.image.vendor="Netflix Open Connect"

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PATH="/opt/venv/bin:$PATH"

# Create non-root user for security
# Running as non-root is a security best practice
RUN groupadd -r appuser && \
    useradd -r -g appuser -u 1000 -m -s /bin/bash appuser

# Set working directory
WORKDIR /app

# Install runtime system dependencies
# iputils-ping: Required for ICMP probes
# ca-certificates: For SSL/TLS verification
RUN apt-get update && apt-get install -y --no-install-recommends \
    iputils-ping \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy virtual environment from builder stage
COPY --from=builder /opt/venv /opt/venv

# Copy application code
COPY --chown=appuser:appuser src/ /app/src/
COPY --chown=appuser:appuser config/ /app/config/
COPY --chown=appuser:appuser data/ /app/data/

# Create necessary directories with proper permissions
RUN mkdir -p /app/results /app/logs && \
    chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Expose API port
EXPOSE 8000

# Health check
# Ensures container orchestration systems can monitor application health
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Set working directory to src for module imports
WORKDIR /app/src

# Default command to run the API server
# Uses uvicorn with production settings
CMD ["uvicorn", "api:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "4", \
     "--log-level", "info", \
     "--access-log", \
     "--no-use-colors"]

# Alternative commands for different use cases:
# 
# Run single probe:
# CMD ["python", "prober.py"]
#
# Run data processing:
# CMD ["python", "process_data.py"]
#
# Run with Gunicorn (for production):
# CMD ["gunicorn", "api:app", "-w", "4", "-k", "uvicorn.workers.UvicornWorker", "-b", "0.0.0.0:8000"]
