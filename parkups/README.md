# ParkUPS - Sistemas Distribuidos (Entregable 3)

Sistema distribuido de gestión de estacionamientos desplegado mediante contenedores Docker.

## Requisitos Previos
* Docker y Docker Compose instalados.
* Git.

## Instrucciones de Ejecución

1. Clonar el repositorio.
2. Copiar el archivo de variables de entorno de ejemplo y renombrarlo:
   cp .env.example .env
   (Nota: Puedes editar el archivo .env si deseas cambiar los puertos o credenciales).
3. Construir y levantar los servicios:
   docker compose up -d --build
4. Para usar el cliente de administración (bajo demanda):
   docker compose run --rm admin
5. Para escalar las garitas (ej. 3 réplicas):
   docker compose up -d --scale garita=3

## Arquitectura
* **central:** Servidor TCP/UDP.
* **db:** Base de datos PostgreSQL (con volumen persistente).
* **garita:** Simulador de sensores (escalable).
* **panel:** Cliente de visualización UDP.
* **admin:** Cliente de administración TCP (perfil bajo demanda).
