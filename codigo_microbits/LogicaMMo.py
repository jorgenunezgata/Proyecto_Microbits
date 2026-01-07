from microbit import *
import radio
import machine

# =========================
# Protocolo básico (compat)
# =========================

MI_ID_PROPIO = 0
_CONTADOR_SECUENCIA = 0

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
    if lista_datos:
        datos_str = ":" + ":".join([str(x) for x in lista_datos])
    paquete = "{}:{}:{}{}".format(tipo, MI_ID_PROPIO, _CONTADOR_SECUENCIA, datos_str)
    radio.send(paquete)

class Mensaje:
    def __init__(self, tipo, id_origen, secuencia, info):
        self.tipo = int(tipo)
        self.id_origen = int(id_origen)
        self.secuencia = int(secuencia)

        self.id_mp = None
        self.id_mme = None
        self.id_mc = None
        self.aceleraciones = []

        # Parse según tus tipos actuales 3-8
        if self.tipo == 3:
            # [id_mp]
            if len(info) >= 1: self.id_mp = info[0]

        elif self.tipo == 4:
            # [id_mme, id_mp, ...z...]
            if len(info) >= 2:
                self.id_mme = info[0]
                self.id_mp = info[1]
                self.aceleraciones = info[2:]

        elif self.tipo == 5:
            # [id_mp, ...z...]
            if len(info) >= 1:
                self.id_mp = info[0]
                self.aceleraciones = info[1:]

        elif self.tipo == 6:
            # [id_mp]
            if len(info) >= 1: self.id_mp = info[0]

        elif self.tipo == 7:
            # [id_mc, id_mp, id_mme]
            if len(info) >= 3:
                self.id_mc = info[0]
                self.id_mp = info[1]
                self.id_mme = info[2]

        elif self.tipo == 8:
            # [id_mp]
            if len(info) >= 1: self.id_mp = info[0]

def recibir_mensaje():
    raw = radio.receive()
    if not raw:
        return None
    try:
        partes = raw.split(":")
        if len(partes) < 3:
            return None

        tipo = int(partes[0])
        origen = int(partes[1])
        sec = int(partes[2])

        info = []
        for d in partes[3:]:
            try:
                info.append(int(d))
            except:
                # si viniera algo no-int, lo guardamos igual
                info.append(d)

        return Mensaje(tipo, origen, sec, info)
    except:
        return None


# =========================
# MMo lógica (match + mesh)
# =========================

GRUPO_RADIO = 7

# Ventana para considerar que 4 y 5 pertenecen al mismo "golpe"
MATCH_WINDOW_MS = 3000

# Umbral de similitud: promedio abs dif
# (lo vas a ajustar: si no matchea nunca -> subir; si matchea mal -> bajar)
SIM_THRESHOLD = 250

# Anti-duplicados (para evitar loops mesh)
MAX_SEEN = 80
seen = []

def seen_key(msg):
    # clave simple; en tu mesh alcanza para evitar duplicados típicos
    return (msg.id_origen, msg.secuencia, msg.tipo)

def already_seen(msg):
    return seen_key(msg) in seen

def mark_seen(msg):
    seen.append(seen_key(msg))
    if len(seen) > MAX_SEEN:
        seen.pop(0)

def now_ms():
    return running_time()

# Buffers de secuencias por id_mp
mp_seq = {}      # id_mp -> (t, seq)
mme_seq = {}     # id_mp -> (t, id_mme, seq)

# Asociaciones confirmadas
mp_to_mme = {}   # id_mp -> id_mme

# MC objetivo para pruebas (lo ajustás al id real de tu MC)
MC_ID = 1111

def similarity(a, b):
    if not a or not b:
        return 10**9
    n = min(len(a), len(b))
    if n == 0:
        return 10**9
    s = 0
    for i in range(n):
        s += abs(a[i] - b[i])
    return s // n

def mesh_forward(msg):
    # Como tu mesa.py, reenviamos "cortos" para no saturar.
    # OJO: reenviar 4/5 (largos) puede congestionar la red.
    if msg.tipo in (3, 6, 7, 8):
        reenviar(msg)

def reenviar(msg):
    if msg.tipo == 3:
        enviar_mensaje(3, [msg.id_mp])
    elif msg.tipo == 6:
        enviar_mensaje(6, [msg.id_mp])
    elif msg.tipo == 7:
        enviar_mensaje(7, [msg.id_mc, msg.id_mp, msg.id_mme])
    elif msg.tipo == 8:
        enviar_mensaje(8, [msg.id_mp])

def log_serial(s):
    print(s)

def try_match(id_mp):
    if id_mp not in mp_seq or id_mp not in mme_seq:
        return

    t_mp, seq_mp = mp_seq[id_mp]
    t_mme, id_mme, seq_mme = mme_seq[id_mp]

    # ventana temporal
    if abs(t_mp - t_mme) > MATCH_WINDOW_MS:
        return

    score = similarity(seq_mp, seq_mme)
    log_serial("MATCH_TRY mp={} mme={} score={} thr={}".format(id_mp, id_mme, score, SIM_THRESHOLD))

    if score <= SIM_THRESHOLD:
        # Confirmar asociación
        mp_to_mme[id_mp] = id_mme
        enviar_mensaje(6, [id_mp])  # MP espera esto 

        log_serial("ASSOC_OK mp={} mme={} score={}".format(id_mp, id_mme, score))
        display.show(Image.YES)
        sleep(300)
        display.show(Image.TARGET)

def cleanup_mp(id_mp):
    mp_seq.pop(id_mp, None)
    mme_seq.pop(id_mp, None)
    if id_mp in mp_to_mme:
        log_serial("ASSOC_CLEAR mp={} mme={}".format(id_mp, mp_to_mme[id_mp]))
        mp_to_mme.pop(id_mp, None)


def main():
    configurar_radio(grupo=GRUPO_RADIO)
    display.scroll("MMO:" + str(MI_ID_PROPIO))
    display.show(Image.TARGET)
    log_serial("MMO_READY id={} grupo={}".format(MI_ID_PROPIO, GRUPO_RADIO))

    while True:
        msg = recibir_mensaje()
        if msg:
            if already_seen(msg):
                continue
            mark_seen(msg)

            # log base
            log_serial("RX tipo={} ori={} seq={} mp={} mme={} mc={} n={}".format(
                msg.tipo, msg.id_origen, msg.secuencia, msg.id_mp, msg.id_mme, msg.id_mc, len(msg.aceleraciones)
            ))

            # mesh forwarding (solo cortos)
            mesh_forward(msg)

            # manejo tipos
            if msg.tipo == 3 and msg.id_mp is not None:
                # MP anunció intención / golpe (según tu MP) 
                display.show("3")
                sleep(100)
                display.show(Image.TARGET)

            elif msg.tipo == 4 and msg.id_mp is not None and msg.id_mme is not None:
                # MMe manda secuencia asociada a ese MP :contentReference[oaicite:10]{index=10}
                mme_seq[msg.id_mp] = (now_ms(), msg.id_mme, msg.aceleraciones)
                try_match(msg.id_mp)

            elif msg.tipo == 5 and msg.id_mp is not None:
                # MP manda secuencia 
                mp_seq[msg.id_mp] = (now_ms(), msg.aceleraciones)
                try_match(msg.id_mp)

            elif msg.tipo == 8 and msg.id_mp is not None:
                # recogido / apagar 
                cleanup_mp(msg.id_mp)

        # ====== Acciones manuales de prueba ======
        # Botón B: simular "pedido listo" -> enviar tipo 7 al MC para algún mp asociado
        if button_b.was_pressed():
            any_mp = None
            for k in mp_to_mme:
                any_mp = k
                break

            if any_mp is None:
                log_serial("SEND7_FAIL reason=no_assoc")
                display.show(Image.NO)
                sleep(250)
                display.show(Image.TARGET)
            else:
                enviar_mensaje(7, [MC_ID, any_mp, mp_to_mme[any_mp]])  # MC espera esto :contentReference[oaicite:13]{index=13}
                log_serial("SEND7 mc={} mp={} mme={}".format(MC_ID, any_mp, mp_to_mme[any_mp]))
                display.show("7")
                sleep(250)
                display.show(Image.TARGET)

        # Botón A: debug (ver cuántas asociaciones hay)
        if button_a.was_pressed():
            log_serial("DEBUG assoc_count={}".format(len(mp_to_mme)))

        sleep(20)

main()
