FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install only what's needed at runtime (no dev deps).
COPY pyproject.toml README.md ./
COPY arthamcp ./arthamcp
RUN pip install .

# Railway / Cloud Run inject PORT; we bind 0.0.0.0 in http_main.
ENV HOST=0.0.0.0
EXPOSE 8000

CMD ["arthamcp-http"]
