from microbit import *
import radio
import machine

# ==============================================================================
# 1. PROTOCOLO DE COMUNICACIÓN (Idéntico a mesa.py y codigomc.py)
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
    radio.config(group=grupo, length=251) # Vital para mensajes largos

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
# 2. LÓGICA MESH (REPETIDOR) - Igual que en mesa.py
# ==============================================================================
MAX_SEEN = 20
seen = [] # Lista de mensajes ya vistos para no repetir infinitamente

def _seen_key(msg):
    return (msg.tipo, msg.id_origen, msg.secuencia)

def ya_visto(msg):
    return _seen_key(msg) in seen

def marcar_visto(msg):
    seen.append(_seen_key(msg))
    if len(seen) > MAX_SEEN:
        seen.pop(0)

def _reconstruir_payload(msg):
    """Vuelve a crear la lista de datos para poder reenviarla."""
    if msg.tipo == 3: return [msg.id_mp]
    if msg.tipo == 4: return [msg.id_mme, msg.id_mp] + msg.aceleraciones
    if msg.tipo == 5: return [msg.id_mp] + msg.aceleraciones
    if msg.tipo == 6: return [msg.id_mp]
    if msg.tipo == 7: return [msg.id_mc, msg.id_mp, msg.id_mme]
    if msg.tipo == 8: return [msg.id_mp]
    return []

def reenviar_si_mesh(msg):
    """Si el mensaje no es para mí, lo reenvío para ayudar a la red."""
    # Filtramos: No reenvío mis propios mensajes ni los que ya he visto
    if msg.id_origen == MI_ID_PROPIO: return
    
    # Reenviamos Tipos 4, 6, 7, 8 (El 5 es muy largo, cuidado con la batería, pero lo incluimos)
    # Nota: MMe filtra algunos, aquí filtramos menos para asegurar conectividad
    enviar_mensaje(msg.tipo, _reconstruir_payload(msg))

# ==============================================================================
# 3. LÓGICA ESPECÍFICA DEL MP (MICROBIT PEDIDO)
# ==============================================================================

# ESTADOS
ESPERANDO_ASOCIACION = 0
ESPERANDO_COMIDA = 1
COMIDA_LISTA = 2

estado_actual = ESPERANDO_ASOCIACION

# Variables para gestión de TIEMPO (Excepciones)
esperando_confirmacion = False
tiempo_inicio_asociacion = 0
aviso_contacto_mostrado = False

# Configuración Sensores
SAMPLE_MS = 80
WINDOW_MS = 960
MAX_SAMPLES = WINDOW_MS // SAMPLE_MS
UMBRAL_GOLPE = 1500 

def capturar_aceleraciones():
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
    # --- A) GESTIÓN DE RED (MESH) ---
    msg = recibir_mensaje()
    
    if msg:
        if not ya_visto(msg):
            marcar_visto(msg)
            # Analizamos si es para mí antes de decidir si reenviar
            es_para_mi = False
            
            # Chequeo rápido de destinatario
            if msg.tipo == 6 and msg.id_mp == MI_ID_PROPIO: es_para_mi = True
            if msg.tipo == 7 and msg.id_mp == MI_ID_PROPIO: es_para_mi = True
            if msg.tipo == 8 and msg.id_mp == MI_ID_PROPIO: es_para_mi = True
            
            if not es_para_mi:
                # Si NO es para mí, actúo de repetidor
                reenviar_si_mesh(msg)

    # --- B) MÁQUINA DE ESTADOS ---

    # ESTADO 0: ESPERANDO GOLPE O CONFIRMACIÓN
    if estado_actual == ESPERANDO_ASOCIACION:
        
        # 1. Si estamos esperando respuesta del Mostrador (Gestión de Tiempos)
        if esperando_confirmacion:
            delta = running_time() - tiempo_inicio_asociacion
            
            # Excepción: > 60 segundos
            if delta > 60000:
                if not aviso_contacto_mostrado:
                    display.scroll("CONTACTE CAMARERO")
                    aviso_contacto_mostrado = True # Para no scrollear infinito
                    # Reiniciamos para permitir nuevo golpe
                    esperando_confirmacion = False 
            
            # Excepción: > 30 segundos
            elif delta > 30000:
                display.show(Image.SAD)
            
            # Espera normal (< 30s)
            else:
                display.show(Image.CLOCK12)

        # 2. Si NO estamos esperando (Modo reposo / Listo para golpe)
        else:
            display.show(Image.MUSIC_QUAVER)
            fuerza = accelerometer.get_strength()
            
            if fuerza > UMBRAL_GOLPE:
                mis_datos = capturar_aceleraciones()
                
                # Enviar solicitud
                enviar_mensaje(3, [MI_ID_PROPIO])
                sleep(50)
                enviar_mensaje(5, [MI_ID_PROPIO] + mis_datos)
                
                # Iniciar cronómetro de espera
                tiempo_inicio_asociacion = running_time()
                esperando_confirmacion = True
                aviso_contacto_mostrado = False

        # 3. Transición: Llegó confirmación (Tipo 6)
        if msg and msg.tipo == 6 and msg.id_mp == MI_ID_PROPIO:
            estado_actual = ESPERANDO_COMIDA
            esperando_confirmacion = False
            display.show(Image.YES)
            sleep(1000)

    # ESTADO 1: ASOCIADO, ESPERANDO COMIDA
    elif estado_actual == ESPERANDO_COMIDA:
        display.show(Image.HAPPY)
        
        if msg and msg.tipo == 7 and msg.id_mp == MI_ID_PROPIO:
            estado_actual = COMIDA_LISTA

    # ESTADO 2: ALARMA (COMIDA LISTA)
    elif estado_actual == COMIDA_LISTA:
        # Animación no bloqueante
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
        
        # Apagado remoto (Tipo 8)
        if msg and msg.tipo == 8 and msg.id_mp == MI_ID_PROPIO:
            estado_actual = ESPERANDO_ASOCIACION
            display.show(Image.MEH)
            sleep(1000)
        
        # Apagado manual (Botón A) -> Excepción corregida en documentación "Solución"
        if button_a.was_pressed():
             enviar_mensaje(8, [MI_ID_PROPIO]) # Avisar que me he apagado
             estado_actual = ESPERANDO_ASOCIACION

    # DEBUG: Ver ID
    if button_b.was_pressed():
        display.scroll(str(MI_ID_PROPIO))