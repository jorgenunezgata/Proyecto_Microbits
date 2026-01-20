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
        self.id_mc = None; self.id_mp = None; self.id_mme = None
        try:
            # MC solo necesita parsear bien el Tipo 7 (Pedido Listo) y 8 (Recogido)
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

def enviar_mensaje(tipo, lista_datos=[]):
    global _CONTADOR_SECUENCIA
    _CONTADOR_SECUENCIA += 1
    datos_str = ""
    if lista_datos:
        datos_str = ":" + ":".join([str(x) for x in lista_datos])
    paquete = "{}:{}:{}{}".format(tipo, MI_ID_PROPIO, _CONTADOR_SECUENCIA, datos_str)
    radio.send(paquete)
    historial.append((tipo, MI_ID_PROPIO, _CONTADOR_SECUENCIA))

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

# VARIABLES GLOBALES
pedido_pendiente = None  
mesa_pendiente = None    

configurar_radio(grupo=7)
display.scroll("MC:" + str(MI_ID_PROPIO))
print("MI ID ES:", MI_ID_PROPIO)
display.show(Image.HAPPY)

while True:
    if button_b.was_pressed():
        display.scroll("ID:" + str(MI_ID_PROPIO))
        display.show(Image.HAPPY)

    msg_raw = radio.receive()
    
    if msg_raw:
        msg = parsear_raw(msg_raw)
        
        if msg:
            # Filtro Historial
            clave = (msg.tipo, msg.id_origen, msg.secuencia)
            if clave in historial:
                # Ya visto, no hacemos nada
                pass
            else:
                historial.append(clave)
                if len(historial) > MAX_HISTORIAL: historial.pop(0)

                # --- LÓGICA DE REENVÍO (MESH) ---
                # MC debe reenviar mensajes importantes para otros (Tipo 3 MP, Tipo 4 MMe, Tipo 6 MMo)
                # y también tipo 7 y 8 si no son para él.
                es_para_mi = False
                
                # --- PROCESAMIENTO ---
                if msg.tipo == 7:
                    # Pedido Listo: 7:ID_MC:ID_MP:ID_MME
                    if msg.id_mc == MI_ID_PROPIO:
                        es_para_mi = True
                        pedido_pendiente = msg.id_mp
                        mesa_pendiente = msg.id_mme
                        # Aviso visual/sonoro
                        for _ in range(4):
                            display.show(Image.DIAMOND); sleep(150)
                            display.show(Image.DIAMOND_SMALL); sleep(150)
                        display.scroll("MESA " + str(mesa_pendiente))
                        display.scroll("PEDIDO " + str(pedido_pendiente))

                elif msg.tipo == 8:
                    # Pedido Recogido (Apagado): 8:ID_MP
                    # Si coincide con el que tengo pendiente, lo borro
                    if pedido_pendiente is not None and msg.id_mp == pedido_pendiente:
                        es_para_mi = True # (Opcional, en realidad el 8 siempre interesa reenviarlo para que llegue al MMo)
                        pedido_pendiente = None
                        mesa_pendiente = None
                        display.show(Image.YES); sleep(1000); display.show(Image.HAPPY)

                # --- REENVÍO CORRECTO ---
                # Si NO es específicamente para mí (o incluso si lo procesé pero debo propagarlo, como el tipo 8)
                # reenvío el RAW.
                # Nota: El tipo 8 siempre se reenvía porque el MMo también necesita saberlo.
                if msg.id_origen != MI_ID_PROPIO:
                    should_forward = False
                    if msg.tipo in (3, 4, 5, 6): should_forward = True
                    if msg.tipo == 7 and not es_para_mi: should_forward = True
                    if msg.tipo == 8: should_forward = True # Siempre reenviar apagado
                    
                    if should_forward:
                        radio.send(msg_raw)

    # Estado visual de reposo
    if pedido_pendiente is not None: display.show("!") 
    else: display.show(Image.HAPPY)
    
    sleep(100)