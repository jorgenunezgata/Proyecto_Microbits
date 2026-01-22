from microbit import *
import radio
import machine
import music

MI_ID_PROPIO = 0
_CONTADOR_SECUENCIA = 0
MAX_HISTORIAL = 100
historial = []

# --- CONFIGURACIÓN DE TIEMPOS ---
# Tiempo en milisegundos para volver a pitar si no se ha recogido
INTERVALO_RECORDATORIO = 20000  # 20 segundos (Ajusta esto a tu gusto)
ultimo_aviso_tiempo = 0

def obtener_id_unico():
    id_bytes = machine.unique_id()
    val = int.from_bytes(id_bytes, "big")
    return val % 10000

class Mensaje:
    def __init__(self, tipo, id_origen, secuencia, info):
        self.tipo = int(tipo); self.id_origen = int(id_origen); self.secuencia = int(secuencia)
        self.id_mc = None; self.id_mp = None; self.id_mme = None; 
        self.num_pedido = None
        try:
            if self.tipo == 7:
                if len(info) >= 3:
                    self.id_mc = info[0]; self.id_mp = info[1]; self.id_mme = info[2]
                if len(info) >= 4:
                    self.num_pedido = info[3]
                else:
                    self.num_pedido = self.id_mp 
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

# VARIABLES DE ESTADO
pedido_pendiente = None  
mesa_pendiente = None    

configurar_radio(grupo=7)
display.scroll("MC:" + str(MI_ID_PROPIO))
print("MI ID ES:", MI_ID_PROPIO)
display.show(Image.HAPPY)

while True:
    # --- VER ID CON BOTÓN B ---
    if button_b.was_pressed():
        display.scroll("C:" + str(MI_ID_PROPIO))
    # --------------------------

    msg_raw = radio.receive()
    
    if msg_raw:
        msg = parsear_raw(msg_raw)
        if msg:
            clave = (msg.tipo, msg.id_origen, msg.secuencia)
            if clave in historial:
                pass
            else:
                historial.append(clave)
                if len(historial) > MAX_HISTORIAL: historial.pop(0)

                es_para_mi = False
                
                # --- LLEGA PEDIDO (TIPO 7) ---
                if msg.tipo == 7:
                    if msg.id_mc == MI_ID_PROPIO:
                        es_para_mi = True
                        pedido_pendiente = msg.id_mp 
                        numero_visual = msg.num_pedido if msg.num_pedido is not None else msg.id_mp
                        mesa_pendiente = msg.id_mme
                        
                        # Guardamos el momento del aviso para el temporizador
                        ultimo_aviso_tiempo = running_time()

                        # Sonido Inicial (Ding Dong)
                        try: music.play(music.BA_DING, wait=False)
                        except: pass
                        
                        for _ in range(4):
                            display.show(Image.DIAMOND); sleep(150)
                            display.show(Image.DIAMOND_SMALL); sleep(150)
                        
                        display.scroll("MESA " + str(mesa_pendiente))
                        display.scroll("PEDIDO " + str(numero_visual))

                # --- LLEGA CONFIRMACIÓN DE RECOGIDA (TIPO 8) ---
                elif msg.tipo == 8:
                    if pedido_pendiente is not None and msg.id_mp == pedido_pendiente:
                        es_para_mi = True
                        pedido_pendiente = None
                        mesa_pendiente = None
                        display.show(Image.YES); sleep(1000); display.show(Image.HAPPY)

                # --- REENVÍO (MESH) ---
                if msg.id_origen != MI_ID_PROPIO:
                    should_forward = False
                    if msg.tipo in (3, 4, 5, 6): should_forward = True
                    if msg.tipo == 7 and not es_para_mi: should_forward = True
                    if msg.tipo == 8: should_forward = True 
                    
                    if should_forward:
                        radio.send(msg_raw)

    # --- LÓGICA DE RECORDATORIO ---
    if pedido_pendiente is not None:
        display.show("!")
        
        # Comprobamos si ha pasado el tiempo límite
        if running_time() - ultimo_aviso_tiempo > INTERVALO_RECORDATORIO:
            # ¡ALARMA DE RECORDATORIO!
            # Usamos un sonido diferente (JUMP_UP) para que se note la urgencia
            try: music.play(music.JUMP_UP, wait=False)
            except: pass
            
            # Reseteamos el contador para que vuelva a sonar en otros 20 segs
            ultimo_aviso_tiempo = running_time()
            
            # Opcional: Volver a mostrar info
            # display.scroll(str(mesa_pendiente), wait=False) 
    else:
        display.show(Image.HAPPY)
    
    sleep(100)