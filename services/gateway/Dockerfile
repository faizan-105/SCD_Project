FROM python:3.12-slim AS build
WORKDIR /install
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 GATEWAY_DB=/data/gateway.sqlite3
RUN useradd --create-home --uid 10009 app && mkdir -p /data && chown app:app /data
WORKDIR /app
COPY --from=build /install /usr/local
COPY src/ ./src/
COPY ui/ ./ui/
USER 10009
EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
