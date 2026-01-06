from microbit import *
import radio
import machine

# ==============================================================================
# MÓDULO DE COMUNICACIÓN - PROTOCOLO COMPATIBLE
# ==============================================================================
MI_ID_PROPIO = 0
_CONTADOR_SECUENCIA = 0

def obtener_id_unico():
    id_bytes = machine.unique_id()
    val = int.from_bytes(id_bytes, "big")
    return val % 10000

class Mensaje:
    def __init__(self, tipo, id_origen, secuencia, info):
        self.tipo = int(tipo)
        self.id_origen = int(id_origen)
        self.secuencia = int(secuencia)
        self.id_mp = None
        self.id_mme = None
        self.id_mc = None
        self.aceleraciones = []
        
        try:
            if self.tipo == 7: # RECOGER PEDIDO
                if len(info) >= 3:
                    self.id_mc = info[0]
                    self.id_mp = info[1]
                    self.id_mme = info[2]
            elif self.tipo == 8: # RECOGIDO (Finalización)
                if len(info) >= 1:
                    self.id_mp = info[0]
        except:
            pass

def configurar_radio(grupo=7):
    global MI_ID_PROPIO
    MI_ID_PROPIO = obtener_id_unico()
    radio.on()
    radio.config(group=grupo, length=251)

def recibir_mensaje():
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
# LÓGICA DEL CAMARERO (MC)
# ==============================================================================

configurar_radio(grupo=7)

# "Base de datos" local del camarero
pedido_pendiente = None  
mesa_pendiente = None    

# --- MOSTRAR ID AL ARRANCAR ---
# Esto te permite saber tu ID sin cables
display.scroll("ID:" + str(MI_ID_PROPIO))
print("MI ID ES:", MI_ID_PROPIO)
display.show(Image.HAPPY)

while True:
    # Si pulsas el Botón B, te recuerda tu ID por si se te olvida
    if button_b.was_pressed():
        display.scroll("ID:" + str(MI_ID_PROPIO))
        display.show(Image.HAPPY)

    msg = recibir_mensaje()
    
    if msg:
        # --- CASO 1: RECIBE AVISO DE RECOGER (TIPO 7) ---
        if msg.tipo == 7 and msg.id_mc == MI_ID_PROPIO:
            pedido_pendiente = msg.id_mp
            mesa_pendiente = msg.id_mme
            
            # El microbit avisa con una animación
            for _ in range(4):
                display.show(Image.DIAMOND)
                sleep(150)
                display.show(Image.DIAMOND_SMALL)
                sleep(150)
            
            # Muestra los datos importantes
            display.scroll("MESA " + str(mesa_pendiente))
            display.scroll("PEDIDO " + str(pedido_pendiente))

        # --- CASO 2: RECIBE "ME HAN RECOGIDO" (TIPO 8) ---
        elif msg.tipo == 8:
            # Si el pedido entregado coincide con el que teníamos guardado
            if pedido_pendiente is not None and msg.id_mp == pedido_pendiente:
                pedido_pendiente = None
                mesa_pendiente = None
                
                # Feedback: Tarea completada
                display.show(Image.YES)
                sleep(1000)
                display.show(Image.HAPPY)

    # --- ESTADO VISUAL ---
    if pedido_pendiente is not None:
        # Si tienes trabajo, muestra un aviso parpadeante o un signo
        display.show("!") 
    else:
        # Si estás libre, cara feliz
        display.show(Image.HAPPY)
    
    sleep(100)