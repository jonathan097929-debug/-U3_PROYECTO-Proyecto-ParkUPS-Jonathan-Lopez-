import socket
import threading
import time
import random
import argparse
import string
import sys, os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from comun.protocolo import enviar_tcp, recibir_tcp, enviar_udp

def generar_placa():
    letras = ''.join(random.choices(string.ascii_uppercase, k=3))
    numeros = ''.join(random.choices(string.digits, k=4))
    return f"{letras}-{numeros}"

def hilo_latidos(host, port_udp, garita_id):
    """Envía latidos cada 2 segundos por UDP."""
    udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    while True:
        msg = {"tipo": "LATIDO", "garita": garita_id}
        enviar_udp(udp_sock, msg, (host, port_udp))
        time.sleep(2)

def conectar_tcp(host, port):
    """Intenta conectarse con reintentos (3 intentos)."""
    for intento in range(1, 4):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.connect((host, port))
            print(f"[TCP] Conectado al servidor en {host}:{port}")
            return sock
        except ConnectionRefusedError:
            print(f"[TCP] Servidor no disponible. Reintento {intento}/3 en {intento*2}s...")
            time.sleep(intento * 2)
    print("[TCP] No se pudo conectar al servidor. Saliendo.")
    sys.exit(1)

if __name__ == "__main__":
    import os
    # Leemos del entorno, con valores por defecto para pruebas locales
    HOST = os.getenv("CENTRAL_HOST", "localhost")
    PORT_TCP = int(os.getenv("CENTRAL_TCP_PORT", 8080))
    PORT_UDP = int(os.getenv("CENTRAL_UDP_PORT", 8081))
    
    # Para el ID de la garita, si no viene por entorno, generamos uno aleatorio
    # (Esto es CLAVE para el escalado en Docker)
    GARITA_ID = os.getenv("GARITA_ID", f"G-{random.randint(100, 999)}")
    ZONA = os.getenv("GARITA_ZONA", "A")
    TASA = int(os.getenv("GARITA_TASA", 10))

    print(f"Iniciando Garita {GARITA_ID} en Zona {ZONA}")

    # Iniciar latidos en segundo plano
    threading.Thread(target=hilo_latidos, args=(HOST, PORT_UDP, GARITA_ID), daemon=True).start()

    # Conexión TCP
    tcp_sock = conectar_tcp(HOST, PORT_TCP)
    
    # Estado local para coherencia
    carros_dentro = 0 
    intervalo = 60.0 / TASA

    try:
        while True: 
            time.sleep(intervalo)
            
            if carros_dentro == 0:
                mov = "ENTRADA"
            elif carros_dentro >= 5:
                mov = "SALIDA"
            else:
                mov = random.choice(["ENTRADA", "SALIDA"])

            placa = generar_placa()
            msg = {
                "tipo": "EVENTO",
                "garita": GARITA_ID,
                "zona": ZONA,
                "mov": mov,
                "placa": placa,
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S")
            }
            
            try:
                enviar_tcp(tcp_sock, msg)
                respuesta = recibir_tcp(tcp_sock)
                
                if respuesta is None:
                    raise ConnectionResetError("Servidor desconectado")

                if respuesta["tipo"] == "ACK":
                    if mov == "ENTRADA": carros_dentro += 1
                    else: carros_dentro -= 1
                    print(f"[{GARITA_ID}] {mov} {placa} -> ACEPTADO")
                elif respuesta["tipo"] == "NACK":
                    print(f"[{GARITA_ID}] {mov} {placa} -> RECHAZADO: {respuesta['motivo']}")
                    
            except (ConnectionResetError, BrokenPipeError, OSError):
                print("\n[TCP] Servidor caído o desconectado. Iniciando reintentos...")
                try:
                    tcp_sock.close()
                except:
                    pass
                tcp_sock = conectar_tcp(HOST, PORT_TCP)

    except KeyboardInterrupt:
        print("\nCerrando garita...")
        if tcp_sock:
            tcp_sock.close()




        