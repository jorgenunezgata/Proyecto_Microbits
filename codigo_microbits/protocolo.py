import radio
import machine

# ==============================================================================
# MÓDULO DE COMUNICACIÓN - PROTOCOLO MICROBITS
# ==============================================================================

# Variables internas del protocolo
MI_ID_PROPIO = 0
_CONTADOR_SECUENCIA = 0

def obtener_id_unico():
    """Genera un ID único basado en el hardware del micro:bit."""
    id_bytes = machine.unique_id()
    val = int.from_bytes(id_bytes, "big")
    return val % 10000

class Mensaje:
    """
    Objeto que representa un mensaje recibido.
    Desempaqueta automáticamente la información en atributos (.id_mp, .aceleraciones, etc.)
    dependiendo del TIPO de mensaje (según documentación).
    """
    def __init__(self, tipo, id_origen, secuencia, info):
        self.tipo = int(tipo)
        self.id_origen = int(id_origen)
        self.secuencia = int(secuencia)

        # Atributos vacíos por defecto
        self.id_mp = None
        self.id_mme = None
        self.id_mc = None
        self.aceleraciones = []

        # Lógica de asignación según el Tipo
        try:
            if self.tipo == 3: # QUIERO ASOCIARME
                if len(info) >= 1: self.id_mp = info[0]

            elif self.tipo == 4: # ACELERACIÓN MME
                # Info llega como: [ID MMe, ID MP, dato1, dato2...]
                if len(info) >= 2:
                    self.id_mme = info[0]
                    self.id_mp = info[1]
                    self.aceleraciones = info[2:] # El resto es la secuencia

            elif self.tipo == 5: # ACELERACIÓN MP
                # Info llega como: [ID MP, dato1, dato2...]
                if len(info) >= 1:
                    self.id_mp = info[0]
                    self.aceleraciones = info[1:] # El resto es la secuencia

            elif self.tipo == 6: # MP MME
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
    Inicializa la radio, genera el ID único y configura el soporte para mensajes largos.
    """
    global MI_ID_PROPIO
    MI_ID_PROPIO = obtener_id_unico()
    radio.on()
    # length=251 permite enviar la secuencia larga de aceleraciones sin cortes
    radio.config(group=grupo, length=251)

def enviar_mensaje(tipo, lista_datos=[]):
    """
    Empaqueta y envía un mensaje.
    Ejemplo: enviar_mensaje(3, [mi_id])
    Automáticamente añade: ID Origen y Número de Secuencia.
    """
    global _CONTADOR_SECUENCIA
    _CONTADOR_SECUENCIA += 1

    datos_str = ""
    if len(lista_datos) > 0:
        datos_str = ":" + ":".join([str(x) for x in lista_datos])

    # Formato: TIPO : ORIGEN : SECUENCIA : DATOS
    paquete = "{}:{}:{}{}".format(tipo, MI_ID_PROPIO, _CONTADOR_SECUENCIA, datos_str)
    radio.send(paquete)

def recibir_mensaje():
    """
    Intenta recibir un mensaje.
    Retorna: Un objeto 'Mensaje' con atributos accesibles, o None.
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
                    try: info.append(int(d)) # Intentar convertir a numero
                    except: info.append(d)   # Si no, dejar como texto

            return Mensaje(tipo, origen, secuencia, info)
        except:
            return None
    return None

# ==============================================================================
# FIN DEL MÓDULO DE COMUNICACIÓN
# ==============================================================================
