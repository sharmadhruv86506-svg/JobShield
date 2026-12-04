FROM python:3.14-slim

# Tesseract is needed to read screenshots
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn
COPY . .

# Run the app as a normal user, who can also write the database file in /app
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

CMD gunicorn --bind 0.0.0.0:${PORT:-10000} --workers 1 --threads 4 --timeout 120 app:app