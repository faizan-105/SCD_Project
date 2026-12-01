FROM python:3.12-slim AS build
WORKDIR /install
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10005 app
WORKDIR /app
COPY --from=build /install /usr/local
COPY ingest_public.py ./ingest_public.py
USER 10005
CMD ["python", "ingest_public.py", "--max-items", "100"]
