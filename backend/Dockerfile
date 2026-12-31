FROM python:3.12.8-slim
WORKDIR /app
COPY backend/pyproject.toml ./pyproject.toml
RUN pip install --no-cache-dir '.[dev]'
COPY backend/app ./app
COPY backend/tests ./tests
COPY knowledge ./knowledge
COPY frontend/src/app/api.ts ./frontend/src/app/api.ts
ENV PYTHONPATH=/app
EXPOSE 8000
