FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY database ./database
COPY auth_service ./auth_service
COPY organization_service ./organization_service
CMD ["uvicorn", "organization_service.main:app", "--host", "0.0.0.0", "--port", "8004"]
