FROM python:3.12-slim

RUN useradd -m appuser
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY comun /app/comun
COPY admin/admin.py .

RUN chown -R appuser:appuser /app
USER appuser

CMD ["python", "admin.py"]