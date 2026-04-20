FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY model_behavior.py .
COPY rag_engine.py .
COPY kb ./kb
COPY models ./models

EXPOSE 3005
CMD ["python", "app.py"]
