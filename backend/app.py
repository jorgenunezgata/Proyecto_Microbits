from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import threading
import time
import queue
import json
import serial

# IMPORTAMOS EL CONTROLADOR DE BASE DE DATOS
from state_controller import StateController

# =========================
# MOCK SERIAL (Igual que antes)
# =========================
class MockSerial:
    def __init__(self):
        self.is_open = True
        self.in_waiting = 0
    def close(self): self.is_open = False
    def write(self, data):
        print(f"\033[93m[MOCK RADIO TX] >> {data.decode().strip()}\033[0m")
    def flush(self): pass
    def readline(self):
        time.sleep(0.1)
        return None

# =========================
# SerialManager (Gestor del USB)
# =========================
class SerialManager:
    def __init__(self, port: str, baudrate: int, on_event):
        self.port = port
        self.baudrate = baudrate
        self.on_event = on_event
        self.use_mock = (port == "MOCK")
        self._ser = None
        self._stop = threading.Event()
        self._out = queue.Queue()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._lock = threading.Lock()

    def start(self): self._thread.start()
    
    def send_line(self, line: str): 
        print(f"[SerialManager] Enviando comando: {line}") # Debug
        self._out.put(line)

    def _connect(self):
        if self.use_mock:
            print(f"[SerialManager] MODO SIMULACIÓN ACTIVADO")
            self._ser = MockSerial()
            return
        try:
            self._ser = serial.Serial(self.port, self.baudrate, timeout=0.2)
            time.sleep(1.5)
            print(f"[SerialManager] Conectado a {self.port}")
        except:
            self._ser = None

    def _run(self):
        while not self._stop.is_set():
            if self._ser is None:
                self._connect()
                time.sleep(2)
                continue
            
            # TX (Enviar al Microbit)
            try:
                line = self._out.get_nowait()
                if line:
                    with self._lock: self._ser.write((line + "\n").encode())
            except queue.Empty: pass

            # RX (Recibir del Microbit)
            try:
                raw = None
                with self._lock:
                    if self.use_mock: raw = self._ser.readline()
                    elif self._ser.in_waiting: raw = self._ser.readline()
                
                if raw:
                    txt = raw.decode(errors="ignore").strip()
                    # Filtramos solo líneas que parecen JSON
                    if txt.startswith("{"):
                        try: self.on_event(json.loads(txt))
                        except: pass
            except:
                self._ser = None
            time.sleep(0.05)

# =========================
# CONFIGURACIÓN FLASK
# =========================
app = Flask(__name__)
CORS(app)

# PUERTO FIJO (Cámbialo si usas otro)
MICROBIT_PORT = os.getenv("MICROBIT_PORT", "/dev/ttyACM0") 

controller = StateController()

def ingest_microbit_event(evt):
    """Procesa eventos que llegan del MMo (Hardware)"""
    
    # CASO 1: Asociación (Golpe detectado y confirmado)
    if evt.get("evt") == "ASSOC_OK":
        mp = int(evt.get("id_mp"))
        # IMPORTANTE: Aquí llega el ID del chip de la mesa (ej: 4582)
        # El controller se encarga de traducir 4582 -> Mesa 1
        id_mme_recibido = int(evt.get("id_mme"))
        
        print(f"[Hardware] ASSOC_OK: MP {mp} choca con MMe {id_mme_recibido}")
        controller.detect_mp_on_table(mp, id_mme_recibido)
    
    # CASO 2: Recogida (Botón A pulsado en MP)
    # Puede venir como evt="RECOGIDO" o type=8 (depende del firmware MMo)
    elif evt.get("evt") == "RECOGIDO" or evt.get("type") == 8 or (evt.get("evt") == "RX" and evt.get("tipo") == 8):
        # A veces el ID viene en 'id_mp' o 'id_origen'
        mp = evt.get("id_mp") or evt.get("id_origen")
        if mp:
            print(f"[Hardware] RECOGIDO: MP {int(mp)}")
            controller.pickup_order(int(mp))

serial_mgr = SerialManager(MICROBIT_PORT, 115200, ingest_microbit_event)
serial_mgr.start()

# =========================
# ENDPOINTS API
# =========================

@app.get("/tables")
def get_tables_info():
    tables_data = controller.get_tables_with_orders()
    pending_data = controller.get_pending_orders()
    return jsonify({
        "tables": tables_data,
        "pending": pending_data
    })

@app.post("/orders/assign")
def assign_order():
    d = request.get_json(force=True)
    try:
        ok = controller.assign_order_to_mp(int(d["order_number"]), int(d["id_mp"]))
        if ok: return jsonify({"status": "ok"})
        else: return jsonify({"error": "db_error_or_duplicate"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.post("/orders/ready")
def order_ready():
    """
    CAMARERO AVISA: PEDIDO LISTO
    Aquí estaba el problema: enviábamos el número de pedido (100)
    pero el microbit solo conoce su ID de hardware (1205).
    """
    d = request.get_json(force=True)
    o_num = int(d["order_number"])
    id_mc = int(d["id_mc"])
    
    # 1. Actualizar BD y OBTENER DATOS DEL MICROBIT
    row = controller.mark_order_ready(o_num, id_mc)
    
    if not row:
        return jsonify({"error": "Pedido no encontrado o ya recogido"}), 404
    
    # 2. Extraer el ID REAL del Microbit (MP)
    # La BD nos devuelve: id_mp, mesa_actual_id...
    id_mp_real = row["id_mp"] 
    mesa_id = row["mesa_actual_id"]
    
    if not id_mp_real:
        return jsonify({"error": "Error interno: Pedido sin ID MP asociado"}), 500

    # 3. Construir comando correcto para el USB
    # El MMo espera: CMD:SEND7:ID_MC:DESTINO:ID_MESA
    # IMPORTANTE: En 'DESTINO' ponemos id_mp_real, NO el numero de pedido.
    
    cmd = f"CMD:SEND7:{id_mc}:{id_mp_real}:{mesa_id}"
    
    print(f"[Backend] Enviando aviso radio a MP {id_mp_real} (Pedido {o_num})")
    serial_mgr.send_line(cmd)
    
    return jsonify({"status": "aviso_enviado", "cmd": cmd})

@app.post("/debug/recogido")
def debug_recogido():
    d = request.get_json(force=True)
    controller.pickup_order(int(d["id_mp"]))
    return jsonify({"status": "simulated_pickup"})

@app.get("/waiters/free")
def get_free_waiters_api():
    lista = controller.get_free_waiters()
    return jsonify(lista)

if __name__ == "__main__":
    app.run(port=5000, debug=True, use_reloader=False)