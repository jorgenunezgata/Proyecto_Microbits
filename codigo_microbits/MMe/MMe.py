from microbit import *
import radio
import machine

MI_ID_PROPIO = 0 
_CONTADOR_SECUENCIA = 0

# --- GESTIÓN DE MEMORIA ---
MAX_HISTORIAL = 20
historial = []

def mensaje_ya_visto(msg):
    clave = (msg.tipo, msg.id_origen, msg.secuencia)
    if clave in historial: return True
    historial.append(clave)
    if len(historial) > MAX_HISTORIAL: historial.pop(0)
    return False

def obtener_id_unico():
    id_bytes = machine.unique_id()
    val = int.from_bytes(id_bytes, "big") 
    return val % 10000 

class Mensaje:
    def __init__(self, tipo, id_origen, secuencia, info):
        self.tipo = int(tipo); self.id_origen = int(id_origen); self.secuencia = int(secuencia)
        self.id_mp = None; self.id_mme = None; self.id_mc = None; self.aceleraciones = [] 
        try:
            if self.tipo == 3:
                if len(info) >= 1: self.id_mp = info[0]
            elif self.tipo == 4:
                if len(info) >= 2:
                    self.id_mme = info[0]; self.id_mp = info[1]; self.aceleraciones = info[2:]
            elif self.tipo == 5:
                if len(info) >= 1:
                    self.id_mp = info[0]; self.aceleraciones = info[1:]
            elif self.tipo == 6:
                if len(info) >= 1: self.id_mp = info[0]
            elif self.tipo == 7:
                if len(info) >= 3:
                    self.id_mc = info[0]; self.id_mp = info[1]; self.id_mme = info[2]
            elif self.tipo == 8:
                if len(info) >= 1: self.id_mp = info[0]
        except: pass

def configurar_radio(grupo=1):
    global MI_ID_PROPIO
    MI_ID_PROPIO = obtener_id_unico()
    radio.on(); radio.config(group=grupo, length=251)

def enviar_mensaje(tipo, lista_datos=[]):
    global _CONTADOR_SECUENCIA
    _CONTADOR_SECUENCIA += 1
    datos_str = ""
    if len(lista_datos) > 0: datos_str = ":" + ":".join([str(x) for x in lista_datos])
    paquete = "{}:{}:{}{}".format(tipo, MI_ID_PROPIO, _CONTADOR_SECUENCIA, datos_str)
    radio.send(paquete)

def recibir_mensaje():
    paquete_raw = radio.receive()
    if paquete_raw:
        try:
            partes = paquete_raw.split(":")
            if len(partes) < 3: return None
            tipo = int(partes[0]); origen = int(partes[1]); secuencia = int(partes[2])
            info = []
            if len(partes) > 3:
                for d in partes[3:]:
                    try: info.append(int(d)) 
                    except: info.append(d)   
            return Mensaje(tipo, origen, secuencia, info)
        except: return None
    return None

def _reconstruir_payload(msg):
    if msg.tipo == 3: return [msg.id_mp]
    if msg.tipo == 6: return [msg.id_mp]
    if msg.tipo == 7: return [msg.id_mc, msg.id_mp, msg.id_mme]
    if msg.tipo == 8: return [msg.id_mp]
    return []

def reenviar_si_mesh(msg):
    if msg.id_origen == MI_ID_PROPIO: return
    if msg.tipo in (3, 6, 7, 8):
        enviar_mensaje(msg.tipo, _reconstruir_payload(msg))

GRUPO_RADIO = 7
SAMPLE_MS = 80; WINDOW_MS = 960; MAX_SAMPLES = WINDOW_MS // SAMPLE_MS
COOLDOWN_MS = 1500
last_assoc_ms = -99999

def capturar_aceleraciones():
    data = []
    display.show(Image.TARGET)
    for _ in range(MAX_SAMPLES):
        data.append(accelerometer.get_z()); sleep(SAMPLE_MS)
    display.clear()
    return data

def main():
    global last_assoc_ms
    configurar_radio(grupo=GRUPO_RADIO)
    display.scroll("MME:" + str(MI_ID_PROPIO))
    display.show(Image.TARGET) 

    while True:
        if button_b.was_pressed():
            display.scroll(str(MI_ID_PROPIO))
            display.show(Image.TARGET)

        msg = recibir_mensaje()
        if not msg:
            sleep(20)
            continue

        # FILTRO DE MEMORIA
        if mensaje_ya_visto(msg):
            continue

        if msg.tipo != 3:
            reenviar_si_mesh(msg)
            continue

        # --- Caso clave: Tipo 3 (MP pide asociarse) ---
        if msg.id_mp is None:
            reenviar_si_mesh(msg)
            continue

        now = running_time()
        if now - last_assoc_ms < COOLDOWN_MS:
            reenviar_si_mesh(msg)
            continue

        last_assoc_ms = now
        vib = capturar_aceleraciones()
        enviar_mensaje(4, [MI_ID_PROPIO, msg.id_mp] + vib)

        display.show("4"); sleep(250); display.show(Image.TARGET)
        # OJO: NO reenviamos el 3 de inmediato para no saturar más la red
        # Si es necesario para cobertura, descomentar abajo:
        # reenviar_si_mesh(msg)
        sleep(20)

if __name__ == "__main__":
    main()