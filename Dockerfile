FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=5000 \
    OPEN_BROWSER_LINKS=false

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir Flask==3.0.3 gunicorn==23.0.0 python-dotenv==1.0.1 google-genai requests psutil

COPY . .

EXPOSE 5000

CMD ["python", "-m", "utils.docker_boot"]
