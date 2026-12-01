FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 app
WORKDIR /app
RUN pip install --no-cache-dir httpx==0.28.1
COPY eval/verdict/evaluate.py ./evaluate.py
COPY eval/verdict/compare.py ./compare.py
USER 10001
ENTRYPOINT ["python", "/app/evaluate.py"]
