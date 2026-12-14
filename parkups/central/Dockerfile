FROM python:3.12-slim

RUN useradd -m appuser
WORKDIR /app

# Al usar context: . en el compose, la ruta es desde la raíz
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiamos la carpeta comun entera
COPY comun /app/comun

# Copiamos el archivo específico desde su carpeta
COPY central/server.py .

RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 8080/tcp
EXPOSE 8081/udp

CMD ["python", "server.py"]