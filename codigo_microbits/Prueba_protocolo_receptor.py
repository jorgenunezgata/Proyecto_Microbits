from microbit import *
import radio
import machine

# --- PROTOCOLO (Con length=251 y Clase Inteligente) ---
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
            elif self.tipo == 4: # ACEL MME
                if len(info) >= 2:
                    self.id_mme = info[0]
                    self.id_mp = info[1]
                    self.aceleraciones = info[2:]
            elif self.tipo == 5: # ACEL MP
                if len(info) >= 1:
                    self.id_mp = info[0]
                    self.aceleraciones = info[1:]
            elif self.tipo == 6: # MP MME
                if len(info) >= 1: self.id_mp = info[0]
            elif self.tipo == 7: # RECOGER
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
    radio.config(group=grupo, length=251) # <--- CORRECCIÓN IMPORTANTE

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

# --- PROGRAMA RECEPTOR UNIVERSAL ---
configurar_radio(grupo=7)
display.show(Image.TARGET)
print("--- RECEPTOR UNIVERSAL LISTO ---")

while True:
    msg = recibir_mensaje()

    if msg:
        display.show(str(msg.tipo))
        print("\n[RECIBIDO] TIPO:", msg.tipo)
        print(" > Origen:", msg.id_origen, "| Seq:", msg.secuencia)

        # DESGLOSE SEGÚN TIPO
        if msg.tipo == 3:
            print(" > [3] QUIERO ASOCIARME. ID MP:", msg.id_mp)

        elif msg.tipo == 4:
            print(" > [4] INFO MESA (MMe). Mesa:", msg.id_mme, " Pedido:", msg.id_mp)
            print(" > Datos Aceleración:", msg.aceleraciones)

        elif msg.tipo == 5:
            print(" > [5] INFO PEDIDO (MP). Pedido:", msg.id_mp)
            print(" > Datos Aceleración:", msg.aceleraciones)

        elif msg.tipo == 6:
            print(" > [6] CONFIRMACIÓN ASOCIACIÓN. ID MP:", msg.id_mp)

        elif msg.tipo == 7:
            print(" > [7] RECOGER PEDIDO.")
            print("   Camarero (MC):", msg.id_mc)
            print("   Pedido (MP):", msg.id_mp)
            print("   Mesa (MMe):", msg.id_mme)

        elif msg.tipo == 8:
            print(" > [8] PEDIDO RECOGIDO. ID MP:", msg.id_mp)

        print("-" * 30)
        sleep(500)
        display.clear()
