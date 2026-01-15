# backend/serial_manager.py
import threading
import time
import queue
import json
import serial

class SerialManager:
    def __init__(self, port: str, baudrate: int, on_event):
        """
        on_event: función callback que recibe dict (evento ya parseado)
        """
        self.port = port
        self.baudrate = baudrate
        self.on_event = on_event

        self._ser = None
        self._stop = threading.Event()
        self._out = queue.Queue()  # comandos a enviar al microbit

        self._thread = threading.Thread(target=self._run, daemon=True)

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
        """Encola una línea para enviar al microbit."""
        self._out.put(line)

    def _connect(self):
        self._ser = serial.Serial(self.port, self.baudrate, timeout=0.2, write_timeout=0.2)
        time.sleep(1.5)  # microbit suele resetear al conectar
        print(f"[SerialManager] Conectado a {self.port} @ {self.baudrate}")

    def _run(self):
        while not self._stop.is_set():
            try:
                if self._ser is None or not self._ser.is_open:
                    self._connect()

                # 1) Enviar comandos pendientes
                try:
                    line = self._out.get_nowait()
                except queue.Empty:
                    line = None

                if line:
                    data = (line.strip() + "\n").encode("utf-8")
                    self._ser.write(data)
                    self._ser.flush()
                    print("[SerialManager] TX >", line)

                # 2) Leer líneas del microbit
                raw = self._ser.readline()
                if raw:
                    txt = raw.decode("utf-8", errors="ignore").strip()
                    if txt:
                        print("[SerialManager] RX >", txt)

                        # Solo parseamos si parece JSON
                        if txt.startswith("{"):
                            try:
                                evt = json.loads(txt)
                                self.on_event(evt)
                            except Exception as e:
                                print("[SerialManager] JSON inválido:", e)

            except Exception as e:
                print("[SerialManager] ERROR:", e)
                # reintenta conexión
                try:
                    if self._ser:
                        self._ser.close()
                except:
                    pass
                self._ser = None
                time.sleep(1)
