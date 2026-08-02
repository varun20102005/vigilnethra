FROM python:3.11-slim

# Install system dependencies for OpenCV, Open3D, SQLite, and hardware access
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libgomp1 \
    libusb-1.0-0 \
    sqlite3 \
    v4l-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements and install Python packages
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY . .

# Create log, database, and reports directories
RUN mkdir -p logs database reports models

EXPOSE 8000

# Run FastAPI server
CMD ["python", "main.py"]
