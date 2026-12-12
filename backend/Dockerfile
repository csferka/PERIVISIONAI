FROM python:3.13-slim

# PYTHONPATH makes the source tree importable from every entry point (uvicorn, rq, alembic),
# not only from ones that add the working directory to sys.path themselves.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app

WORKDIR /app

# Tesseract for printed-document OCR (runs locally; lab slips never leave the server).
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr tesseract-ocr-rus tesseract-ocr-uzb fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Dependencies only (cached layer): install against a stub package, then uninstall the stub
# so site-packages holds no empty `app` package that would shadow the real source.
COPY pyproject.toml ./
RUN mkdir app && touch app/__init__.py && pip install . \
    && pip uninstall -y perinatal-backend && rm -rf app build *.egg-info

COPY alembic.ini ./
COPY app ./app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
