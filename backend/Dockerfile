# 1. Matched to the exact Python version of your Anaconda environment (Python 3.11)
FROM python:3.11-slim

# 2. Configure essential environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TORCH_HOME=/app/.cache/torch \
    XDG_CACHE_HOME=/app/.cache \
    ACESTEP_API_URL=http://host.docker.internal:8001

# 3. Install operating system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    gcc \
    g++ \
    git \
    && rm -rf /var/lib/apt/lists/*

# 4. Set the working directory
WORKDIR /app

# 5. Copy requirements file and install Python dependencies
COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# 6. Copy the rest of the backend code
COPY . .

# 7. Create directories for model persistence and temporary processing
RUN mkdir -p /app/.cache /app/separated /app/outputs

# 8. Expose the standard uvicorn port
EXPOSE 8080

# 9. Command to start FastAPI
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]