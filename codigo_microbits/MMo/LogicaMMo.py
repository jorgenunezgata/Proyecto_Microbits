from microbit import *
import radio
import machine

# UART por USB (para recibir comandos del backend)
uart.init(baudrate=115200)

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

        if self.tipo == 3:
            if len(info) >= 1: self.id_mp = info[0]

        elif self.tipo == 4:
            if len(info) >= 2:
                self.id_mme = info[0]
                self.id_mp = info[1]
                self.aceleraciones = info[2:]

        elif self.tipo == 5:
            if len(info) >= 1:
                self.id_mp = info[0]
                self.aceleraciones = info[1:]

        elif self.tipo == 6:
            if len(info) >= 1: self.id_mp = info[0]

        elif self.tipo == 7:
            if len(info) >= 3:
                self.id_mc = info[0]
                self.id_mp = info[1]
                self.id_mme = info[2]

        elif self.tipo == 8:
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
                info.append(d)

        return Mensaje(tipo, origen, sec, info)
    except:
        return None


# =========================
# JSON manual por serial (micro:bit safe)
# =========================

def emit(evt, **fields):
    """
    Imprime 1 línea JSON parseable (sin usar json/ujson).
    """
    s = '{"evt":"%s","src":"MMo","id_mmo":%d' % (evt, MI_ID_PROPIO)
    for k in fields:
        v = fields[k]
        if isinstance(v, str):
            s += ',"%s":"%s"' % (k, v)
        else:
            s += ',"%s":%s' % (k, v)
    s += '}'
    print(s)


# =========================
# MMo lógica (match + mesh)
# =========================

GRUPO_RADIO = 7

# MP y MMe pueden quedar desfasados: ventana amplia
MATCH_WINDOW_MS = 3000

# ⚠️ Nuevo: threshold para score por BLOQUES (4 promedios)
# Ajuste sugerido:
#  - si no matchea nunca: SUBIR (ej 400-700)
#  - si matchea mal: BAJAR (ej 150-250)
SIM_THRESHOLD_BLOCKS = 350

MAX_SEEN = 80
seen = []

def seen_key(msg):
    return (msg.id_origen, msg.secuencia, msg.tipo)

def already_seen(msg):
    return seen_key(msg) in seen

def mark_seen(msg):
    seen.append(seen_key(msg))
    if len(seen) > MAX_SEEN:
        seen.pop(0)

def now_ms():
    return running_time()

# Buffers por id_mp
mp_seq = {}      # id_mp -> (t, seq_list)
mme_seq = {}     # id_mp -> (t, id_mme, seq_list)

# Asociaciones confirmadas
mp_to_mme = {}   # id_mp -> id_mme

MC_ID = 1111

# =========================
# Match robusto por BLOQUES
# =========================

def compress_blocks(seq, blocks=4):
    """
    Reduce una lista a 'blocks' promedios (tolerante a desfase).
    Si seq tiene 12 muestras y blocks=4 -> 4 promedios de 3.
    """
    if not seq:
        return []

    n = len(seq)
    if n < blocks:
        # si viene corto, devolvemos copia (o padding simple)
        return seq[:]

    out = []
    # calculamos cortes por proporción para que funcione aunque n != 12
    for b in range(blocks):
        start = (b * n) // blocks
        end = ((b + 1) * n) // blocks
        if end <= start:
            end = start + 1
        s = 0
        c = 0
        i = start
        while i < end and i < n:
            s += seq[i]
            c += 1
            i += 1
        out.append(s // c if c > 0 else 0)
    return out

def score_blocks(a4, b4):
    """
    Promedio abs dif entre bloques.
    """
    if not a4 or not b4:
        return 10**9
    n = min(len(a4), len(b4))
    if n == 0:
        return 10**9
    s = 0
    for i in range(n):
        s += abs(a4[i] - b4[i])
    return s // n


def mesh_forward(msg):
    # reenviamos solo cortos para no congestionar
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

def try_match(id_mp):
    if id_mp not in mp_seq or id_mp not in mme_seq:
        return

    t_mp, seq_mp = mp_seq[id_mp]
    t_mme, id_mme, seq_mme = mme_seq[id_mp]

    if abs(t_mp - t_mme) > MATCH_WINDOW_MS:
        return

    mp4 = compress_blocks(seq_mp, 4)
    mme4 = compress_blocks(seq_mme, 4)
    score = score_blocks(mp4, mme4)

    emit("MATCH_TRY", id_mp=id_mp, id_mme=id_mme, score=score, thr=SIM_THRESHOLD_BLOCKS)

    # Para debug fino, podés ver los 4 promedios:
    # emit("MATCH_DBG", id_mp=id_mp, mp0=mp4[0], mp1=mp4[1], mp2=mp4[2], mp3=mp4[3],
    #                  mm0=mme4[0], mm1=mme4[1], mm2=mme4[2], mm3=mme4[3])

    if score <= SIM_THRESHOLD_BLOCKS:
        mp_to_mme[id_mp] = id_mme
        enviar_mensaje(6, [id_mp])  # MP espera esto
        emit("ASSOC_OK", id_mp=id_mp, id_mme=id_mme, score=score)

        display.show(Image.YES)
        sleep(300)
        display.show(Image.TARGET)

def cleanup_mp(id_mp):
    mp_seq.pop(id_mp, None)
    mme_seq.pop(id_mp, None)
    if id_mp in mp_to_mme:
        old = mp_to_mme[id_mp]
        mp_to_mme.pop(id_mp, None)
        emit("ASSOC_CLEAR", id_mp=id_mp, id_mme=old)


def handle_usb_command(cmd_str):
    """
    Comandos que vienen del backend por USB:
      CMD:SEND7:id_mc:id_mp:id_mme
    """
    if cmd_str.startswith("CMD:SEND7:"):
        parts = cmd_str.split(":")
        if len(parts) == 5:
            try:
                id_mc = int(parts[2])
                id_mp = int(parts[3])
                id_mme = int(parts[4])

                enviar_mensaje(7, [id_mc, id_mp, id_mme])
                emit("SEND7_CMD_OK", id_mc=id_mc, id_mp=id_mp, id_mme=id_mme)

                display.show("7")
                sleep(250)
                display.show(Image.TARGET)
            except:
                emit("SEND7_CMD_FAIL", reason="bad_args")
        else:
            emit("SEND7_CMD_FAIL", reason="bad_format")


def main():
    configurar_radio(grupo=GRUPO_RADIO)
    display.scroll("MMO:" + str(MI_ID_PROPIO))
    display.show(Image.TARGET)
    emit("MMO_READY", grupo=GRUPO_RADIO)

    while True:
        # 1) RX radio
        msg = recibir_mensaje()
        if msg:
            if already_seen(msg):
                continue
            mark_seen(msg)

            emit(
                "RX",
                tipo=msg.tipo,
                id_origen=msg.id_origen,
                sec=msg.secuencia,
                id_mp=(msg.id_mp if msg.id_mp is not None else -1),
                id_mme=(msg.id_mme if msg.id_mme is not None else -1),
                id_mc=(msg.id_mc if msg.id_mc is not None else -1),
                n=len(msg.aceleraciones)
            )

            mesh_forward(msg)

            if msg.tipo == 4 and msg.id_mp is not None and msg.id_mme is not None:
                mme_seq[msg.id_mp] = (now_ms(), msg.id_mme, msg.aceleraciones)
                try_match(msg.id_mp)

            elif msg.tipo == 5 and msg.id_mp is not None:
                mp_seq[msg.id_mp] = (now_ms(), msg.aceleraciones)
                try_match(msg.id_mp)

            elif msg.tipo == 8 and msg.id_mp is not None:
                cleanup_mp(msg.id_mp)

        # 2) RX USB (comandos desde backend)
        cmd = uart.readline()
        if cmd:
            try:
                cmd_str = cmd.decode("utf-8").strip()
                if cmd_str:
                    handle_usb_command(cmd_str)
            except:
                pass

        # 3) Debug manual
        if button_a.was_pressed():
            emit("DEBUG", assoc_count=len(mp_to_mme))

        if button_b.was_pressed():
            any_mp = None
            for k in mp_to_mme:
                any_mp = k
                break

            if any_mp is None:
                emit("SEND7_FAIL", reason="no_assoc")
                display.show(Image.NO)
                sleep(250)
                display.show(Image.TARGET)
            else:
                enviar_mensaje(7, [MC_ID, any_mp, mp_to_mme[any_mp]])
                emit("SEND7", id_mc=MC_ID, id_mp=any_mp, id_mme=mp_to_mme[any_mp])
                display.show("7")
                sleep(250)
                display.show(Image.TARGET)

        sleep(20)

main()
from microbit import *
import radio
import machine

# UART por USB (para recibir comandos del backend)
uart.init(baudrate=115200)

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

        if self.tipo == 3:
            if len(info) >= 1: self.id_mp = info[0]

        elif self.tipo == 4:
            if len(info) >= 2:
                self.id_mme = info[0]
                self.id_mp = info[1]
                self.aceleraciones = info[2:]

        elif self.tipo == 5:
            if len(info) >= 1:
                self.id_mp = info[0]
                self.aceleraciones = info[1:]

        elif self.tipo == 6:
            if len(info) >= 1: self.id_mp = info[0]

        elif self.tipo == 7:
            if len(info) >= 3:
                self.id_mc = info[0]
                self.id_mp = info[1]
                self.id_mme = info[2]

        elif self.tipo == 8:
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
                info.append(d)

        return Mensaje(tipo, origen, sec, info)
    except:
        return None


# =========================
# JSON manual por serial (micro:bit safe)
# =========================

def emit(evt, **fields):
    """
    Imprime 1 línea JSON parseable (sin usar json/ujson).
    """
    s = '{"evt":"%s","src":"MMo","id_mmo":%d' % (evt, MI_ID_PROPIO)
    for k in fields:
        v = fields[k]
        if isinstance(v, str):
            s += ',"%s":"%s"' % (k, v)
        else:
            s += ',"%s":%s' % (k, v)
    s += '}'
    print(s)


# =========================
# MMo lógica (match + mesh)
# =========================

GRUPO_RADIO = 7

# MP y MMe pueden quedar desfasados: ventana amplia
MATCH_WINDOW_MS = 3000

# ⚠️ Nuevo: threshold para score por BLOQUES (4 promedios)
# Ajuste sugerido:
#  - si no matchea nunca: SUBIR (ej 400-700)
#  - si matchea mal: BAJAR (ej 150-250)
SIM_THRESHOLD_BLOCKS = 350

MAX_SEEN = 80
seen = []

def seen_key(msg):
    return (msg.id_origen, msg.secuencia, msg.tipo)

def already_seen(msg):
    return seen_key(msg) in seen

def mark_seen(msg):
    seen.append(seen_key(msg))
    if len(seen) > MAX_SEEN:
        seen.pop(0)

def now_ms():
    return running_time()

# Buffers por id_mp
mp_seq = {}      # id_mp -> (t, seq_list)
mme_seq = {}     # id_mp -> (t, id_mme, seq_list)

# Asociaciones confirmadas
mp_to_mme = {}   # id_mp -> id_mme

MC_ID = 1111

# =========================
# Match robusto por BLOQUES
# =========================

def compress_blocks(seq, blocks=4):
    """
    Reduce una lista a 'blocks' promedios (tolerante a desfase).
    Si seq tiene 12 muestras y blocks=4 -> 4 promedios de 3.
    """
    if not seq:
        return []

    n = len(seq)
    if n < blocks:
        # si viene corto, devolvemos copia (o padding simple)
        return seq[:]

    out = []
    # calculamos cortes por proporción para que funcione aunque n != 12
    for b in range(blocks):
        start = (b * n) // blocks
        end = ((b + 1) * n) // blocks
        if end <= start:
            end = start + 1
        s = 0
        c = 0
        i = start
        while i < end and i < n:
            s += seq[i]
            c += 1
            i += 1
        out.append(s // c if c > 0 else 0)
    return out

def score_blocks(a4, b4):
    """
    Promedio abs dif entre bloques.
    """
    if not a4 or not b4:
        return 10**9
    n = min(len(a4), len(b4))
    if n == 0:
        return 10**9
    s = 0
    for i in range(n):
        s += abs(a4[i] - b4[i])
    return s // n


def mesh_forward(msg):
    # reenviamos solo cortos para no congestionar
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

def try_match(id_mp):
    if id_mp not in mp_seq or id_mp not in mme_seq:
        return

    t_mp, seq_mp = mp_seq[id_mp]
    t_mme, id_mme, seq_mme = mme_seq[id_mp]

    if abs(t_mp - t_mme) > MATCH_WINDOW_MS:
        return

    mp4 = compress_blocks(seq_mp, 4)
    mme4 = compress_blocks(seq_mme, 4)
    score = score_blocks(mp4, mme4)

    emit("MATCH_TRY", id_mp=id_mp, id_mme=id_mme, score=score, thr=SIM_THRESHOLD_BLOCKS)

    # Para debug fino, podés ver los 4 promedios:
    # emit("MATCH_DBG", id_mp=id_mp, mp0=mp4[0], mp1=mp4[1], mp2=mp4[2], mp3=mp4[3],
    #                  mm0=mme4[0], mm1=mme4[1], mm2=mme4[2], mm3=mme4[3])

    if score <= SIM_THRESHOLD_BLOCKS:
        mp_to_mme[id_mp] = id_mme
        enviar_mensaje(6, [id_mp])  # MP espera esto
        emit("ASSOC_OK", id_mp=id_mp, id_mme=id_mme, score=score)

        display.show(Image.YES)
        sleep(300)
        display.show(Image.TARGET)

def cleanup_mp(id_mp):
    mp_seq.pop(id_mp, None)
    mme_seq.pop(id_mp, None)
    if id_mp in mp_to_mme:
        old = mp_to_mme[id_mp]
        mp_to_mme.pop(id_mp, None)
        emit("ASSOC_CLEAR", id_mp=id_mp, id_mme=old)


def handle_usb_command(cmd_str):
    """
    Comandos que vienen del backend por USB:
      CMD:SEND7:id_mc:id_mp:id_mme
    """
    if cmd_str.startswith("CMD:SEND7:"):
        parts = cmd_str.split(":")
        if len(parts) == 5:
            try:
                id_mc = int(parts[2])
                id_mp = int(parts[3])
                id_mme = int(parts[4])

                enviar_mensaje(7, [id_mc, id_mp, id_mme])
                emit("SEND7_CMD_OK", id_mc=id_mc, id_mp=id_mp, id_mme=id_mme)

                display.show("7")
                sleep(250)
                display.show(Image.TARGET)
            except:
                emit("SEND7_CMD_FAIL", reason="bad_args")
        else:
            emit("SEND7_CMD_FAIL", reason="bad_format")


def main():
    configurar_radio(grupo=GRUPO_RADIO)
    display.scroll("MMO:" + str(MI_ID_PROPIO))
    display.show(Image.TARGET)
    emit("MMO_READY", grupo=GRUPO_RADIO)

    while True:
        # 1) RX radio
        msg = recibir_mensaje()
        if msg:
            if already_seen(msg):
                continue
            mark_seen(msg)

            emit(
                "RX",
                tipo=msg.tipo,
                id_origen=msg.id_origen,
                sec=msg.secuencia,
                id_mp=(msg.id_mp if msg.id_mp is not None else -1),
                id_mme=(msg.id_mme if msg.id_mme is not None else -1),
                id_mc=(msg.id_mc if msg.id_mc is not None else -1),
                n=len(msg.aceleraciones)
            )

            mesh_forward(msg)

            if msg.tipo == 4 and msg.id_mp is not None and msg.id_mme is not None:
                mme_seq[msg.id_mp] = (now_ms(), msg.id_mme, msg.aceleraciones)
                try_match(msg.id_mp)

            elif msg.tipo == 5 and msg.id_mp is not None:
                mp_seq[msg.id_mp] = (now_ms(), msg.aceleraciones)
                try_match(msg.id_mp)

            elif msg.tipo == 8 and msg.id_mp is not None:
                cleanup_mp(msg.id_mp)

        # 2) RX USB (comandos desde backend)
        cmd = uart.readline()
        if cmd:
            try:
                cmd_str = cmd.decode("utf-8").strip()
                if cmd_str:
                    handle_usb_command(cmd_str)
            except:
                pass

        # 3) Debug manual
        if button_a.was_pressed():
            emit("DEBUG", assoc_count=len(mp_to_mme))

        if button_b.was_pressed():
            any_mp = None
            for k in mp_to_mme:
                any_mp = k
                break

            if any_mp is None:
                emit("SEND7_FAIL", reason="no_assoc")
                display.show(Image.NO)
                sleep(250)
                display.show(Image.TARGET)
            else:
                enviar_mensaje(7, [MC_ID, any_mp, mp_to_mme[any_mp]])
                emit("SEND7", id_mc=MC_ID, id_mp=any_mp, id_mme=mp_to_mme[any_mp])
                display.show("7")
                sleep(250)
                display.show(Image.TARGET)

        sleep(20)

main()
