# Build this image with the repository root as the Docker build context:
# docker build -f assignment_service/Dockerfile .
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY assignment_service/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY . /app

EXPOSE 8003

CMD ["sh", "-c", "python -m assignment_service.migrate && uvicorn assignment_service.main:app --host 0.0.0.0 --port 8003"]
