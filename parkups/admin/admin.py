import socket
import sys, os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from comun.protocolo import enviar_tcp, recibir_tcp

if __name__ == "__main__":
    import os
    HOST = os.getenv("CENTRAL_HOST", "localhost")
    PORT = int(os.getenv("CENTRAL_TCP_PORT", 8080))
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect((HOST, PORT))
        print(f"Conectado al Servidor Central en {HOST}:{PORT}")
        print("Comandos: CONSULTAR [zona], CAPACIDAD zona n, BLOQUEAR zona, DESBLOQUEAR zona, HISTORIAL n\n")
        
        while True:
            comando = input("Admin> ").strip().upper().split()
            if not comando: continue
            
            cmd = comando[0]
            args = comando[1:]
            
            msg = {"tipo": "ADMIN_CMD", "cmd": cmd, "args": args}
            enviar_tcp(sock, msg)
            
            respuesta = recibir_tcp(sock)
            print(f"Servidor: {respuesta}\n")
            
    except ConnectionRefusedError:
        print("Error: Servidor no disponible.")
    except KeyboardInterrupt:
        print("\nCerrando admin...")
        sock.close()