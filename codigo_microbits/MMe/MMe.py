from microbit import *
import radio
import machine

MI_ID_PROPIO = 0 
_CONTADOR_SECUENCIA = 0

# --- GESTIÓN DE MEMORIA ---
MAX_HISTORIAL = 20
historial = []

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

def configurar_radio(grupo=7):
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
    # Añadir al historial lo que enviamos nosotros
    historial.append((tipo, MI_ID_PROPIO, _CONTADOR_SECUENCIA))

# Helper para procesar el string crudo
def parsear_raw(paquete_raw):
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

        # 1. LEEMOS EL DATO CRUDO
        msg_raw = radio.receive()
        if not msg_raw:
            sleep(20)
            continue
            
        # 2. Convertimos a Objeto para lógica interna
        msg = parsear_raw(msg_raw)
        if not msg: continue

        # 3. FILTRO DE MEMORIA (Evita procesar duplicados)
        clave = (msg.tipo, msg.id_origen, msg.secuencia)
        if clave in historial: continue
        historial.append(clave)
        if len(historial) > MAX_HISTORIAL: historial.pop(0)

        # 4. REENVÍO (MESH) - CORREGIDO
        # Si no soy el origen, y es un mensaje de red (3,6,7,8), reenvío el RAW original
        if msg.id_origen != MI_ID_PROPIO:
            if msg.tipo in (3, 6, 7, 8):
                radio.send(msg_raw) # Reenviamos exactamente lo que llegó

        # 5. LÓGICA PROPIA (Solo reacciona al Tipo 3 - Solicitud de MP)
        if msg.tipo == 3:
            if msg.id_mp is not None:
                now = running_time()
                # Cooldown para no saturar si el MP manda ráfaga
                if now - last_assoc_ms > COOLDOWN_MS:
                    last_assoc_ms = now
                    # Medimos nuestra vibración
                    vib = capturar_aceleraciones()
                    # Enviamos nuestra info al MMo (Tipo 4)
                    enviar_mensaje(4, [MI_ID_PROPIO, msg.id_mp] + vib)
                    
                    display.show("4"); sleep(250); display.show(Image.TARGET)

        sleep(20)

if __name__ == "__main__":
    main()