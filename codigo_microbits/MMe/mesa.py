from microbit import *


import radio
import machine

# ==============================================================================
# MÓDULO DE COMUNICACIÓN - PROTOCOLO DEFINITIVO
# ==============================================================================

# Variables internas
MI_ID_PROPIO = 0 
_CONTADOR_SECUENCIA = 0

def obtener_id_unico():
    """Genera un ID único basado en el hardware del micro:bit."""
    id_bytes = machine.unique_id()
    val = int.from_bytes(id_bytes, "big") 
    return val % 10000 

class Mensaje:
    """
    Objeto inteligente que desempaqueta los datos según el TIPO de mensaje.
    """
    def __init__(self, tipo, id_origen, secuencia, info):
        self.tipo = int(tipo)
        self.id_origen = int(id_origen)
        self.secuencia = int(secuencia)
        
        # Atributos inicializados a vacío
        self.id_mp = None
        self.id_mme = None
        self.id_mc = None
        self.aceleraciones = [] 
        
        # Lógica de asignación automática
        try:
            if self.tipo == 3: # QUIERO ASOCIARME
                if len(info) >= 1: self.id_mp = info[0]
                
            elif self.tipo == 4: # ACELERACIÓN MME
                if len(info) >= 2:
                    self.id_mme = info[0]
                    self.id_mp = info[1]
                    self.aceleraciones = info[2:] # Resto es secuencia

            elif self.tipo == 5: # ACELERACIÓN MP
                if len(info) >= 1:
                    self.id_mp = info[0]
                    self.aceleraciones = info[1:] # Resto es secuencia

            elif self.tipo == 6: # MP MME (Confirmación)
                if len(info) >= 1: self.id_mp = info[0]
                
            elif self.tipo == 7: # RECOGER PEDIDO
                if len(info) >= 3:
                    self.id_mc = info[0]
                    self.id_mp = info[1]
                    self.id_mme = info[2]
                    
            elif self.tipo == 8: # RECOGIDO
                if len(info) >= 1: self.id_mp = info[0]
        except:
            pass

def configurar_radio(grupo=1):
    """
    Inicia la radio, configura ID y habilita mensajes largos (length=251).
    """
    global MI_ID_PROPIO
    MI_ID_PROPIO = obtener_id_unico()
    radio.on()
    radio.config(group=grupo, length=251)

def enviar_mensaje(tipo, lista_datos=[]):
    """
    Envía mensaje con formato: TIPO:ORIGEN:SECUENCIA:DATOS...
    """
    global _CONTADOR_SECUENCIA
    _CONTADOR_SECUENCIA += 1
    
    datos_str = ""
    if len(lista_datos) > 0:
        datos_str = ":" + ":".join([str(x) for x in lista_datos])
    
    paquete = "{}:{}:{}{}".format(tipo, MI_ID_PROPIO, _CONTADOR_SECUENCIA, datos_str)
    radio.send(paquete)

def recibir_mensaje():
    """
    Decodifica mensajes entrantes y devuelve un objeto Mensaje o None.
    """
    paquete_raw = radio.receive()
    
    if paquete_raw:
        try:
            partes = paquete_raw.split(":")
            if len(partes) < 3: return None
            
            tipo = int(partes[0])
            origen = int(partes[1])
            secuencia = int(partes[2])
            
            info = []
            if len(partes) > 3:
                for d in partes[3:]:
                    try: info.append(int(d)) 
                    except: info.append(d)   
            
            return Mensaje(tipo, origen, secuencia, info)
        except:
            return None
    return None

# ==============================================================================
# FIN DEL MÓDULO
# ==============================================================================


# =========================
# Config MMe (Mesa)
# =========================
GRUPO_RADIO = 7

SAMPLE_MS = 80
WINDOW_MS = 960
MAX_SAMPLES = WINDOW_MS // SAMPLE_MS
COOLDOWN_MS = 1500

MAX_SEEN = 25
seen = []
last_assoc_ms = -99999


def _seen_key(msg):
    return (msg.tipo, msg.id_origen, msg.secuencia)

def ya_visto(msg):
    return _seen_key(msg) in seen

def marcar_visto(msg):
    seen.append(_seen_key(msg))
    if len(seen) > MAX_SEEN:
        seen.pop(0)

def capturar_aceleraciones():
    # Igual que MP: solo Z y mostrando TARGET durante captura
    data = []
    display.show(Image.TARGET)
    for _ in range(MAX_SAMPLES):
        data.append(accelerometer.get_z())
        sleep(SAMPLE_MS)
    display.clear()
    return data

def reenviar_si_mesh(msg):
    # Igual que MP/MMo: reenvío solo tipos cortos
    # y NO reenvío mis propios mensajes
    if msg.id_origen == MI_ID_PROPIO:
        return

    if msg.tipo in (3, 6, 7, 8):
        enviar_mensaje(msg.tipo, _reconstruir_payload(msg))

def _reconstruir_payload(msg):
    if msg.tipo == 3:
        return [msg.id_mp]
    if msg.tipo == 6:
        return [msg.id_mp]
    if msg.tipo == 7:
        return [msg.id_mc, msg.id_mp, msg.id_mme]
    if msg.tipo == 8:
        return [msg.id_mp]
    return []


def main():
    global last_assoc_ms
    configurar_radio(grupo=GRUPO_RADIO)

    # UX alineado con MP/MMo
    display.scroll("MME:" + str(MI_ID_PROPIO))
    display.show(Image.TARGET)  # Idle "ready" como MMo :contentReference[oaicite:6]{index=6}

    while True:
        # Debug: mostrar ID (igual que MP)
        if button_b.was_pressed():
            display.scroll(str(MI_ID_PROPIO))
            display.show(Image.TARGET)

        msg = recibir_mensaje()
        if not msg:
            sleep(20)
            continue

        if ya_visto(msg):
            continue
        marcar_visto(msg)

        # Si no es para mí, ayudo como repetidor
        # (MMe solo actúa realmente con Tipo 3)
        if msg.tipo != 3:
            reenviar_si_mesh(msg)
            continue

        # --- Caso clave: Tipo 3 (MP pide asociarse) ---
        if msg.id_mp is None:
            # si viene mal formado, lo reenvío igual para ayudar
            reenviar_si_mesh(msg)
            continue

        now = running_time()
        if now - last_assoc_ms < COOLDOWN_MS:
            # evitar responder múltiple al mismo golpe
            reenviar_si_mesh(msg)
            continue

        last_assoc_ms = now

        # Captura vibraciones (alineado con MP)
        vib = capturar_aceleraciones()

        # Enviar Tipo 4: [ID_MMe, ID_MP, aceleraciones...]
        enviar_mensaje(4, [MI_ID_PROPIO, msg.id_mp] + vib)

        # Feedback visual breve y vuelta a idle
        display.show("4")
        sleep(250)
        display.show(Image.TARGET)

        # Opcional: reenviar el tipo 3 (corto) para ayudar al mesh
        reenviar_si_mesh(msg)

        sleep(20)


if __name__ == "__main__":
    main()
