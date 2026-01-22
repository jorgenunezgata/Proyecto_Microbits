from microbit import *
import radio
import machine
import music

# ==============================================================================
# MÓDULO DE COMUNICACIÓN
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
            if self.tipo == 3: # QUIERO ASOCIARME
                if len(info) >= 1: self.id_mp = info[0]
            elif self.tipo == 4: # ACELERACIÓN MME
                if len(info) >= 2:
                    self.id_mme = info[0]
                    self.id_mp = info[1]
                    self.aceleraciones = info[2:]
            elif self.tipo == 5: # ACELERACIÓN MP
                if len(info) >= 1:
                    self.id_mp = info[0]
                    self.aceleraciones = info[1:]
            elif self.tipo == 6: # CONFIRMACION ASOCIACION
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
    global MI_ID_PROPIO
    MI_ID_PROPIO = obtener_id_unico()
    radio.on()
    radio.config(group=grupo, length=251)

def enviar_mensaje(tipo, lista_datos=[]):
    global _CONTADOR_SECUENCIA
    _CONTADOR_SECUENCIA += 1
    datos_str = ""
    if len(lista_datos) > 0:
        datos_str = ":" + ":".join([str(x) for x in lista_datos])
    paquete = "{}:{}:{}{}".format(tipo, MI_ID_PROPIO, _CONTADOR_SECUENCIA, datos_str)
    radio.send(paquete)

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
# LÓGICA ESPECÍFICA DEL MP (MICROBIT PEDIDO)
# ==============================================================================

# ESTADOS
ESPERANDO_ASOCIACION = 0
ESPERANDO_COMIDA = 1
COMIDA_LISTA = 2

estado_actual = ESPERANDO_ASOCIACION

# CONFIGURACIÓN DE SENSORES
SAMPLE_MS = 80
WINDOW_MS = 960
MAX_SAMPLES = WINDOW_MS // SAMPLE_MS
UMBRAL_GOLPE = 1500 

def capturar_aceleraciones():
    """Captura 1 segundo de datos del eje Z para enviar al comparador."""
    data = []
    display.show(Image.TARGET) 
    for _ in range(MAX_SAMPLES):
        data.append(accelerometer.get_z())
        sleep(SAMPLE_MS)
    display.clear()
    return data

# INICIO
configurar_radio(grupo=7)
display.scroll("MP:" + str(MI_ID_PROPIO))

ultimo_blink = 0 
blink_state = False

while True:
    # 1. RECIBIR MENSAJES
    msg = recibir_mensaje()
    
    # 2. MÁQUINA DE ESTADOS
    
    # --- ESTADO 0: ESPERANDO GOLPE PARA ASOCIAR ---
    if estado_actual == ESPERANDO_ASOCIACION:
        display.show(Image.MUSIC_QUAVER)
        
        fuerza = accelerometer.get_strength()
        if fuerza > UMBRAL_GOLPE:
            mis_datos = capturar_aceleraciones()
            
            enviar_mensaje(3, [MI_ID_PROPIO])
            sleep(50)
            enviar_mensaje(5, [MI_ID_PROPIO] + mis_datos)
            
            display.show(Image.CLOCK12) 
            sleep(1000) 

        if msg and msg.tipo == 6 and msg.id_mp == MI_ID_PROPIO:
            estado_actual = ESPERANDO_COMIDA
            display.show(Image.YES)
            sleep(1000)

    # --- ESTADO 1: ASOCIADO, ESPERANDO COMIDA ---
    elif estado_actual == ESPERANDO_COMIDA:
        display.show(Image.HAPPY)
        
        if msg and msg.tipo == 7 and msg.id_mp == MI_ID_PROPIO:
            estado_actual = COMIDA_LISTA
            
    # --- ESTADO 2: ¡COMIDA LISTA! (ALARMA) ---
    elif estado_actual == COMIDA_LISTA:
        now = running_time()
        if now - ultimo_blink > 200:
            blink_state = not blink_state
            ultimo_blink = now
            if blink_state:
                display.show(Image.DIAMOND)
                try: pin0.write_analog(512) 
                except: pass
            else:
                display.show(Image.DIAMOND_SMALL)
                try: pin0.write_analog(0)
                except: pass
        
        if msg and msg.tipo == 8 and msg.id_mp == MI_ID_PROPIO:
            estado_actual = ESPERANDO_ASOCIACION
            display.show(Image.MEH)
            sleep(1000)
            
        if button_a.was_pressed():
             enviar_mensaje(8, [MI_ID_PROPIO])
             estado_actual = ESPERANDO_ASOCIACION

    if button_b.was_pressed():
        display.scroll(str(MI_ID_PROPIO))