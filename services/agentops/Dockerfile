FROM python:3.12-slim AS build
WORKDIR /install
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TRACE_DIR=/data/traces
RUN useradd --create-home --uid 10004 app && mkdir -p /data/traces && chown -R app:app /data
WORKDIR /app
COPY --from=build /install /usr/local
COPY src/ ./src/
USER 10004
EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
