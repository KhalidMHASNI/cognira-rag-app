FROM python:3.12-slim

WORKDIR /app

# language files for scanned pages, PyMuPDF brings the Tesseract engine itself
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential tesseract-ocr-eng tesseract-ocr-fra tesseract-ocr-ara \
    && rm -rf /var/lib/apt/lists/*
ENV TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata

RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

# dependencies only, so code changes keep this layer cached; the app runs from /app
COPY pyproject.toml .
RUN mkdir app && pip install --no-cache-dir .

# uploaded files are parsed here, so not as root
RUN useradd --create-home cognira && mkdir -p /models /app/uploads \
    && chown cognira /models /app/uploads
USER cognira

# the reranker (RERANK_MODEL), so the first question does not wait for a download
ENV HF_HOME=/models
RUN python -c "from sentence_transformers import CrossEncoder; CrossEncoder('cross-encoder/mmarco-mMiniLMv2-L12-H384-v1')"

COPY . .

EXPOSE 8000

# one process: interrupted documents are resumed at startup, a second one would repeat them
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
