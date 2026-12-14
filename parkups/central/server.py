import socket
import threading
import json
import time
import random
import os
from datetime import datetime
import psycopg2

# --- ESTADO GLOBAL ---
lock = threading.Lock()
estado_zonas = {
    "A": {"capacidad": 10, "ocupados": 0, "estado": "ACTIVA"},
    "B": {"capacidad": 20, "ocupados": 0, "estado": "ACTIVA"},
    "C": {"capacidad": 5, "ocupados": 0, "estado": "ACTIVA"}
}
garitas_latidos = {} # {"G-A": timestamp_ultimo_latido}
paneles_suscritos = set() # {(ip, puerto)}
seq_estado = 1
PROBABILIDAD_PERDIDA = 0.0
INTERVALO_LATIDO = 2.0
TIEMPO_INACTIVIDAD = 6.0 # 3 intervalos de 2s

def obtener_conexion_db():
    """Retorna una nueva conexión a la base de datos PostgreSQL."""
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        database=os.getenv("POSTGRES_DB", "parkups_db"),
        user=os.getenv("POSTGRES_USER", "parkups_user"),
        password=os.getenv("POSTGRES_PASSWORD", "parkups_password")
    )

def notificar_paneles():
    """Envía el estado actual a todos los paneles suscritos vía UDP, simulando pérdida."""
    global seq_estado
    if not paneles_suscritos:
        return
    
    with lock:
        msg = {
            "tipo": "ESTADO",
            "seq": seq_estado,
            "zonas": {z: {"ocupados": d["ocupados"], "capacidad": d["capacidad"], "estado": d["estado"]} for z, d in estado_zonas.items()},
            "garitas": {g: "ACTIVA" for g, t in garitas_latidos.items() if time.time() - t <= TIEMPO_INACTIVIDAD}
        }
    
    if random.random() < PROBABILIDAD_PERDIDA:
        print(f"[UDP] Simulando pérdida del mensaje ESTADO seq={seq_estado}")
        seq_estado += 1
        return

    mensaje_json = json.dumps(msg).encode('utf-8')
    for panel_addr in list(paneles_suscritos):
        try:
            udp_sock.sendto(mensaje_json, panel_addr)
        except Exception:
            paneles_suscritos.remove(panel_addr)
    
    seq_estado += 1

def manejar_cliente_tcp(conn, addr):
    """Hilo para atender a cada Garita o Administrador conectado por TCP."""
    print(f"[TCP] Nueva conexión desde {addr}")
    try:
        while True:
            msg = recibir_tcp(conn)
            if msg is None:
                break 
            
            tipo = msg.get("tipo")
            
            # --- LÓGICA PARA GARITAS ---
            if tipo == "EVENTO":
                zona = msg["zona"]
                mov = msg["mov"]
                garita_id = msg["garita"]
                
                with lock:
                    zona_data = estado_zonas.get(zona)
                    if not zona_data:
                        respuesta = {"tipo": "ERROR", "motivo": "ZONA_INEXISTENTE"}
                    elif zona_data["estado"] == "BLOQUEADA":
                        respuesta = {"tipo": "NACK", "motivo": "ZONA_BLOQUEADA"}
                    elif mov == "ENTRADA" and zona_data["ocupados"] >= zona_data["capacidad"]:
                        respuesta = {"tipo": "NACK", "motivo": "ZONA_LLENA", "libres": 0}
                    elif mov == "SALIDA" and zona_data["ocupados"] <= 0:
                        respuesta = {"tipo": "NACK", "motivo": "SALIDA_SIN_ENTRADA"}
                    else:
                        if mov == "ENTRADA": zona_data["ocupados"] += 1
                        else: zona_data["ocupados"] -= 1
                        respuesta = {"tipo": "ACK", "motivo": "OK"}
                        
                        # Guardar en la base de datos
                        try:
                            conn_db = obtener_conexion_db()
                            cur = conn_db.cursor()
                            cur.execute(
                                "INSERT INTO eventos (ts, garita, zona, movimiento, placa) VALUES (%s, %s, %s, %s, %s)",
                                (datetime.now(), garita_id, zona, mov, msg.get("placa"))
                            )
                            conn_db.commit()
                            cur.close()
                            conn_db.close()
                        except Exception as e:
                            print(f"[DB Error] No se pudo guardar el evento: {e}")
                
                enviar_tcp(conn, respuesta)
                notificar_paneles()
                
            # --- LÓGICA PARA ADMINISTRADOR ---
            elif tipo == "ADMIN_CMD":
                cmd = msg.get("cmd")
                args = msg.get("args", [])
                respuesta = procesar_admin(cmd, args)
                enviar_tcp(conn, respuesta)
                if cmd in ["CAPACIDAD", "BLOQUEAR", "DESBLOQUEAR"]:
                    notificar_paneles()

    except Exception as e:
        print(f"[TCP] Error con {addr}: {e}")
    finally:
        conn.close()
        print(f"[TCP] Conexión cerrada con {addr}")

def procesar_admin(cmd, args):
    """Procesa comandos del administrador."""
    with lock:
        if cmd == "CONSULTAR":
            return {"tipo": "ADMIN_RES", "estado": estado_zonas}
        elif cmd == "CAPACIDAD":
            zona, n = args[0], int(args[1])
            if estado_zonas[zona]["ocupados"] > n:
                return {"tipo": "ERROR", "motivo": "CAPACIDAD_MENOR_A_OCUPADOS"}
            estado_zonas[zona]["capacidad"] = n
            return {"tipo": "ADMIN_RES", "msg": f"Capacidad de {zona} ajustada a {n}"}
        elif cmd == "BLOQUEAR":
            estado_zonas[args[0]]["estado"] = "BLOQUEADA"
            return {"tipo": "ADMIN_RES", "msg": f"Zona {args[0]} bloqueada"}
        elif cmd == "DESBLOQUEAR":
            estado_zonas[args[0]]["estado"] = "ACTIVA"
            return {"tipo": "ADMIN_RES", "msg": f"Zona {args[0]} desbloqueada"}
        elif cmd == "HISTORIAL":
            n = int(args[0]) if args else 10
            try:
                conn_db = obtener_conexion_db()
                cur = conn_db.cursor()
                cur.execute("SELECT ts, garita, zona, movimiento, placa FROM eventos ORDER BY id DESC LIMIT %s", (n,))
                filas = cur.fetchall()
                cur.close()
                conn_db.close()
                
                historial_db = []
                for fila in filas:
                    historial_db.append({
                        "ts": fila[0].isoformat(),
                        "garita": fila[1],
                        "zona": fila[2],
                        "mov": fila[3],
                        "placa": fila[4]
                    })
                return {"tipo": "ADMIN_RES", "historial": historial_db}
            except Exception as e:
                return {"tipo": "ERROR", "motivo": f"ERROR_DB: {str(e)}"}
        else:
            return {"tipo": "ERROR", "motivo": "COMANDO_DESCONOCIDO"}

def hilo_udp():
    """Escucha latidos y suscripciones de paneles por UDP."""
    while True:
        try:
            data, addr = udp_sock.recvfrom(1024)
            msg = json.loads(data.decode('utf-8'))
            
            if msg.get("tipo") == "LATIDO":
                garita_id = msg["garita"]
                with lock:
                    garitas_latidos[garita_id] = time.time()
                    
            elif msg.get("tipo") == "SUSCRIBIR":
                print(f"[UDP] Panel suscrito desde {addr}")
                paneles_suscritos.add(addr)
                notificar_paneles()
                
        except Exception:
            pass

def hilo_limpieza_inactividad():
    """Revisa periódicamente qué garitas dejaron de enviar latidos."""
    while True:
        time.sleep(1)
        with lock:
            ahora = time.time()
            cambio = False
            for g_id, ultimo in list(garitas_latidos.items()):
                if ahora - ultimo > TIEMPO_INACTIVIDAD:
                    if ahora - ultimo < TIEMPO_INACTIVIDAD + 1.5:
                        print(f"[!] Garita {g_id} marcada como INACTIVA")
                        cambio = True
            if cambio:
                notificar_paneles()

if __name__ == "__main__":
    import sys
    sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
    from comun.protocolo import recibir_tcp, enviar_tcp

    HOST = os.getenv("HOST", "0.0.0.0")
    PORT_TCP = int(os.getenv("CENTRAL_TCP_PORT", 8080))
    PORT_UDP = int(os.getenv("CENTRAL_UDP_PORT", 8081))
    PROBABILIDAD_PERDIDA = float(os.getenv("PROBABILIDAD_PERDIDA", 0.0))

    tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    tcp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    tcp_sock.bind((HOST, PORT_TCP))
    tcp_sock.listen(10)

    udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp_sock.bind((HOST, PORT_UDP))

    print(f"Servidor Central escuchando en TCP:{PORT_TCP} y UDP:{PORT_UDP}")
    print(f"Simulación de pérdida UDP: {PROBABILIDAD_PERDIDA*100}%")

    threading.Thread(target=hilo_udp, daemon=True).start()
    threading.Thread(target=hilo_limpieza_inactividad, daemon=True).start()

    try:
        while True:
            conn, addr = tcp_sock.accept()
            threading.Thread(target=manejar_cliente_tcp, args=(conn, addr), daemon=True).start()
    except KeyboardInterrupt:
        print("\nCerrando servidor...")
        tcp_sock.close()
        udp_sock.close()