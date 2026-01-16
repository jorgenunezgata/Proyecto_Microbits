from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import threading
import time
import queue
import json
import serial

# =========================
# SerialManager: único dueño del COM
# =========================

class SerialManager:
    def __init__(self, port: str, baudrate: int, on_event):
        self.port = port
        self.baudrate = baudrate
        self.on_event = on_event

        self._ser = None
        self._stop = threading.Event()
        self._out = queue.Queue()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._lock = threading.Lock()

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        try:
            if self._ser and self._ser.is_open:
                self._ser.close()
        except:
            pass

    def send_line(self, line: str):
        self._out.put(line)

    def _connect(self):
        self._ser = serial.Serial(self.port, self.baudrate, timeout=0.2, write_timeout=0.2)
        time.sleep(1.5)  # el microbit suele resetear al conectar
        print(f"[SerialManager] Conectado a {self.port} @ {self.baudrate}")

    def _run(self):
        while not self._stop.is_set():
            try:
                if self._ser is None or not self._ser.is_open:
                    self._connect()

                # 1) TX: enviar comandos pendientes
                try:
                    line = self._out.get_nowait()
                except queue.Empty:
                    line = None

                if line:
                    data = (line.strip() + "\n").encode("utf-8")
                    with self._lock:
                        self._ser.write(data)
                        self._ser.flush()
                    print("[SerialManager] TX >", line)

                # 2) RX: leer líneas del microbit
                with self._lock:
                    raw = self._ser.readline()

                if raw:
                    txt = raw.decode("utf-8", errors="ignore").strip()
                    if txt:
                        print("[SerialManager] RX >", txt)
                        if txt.startswith("{"):
                            try:
                                evt = json.loads(txt)
                                self.on_event(evt)
                            except Exception as e:
                                print("[SerialManager] JSON inválido:", e)

            except Exception as e:
                print("[SerialManager] ERROR:", e)
                try:
                    if self._ser:
                        self._ser.close()
                except:
                    pass
                self._ser = None
                time.sleep(1)


# =========================
# Backend Flask
# =========================

app = Flask(__name__)
CORS(app)

# --- Config ---
MICROBIT_PORT = os.getenv("MICROBIT_PORT", "COM4")  # Windows: COM4
MICROBIT_BAUD = int(os.getenv("MICROBIT_BAUD", "115200"))
ID_MC_DEFAULT = int(os.getenv("ID_MC_DEFAULT", "1111"))
CANT_MESAS = int(os.getenv("CANT_MESAS", "10"))

# --- Estado en memoria (por ahora) ---
tables = {}  # table_id -> {table_id, occupied, order_number, id_mp, id_mme}
orders = {}  # order_number -> {order_number, id_mp, status}

def init_state():
    for i in range(1, CANT_MESAS + 1):
        tables[i] = {
            "table_id": i,
            "occupied": False,
            "order_number": None,
            "id_mp": None,
            "id_mme": i,  # por simplicidad: id_mme = nro mesa
        }

init_state()

# =========================
# Helpers de dominio
# =========================

def find_table_by_mp(id_mp: int):
    for t in tables.values():
        if t["id_mp"] == id_mp and t["occupied"]:
            return t
    return None

def apply_detect(id_mp: int, table_id: int):
    """
    Ocupa una mesa con un MP y, si existe, asigna el pedido asociado.
    Es la misma lógica que /detect pero para uso interno.
    """
    if table_id not in tables:
        print(f"[Backend] AUTO-DETECT ignorado: mesa inexistente table_id={table_id}")
        return

    # buscar si el MP tiene pedido
    order_number = None
    for o in orders.values():
        if o["id_mp"] == id_mp:
            order_number = o["order_number"]
            break

    t = tables[table_id]
    t["occupied"] = True
    t["id_mp"] = id_mp
    t["order_number"] = order_number

    print(f"[Backend] AUTO-DETECT mp={id_mp} -> mesa={table_id} pedido={order_number}")


# =========================
# Ingesta de eventos desde microbit (MMo)
# =========================

last_microbit_events = []  # para debug

def ingest_microbit_event(evt: dict):
    """
    Todo lo que imprime el MMo como JSON entra acá.
    Además, reaccionamos a eventos importantes (ASSOC_OK).
    """
    last_microbit_events.append(evt)
    if len(last_microbit_events) > 100:
        last_microbit_events.pop(0)

    # ---- AUTO-DETECT cuando el MMo confirma asociación ----
    # Esperamos algo como: {"evt":"ASSOC_OK","id_mp":4821,"id_mme":3,...}
    if evt.get("evt") == "ASSOC_OK":
        try:
            id_mp = int(evt.get("id_mp"))
            id_mme = int(evt.get("id_mme"))
            table_id = id_mme  # por ahora: 1 a 1 (id_mme == número de mesa)

            apply_detect(id_mp, table_id)
        except Exception as e:
            print("[Backend] ERROR procesando ASSOC_OK:", e)

# Creamos el serial manager global
serial_mgr = SerialManager(port=MICROBIT_PORT, baudrate=MICROBIT_BAUD, on_event=ingest_microbit_event)


# =========================
# Endpoints usados por la interfaz
# =========================

@app.get("/tables")
def get_tables():
    return jsonify({"tables": list(tables.values())})

@app.post("/orders/assign")
def assign_order_to_mp():
    data = request.get_json(force=True)
    order_number = int(data["order_number"])
    id_mp = int(data["id_mp"])

    orders[order_number] = {
        "order_number": order_number,
        "id_mp": id_mp,
        "status": "CREATED",
    }

    return jsonify({"order": orders[order_number]})

@app.post("/detect")
def detect_mp_on_table():
    """
    Simula / registra que un MP fue detectado en una mesa.
    (en el futuro esto lo disparará el evento ASSOC_OK automáticamente)
    """
    data = request.get_json(force=True)
    id_mp = int(data["id_mp"])
    table_id = int(data["table_id"])

    apply_detect(id_mp, table_id)
    return jsonify({"table": tables.get(table_id)})

@app.post("/tables/release")
def release_table():
    data = request.get_json(force=True)
    table_id = int(data["table_id"])

    if table_id not in tables:
        return jsonify({"error": "table_not_found"}), 404

    t = tables[table_id]
    t["occupied"] = False
    t["order_number"] = None
    t["id_mp"] = None
    # id_mme lo dejamos

    return jsonify({"table": t})

@app.post("/orders/ready")
def order_ready():
    """
    Cocina marca pedido listo.
    Requiere: order_number (int) e id_mc (int).
    Backend busca la mesa del pedido y manda comando al MMo para emitir radio tipo 7:
      [id_mc, id_mp, id_mme, order_number]
    """
    data = request.get_json(force=True)

    if "order_number" not in data or "id_mc" not in data:
        return jsonify({"error": "missing_fields", "required": ["order_number", "id_mc"]}), 400

    order_number = int(data["order_number"])
    id_mc = int(data["id_mc"])

    if order_number not in orders:
        return jsonify({"error": "order_not_found"}), 404

    order = orders[order_number]
    id_mp = order["id_mp"]

    # encontrar mesa ocupada por ese MP
    table = find_table_by_mp(id_mp)
    if not table:
        return jsonify({"error": "order_has_no_table_yet"}), 409

    table_id = int(table["table_id"])
    id_mme = int(table["id_mme"])

    # ✅ comando extendido (incluye order_number)
    cmd = f"CMD:SEND7:{id_mc}:{order_number}:{id_mme}"

    serial_mgr.send_line(cmd)

    order["status"] = "sent_to_waiter_device"
    order["id_mc"] = id_mc

    return jsonify({
        "order_number": order_number,
        "status": order["status"],
        "id_mc": id_mc,
        "id_mp": id_mp,
        "id_mme": id_mme,
        "table_id": table_id,
        "radio_payload": {"type": 7, "id_mc": id_mc, "id_mp": id_mp, "id_mme": id_mme, "order_number": order_number}
    })

    """
    Cocina marca pedido listo.
    Backend determina a qué mesa y qué MP corresponde y manda comando al MMo para emitir radio tipo 7 al MC.
    """
    data = request.get_json(force=True)
    order_number = int(data["order_number"])

    if order_number not in orders:
        return jsonify({"error": "order_not_found"}), 404

    order = orders[order_number]
    id_mp = order["id_mp"]

    # encontrar mesa ocupada por ese MP
    table = find_table_by_mp(id_mp)
    if not table:
        return jsonify({"error": "order_has_no_table_yet"}), 409

    id_mme = int(table["id_mme"])
    id_mc = ID_MC_DEFAULT

    # mando comando al MMo por USB: CMD:SEND7:id_mc:id_mp:id_mme
    cmd = f"CMD:SEND7:{id_mc}:{id_mp}:{id_mme}"
    serial_mgr.send_line(cmd)

    order["status"] = "sent_to_kitchen_device"

    return jsonify({
        "order_number": order_number,
        "status": order["status"],
        "id_mc": id_mc,
        "id_mp": id_mp,
        "id_mme": id_mme,
        "table_id": table["table_id"],
        "radio_payload": {"type": 7, "id_mc": id_mc, "id_mp": id_mp, "id_mme": id_mme}
    })

# =========================
# Endpoints de debug / microbit
# =========================

@app.post("/events")
def events():
    """
    Permite postear eventos externos (útil para simular ASSOC_OK sin radio).
    """
    evt = request.get_json(force=True)
    ingest_microbit_event(evt)
    return jsonify({"ok": True})

@app.get("/microbit/events")
def get_microbit_events():
    return jsonify({"events": last_microbit_events})

@app.post("/mmo/cmd/send7")
def mmo_cmd_send7():
    """
    Debug manual para disparar send7 sin pasar por orders/ready
    """
    data = request.get_json(force=True)
    id_mc = int(data["id_mc"])
    id_mp = int(data["id_mp"])
    id_mme = int(data["id_mme"])
    serial_mgr.send_line(f"CMD:SEND7:{id_mc}:{id_mp}:{id_mme}")
    return jsonify({"ok": True})


if __name__ == "__main__":
    # IMPORTANTÍSIMO: use_reloader=False para que Flask NO arranque dos veces (si no, COM4 revienta)
    serial_mgr.start()
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)
