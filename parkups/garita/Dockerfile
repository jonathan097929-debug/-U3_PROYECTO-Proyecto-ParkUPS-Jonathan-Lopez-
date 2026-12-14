FROM python:3.12-slim

RUN useradd -m appuser
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY comun /app/comun
COPY garita/garita.py .

RUN chown -R appuser:appuser /app
USER appuser

CMD ["python", "garita.py"]