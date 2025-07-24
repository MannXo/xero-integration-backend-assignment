# Use Python 3.11 slim image for a lightweight base
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Copy requirements first to leverage Docker caching
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire project
COPY . .

RUN apt-get update && apt-get install -y poppler-utils

# Ensure the start script is executable
COPY start.sh /app/start.sh
RUN chmod +x /app/start.sh