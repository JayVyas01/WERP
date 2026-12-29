FROM python:3.12-slim

WORKDIR /app
COPY shared shared
COPY services/backend services/backend
RUN pip install --no-cache-dir ./services/backend

EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
