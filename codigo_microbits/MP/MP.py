from microbit import *
import radio
import machine
import music

MI_ID_PROPIO = 0 
_CONTADOR_SECUENCIA = 0

# --- GESTIÓN DE MEMORIA ---
MAX_HISTORIAL = 20
historial = []

# Estados
ESPERANDO_ASOCIACION = 0
ESPERANDO_COMIDA = 1
COMIDA_LISTA = 2

estado_actual = ESPERANDO_ASOCIACION
esperando_confirmacion = False
tiempo_inicio_asociacion = 0
aviso_contacto_mostrado = False

# Configuración
SAMPLE_MS = 80
WINDOW_MS = 960
MAX_SAMPLES = WINDOW_MS // SAMPLE_MS
UMBRAL_GOLPE = 1100 

def obtener_id_unico():
    b = machine.unique_id()
    val = int.from_bytes(b, "big") 
    return val % 10000 

def configurar_radio(grupo=7):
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
    
    # Construimos el paquete
    paquete = "{}:{}:{}{}".format(tipo, MI_ID_PROPIO, _CONTADOR_SECUENCIA, datos_str)
    radio.send(paquete)
    
    # CORRECCIÓN: Nos añadimos al historial para no procesar nuestro propio eco si rebota
    try:
        historial.append((tipo, MI_ID_PROPIO, _CONTADOR_SECUENCIA))
        if len(historial) > MAX_HISTORIAL: historial.pop(0)
    except: pass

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
    # 1. RECIBIMOS EL PAQUETE CRUDO (RAW)
    msg_raw = radio.receive()
    
    if msg_raw:
        try:
            partes = msg_raw.split(":")
            if len(partes) >= 3:
                tipo = int(partes[0])
                origen = int(partes[1])
                sec = int(partes[2])
                
                # CORRECCIÓN: Si el mensaje lo envié yo mismo, lo ignoro totalmente
                if origen != MI_ID_PROPIO:
                    
                    clave = (tipo, origen, sec)
                    if clave not in historial:
                        historial.append(clave)
                        if len(historial) > MAX_HISTORIAL: historial.pop(0)
                        
                        mensaje_para_mi = False
                        
                        # --- LÓGICA DE PROCESAMIENTO ---
                        if tipo == 6: # Confirmación Asociación
                            if len(partes) > 3 and int(partes[3]) == MI_ID_PROPIO:
                                mensaje_para_mi = True
                                if estado_actual == ESPERANDO_ASOCIACION:
                                    estado_actual = ESPERANDO_COMIDA
                                    esperando_confirmacion = False
                                    display.show(Image.YES)
                                    sleep(1000)

                        elif tipo == 7: # Pedido Listo
                            # Estructura: 7:ORIGEN:SEC:ID_MC:ID_MP:ID_MME
                            # ID_MP está en index 4
                            if len(partes) >= 5 and int(partes[4]) == MI_ID_PROPIO:
                                mensaje_para_mi = True
                                if estado_actual == ESPERANDO_COMIDA:
                                    estado_actual = COMIDA_LISTA
                                    display.scroll("LISTO!")
                                    try: music.play(music.POWER_UP, wait=False)
                                    except: pass
                        
                        elif tipo == 8: # Apagado remoto
                            # Estructura: 8:ORIGEN:SEC:ID_MP
                            if len(partes) > 3 and int(partes[3]) == MI_ID_PROPIO:
                                mensaje_para_mi = True
                                # Solo actuamos si NO estamos ya reseteados
                                if estado_actual != ESPERANDO_ASOCIACION:
                                    estado_actual = ESPERANDO_ASOCIACION
                                    display.show("R")
                                    sleep(1000)

                        # --- LÓGICA MESH (CORREGIDA) ---
                        # Si no es para mí, y es un tipo importante, lo reenvío tal cual llegó.
                        if not mensaje_para_mi and tipo in (4, 6, 7, 8):
                            radio.send(msg_raw)

        except Exception as e:
            pass

    # --- MÁQUINA DE ESTADOS ---
    if estado_actual == ESPERANDO_ASOCIACION:
        if esperando_confirmacion:
            delta = running_time() - tiempo_inicio_asociacion
            if delta > 60000:
                if not aviso_contacto_mostrado:
                    display.scroll("AYUDA")
                    aviso_contacto_mostrado = True; esperando_confirmacion = False 
            elif delta > 30000: display.show(Image.SAD)
            else: display.show(Image.CLOCK12)
        else:
            display.show(Image.MUSIC_QUAVER)
            fuerza = accelerometer.get_strength()
            boton_a = button_a.was_pressed()
            
            if fuerza > UMBRAL_GOLPE or boton_a:
                if boton_a: display.show("A")
                
                # Ráfaga inicial
                for _ in range(3):
                    enviar_mensaje(3, [MI_ID_PROPIO])
                    sleep(10) 
                
                sleep(100)
                mis_datos = capturar_aceleraciones()
                
                # Enviamos datos de vibración
                enviar_mensaje(5, [MI_ID_PROPIO] + mis_datos)
                sleep(20)
                enviar_mensaje(5, [MI_ID_PROPIO] + mis_datos)
                
                tiempo_inicio_asociacion = running_time()
                esperando_confirmacion = True
                aviso_contacto_mostrado = False

    elif estado_actual == ESPERANDO_COMIDA:
        display.show(Image.HAPPY)
        if button_a.was_pressed():
            display.scroll("RESET")
            estado_actual = ESPERANDO_ASOCIACION
            esperando_confirmacion = False

    elif estado_actual == COMIDA_LISTA:
        now = running_time()
        if now - ultimo_blink > 300:
            blink_state = not blink_state
            ultimo_blink = now
            if blink_state:
                display.show(Image.DIAMOND)
                try: pin0.write_digital(1)
                except: pass
                try: music.pitch(880, 100, wait=False)
                except: pass
            else:
                display.show(Image.DIAMOND_SMALL)
                try: pin0.write_digital(0)
                except: pass

        # --- APAGADO MANUAL (Botón A) ---
        if button_a.was_pressed():
             display.show(Image.YES) 
             try: pin0.write_digital(0)
             except: pass
             
             # Enviar mensaje DE APAGADO (Tipo 8)
             enviar_mensaje(8, [MI_ID_PROPIO])
             
             sleep(500)
             display.clear()
             estado_actual = ESPERANDO_ASOCIACION
             sleep(500)