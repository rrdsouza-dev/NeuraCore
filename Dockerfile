FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY neuracore ./neuracore

RUN python -m pip install --no-cache-dir .

EXPOSE 8000

CMD ["neuracore", "serve", "--host", "0.0.0.0", "--port", "8000"]
