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
            if self.tipo == 7:
                if len(info) >= 3:
                    self.id_mc = info[0]; self.id_mp = info[1]; self.id_mme = info[2]
            elif self.tipo == 8:
                if len(info) >= 1: self.id_mp = info[0]
        except: pass

def configurar_radio(grupo=7):
    global MI_ID_PROPIO
    MI_ID_PROPIO = obtener_id_unico()
    radio.on(); radio.config(group=grupo, length=251)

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

configurar_radio(grupo=7)
pedido_pendiente = None  
mesa_pendiente = None    

display.scroll("ID:" + str(MI_ID_PROPIO))
print("MI ID ES:", MI_ID_PROPIO)
display.show(Image.HAPPY)

while True:
    if button_b.was_pressed():
        display.scroll("ID:" + str(MI_ID_PROPIO))
        display.show(Image.HAPPY)

    msg = recibir_mensaje()
    
    if msg:
        if mensaje_ya_visto(msg):
            continue

        if msg.tipo == 7 and msg.id_mc == MI_ID_PROPIO:
            pedido_pendiente = msg.id_mp
            mesa_pendiente = msg.id_mme
            for _ in range(4):
                display.show(Image.DIAMOND); sleep(150)
                display.show(Image.DIAMOND_SMALL); sleep(150)
            display.scroll("MESA " + str(mesa_pendiente))
            display.scroll("PEDIDO " + str(pedido_pendiente))

        elif msg.tipo == 8:
            if pedido_pendiente is not None and msg.id_mp == pedido_pendiente:
                pedido_pendiente = None
                mesa_pendiente = None
                display.show(Image.YES); sleep(1000); display.show(Image.HAPPY)

    if pedido_pendiente is not None: display.show("!") 
    else: display.show(Image.HAPPY)
    
    sleep(100)