# XiaoZhi Voice Assistant
FROM nvidia/cuda:12.1.0-devel-ubuntu22.04

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    DEBIAN_FRONTEND=noninteractive \
    # Ensure the virtualenv is the priority in the PATH
    PATH="/opt/venv/bin:$PATH"

# Install Python 3.11 and system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    software-properties-common \
    && add-apt-repository ppa:deadsnakes/ppa \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
    python3.11 \
    python3.11-venv \
    python3.11-dev \
    # We still need pip to bootstrap the venv
    python3-pip \
    ffmpeg \
    libsndfile1 \
    libopus0 \
    libopus-dev \
    curl \
    git \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Set app directory
WORKDIR /app

# 1. Create the virtual environment FIRST
RUN python3.11 -m venv /opt/venv

# 2. Upgrade pip INSIDE the virtual environment
# Using 'pip' now works because /opt/venv/bin is first in PATH
RUN pip install --upgrade pip setuptools wheel

# 3. Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create data directory
RUN mkdir -p /app/data

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# 4. Run the application
# Use "python" instead of "python3.11" to guarantee the venv version is used
CMD ["python", "main.py"]
