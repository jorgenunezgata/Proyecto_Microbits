from microbit import *
import radio
import machine

# --- PROTOCOLO (Mismo bloque) ---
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
        # En el emisor no necesitamos desempaquetar, ahorramos código

def configurar_radio(grupo=1):
    global MI_ID_PROPIO
    MI_ID_PROPIO = obtener_id_unico()
    radio.on()
    radio.config(group=grupo, length=251) # <--- CORRECCIÓN IMPORTANTE

def enviar_mensaje(tipo, lista_datos=[]):
    global _CONTADOR_SECUENCIA
    _CONTADOR_SECUENCIA += 1
    datos_str = ""
    if len(lista_datos) > 0:
        datos_str = ":" + ":".join([str(x) for x in lista_datos])
    paquete = "{}:{}:{}{}".format(tipo, MI_ID_PROPIO, _CONTADOR_SECUENCIA, datos_str)
    radio.send(paquete)

# --- FUNCIÓN DE CAPTURA REAL ---
def obtener_secuencia_aceleraciones(duracion_ms=1000, muestras=8):
    datos = []
    pausa = int(duracion_ms / muestras)
    display.show(Image.SQUARE_SMALL)
    for i in range(muestras):
        datos.extend([accelerometer.get_x(), accelerometer.get_y(), accelerometer.get_z()])
        sleep(pausa)
    display.clear()
    return datos

# --- PROGRAMA EMISOR MENU ---
configurar_radio(grupo=7)
modo_actual = 3 # Empezamos en el tipo 3
display.show(str(modo_actual))

while True:
    # BOTÓN A: CAMBIAR TIPO DE MENSAJE (Menú Circular 3 -> 8)
    if button_a.was_pressed():
        modo_actual += 1
        if modo_actual > 8:
            modo_actual = 3
        display.show(str(modo_actual))

    # BOTÓN B: ENVIAR EL TIPO SELECCIONADO
    if button_b.was_pressed():
        display.show(Image.ARROW_N)

        if modo_actual == 3: # QUIERO ASOCIARME
            # Info: [ID MP]
            enviar_mensaje(3, [MI_ID_PROPIO])

        elif modo_actual == 4: # ACEL MME (Simulamos ser una Mesa)
            # Info: [ID Mesa, ID MP, lista_aceleraciones...]
            # Simulamos datos: Mesa 20, MP 10, y una lista inventada
            datos_simulados = [20, 10, 100, 200, 300, 400, 500, 600]
            enviar_mensaje(4, datos_simulados)

        elif modo_actual == 5: # ACEL MP (Real)
            # Info: [ID MP, lista_aceleraciones_reales...]
            secuencia = obtener_secuencia_aceleraciones() # Mide de verdad
            enviar_mensaje(5, [MI_ID_PROPIO] + secuencia)

        elif modo_actual == 6: # MP MME (Confirmación)
            # Info: [ID MP]
            enviar_mensaje(6, [MI_ID_PROPIO])

        elif modo_actual == 7: # RECOGER PEDIDO (Simulamos ser Mostrador)
            # Info: [ID Camarero, ID MP, ID Mesa]
            enviar_mensaje(7, [99, MI_ID_PROPIO, 50])

        elif modo_actual == 8: # RECOGIDO
            # Info: [ID MP]
            enviar_mensaje(8, [MI_ID_PROPIO])

        sleep(500)
        display.show(str(modo_actual)) # Vuelve a mostrar el número del menú
