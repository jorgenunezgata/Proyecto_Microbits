# serial_listener.py

import serial
import json
import time
import requests

API_BASE = "http://127.0.0.1:5000"
EVENTS_ENDPOINT = API_BASE + "/events"

# ⚠️ CAMBIAR ESTO SEGÚN TU PC
# Windows suele ser COM3, COM4, etc
SERIAL_PORT = "COM4"
BAUDRATE = 115200

def main():
    print("Conectando a MMo en", SERIAL_PORT)
    ser = serial.Serial(SERIAL_PORT, BAUDRATE, timeout=1)
    time.sleep(2)

    print("Escuchando eventos del MMo...")

    while True:
        try:
            line = ser.readline().decode("utf-8").strip()
            if not line:
                continue

            print("SERIAL >", line)

            if not line.startswith("{"): continue

            try:
                evt = json.loads(line)
            except json.JSONDecodeError:
                print("No es JSON válido, se ignora")
                continue

            r = requests.post(EVENTS_ENDPOINT, json=evt, timeout=3)
            print("POST /events ->", r.status_code)

        except KeyboardInterrupt:
            print("Cerrando listener")
            break
        except Exception as e:
            print("ERROR:", e)
            time.sleep(1)

    ser.close()

if __name__ == "__main__":
    main()
