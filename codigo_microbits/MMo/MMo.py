from microbit import *
import radio
import machine

# UART por USB
uart.init(baudrate=115200)

MI_ID_PROPIO = 0
_CONTADOR_SECUENCIA = 0

# --- GESTIÓN DE MEMORIA ---
MAX_HISTORIAL = 20
historial = []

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
    # Nos añadimos al historial para no procesar nuestros propios ecos
    historial.append((tipo, MI_ID_PROPIO, _CONTADOR_SECUENCIA))

class Mensaje:
    def __init__(self, tipo, id_origen, secuencia, info):
        self.tipo = int(tipo); self.id_origen = int(id_origen); self.secuencia = int(secuencia)
        self.id_mp = None; self.id_mme = None; self.id_mc = None; self.aceleraciones = []
        try:
            if self.tipo == 3:
                if len(info) >= 1: self.id_mp = info[0]
            elif self.tipo == 4:
                if len(info) >= 2:
                    self.id_mme = info[0]; self.id_mp = info[1]; self.aceleraciones = info[2:]
            elif self.tipo == 5:
                if len(info) >= 1:
                    self.id_mp = info[0]; self.aceleraciones = info[1:]
            elif self.tipo == 6:
                if len(info) >= 1: self.id_mp = info[0]
            elif self.tipo == 7:
                if len(info) >= 3:
                    self.id_mc = info[0]; self.id_mp = info[1]; self.id_mme = info[2]
            elif self.tipo == 8:
                if len(info) >= 1: self.id_mp = info[0]
        except: pass

def parsear_raw(paquete_raw):
    try:
        partes = paquete_raw.split(":")
        if len(partes) < 3: return None
        tipo = int(partes[0]); origen = int(partes[1]); sec = int(partes[2])
        info = []
        if len(partes) > 3:
            for d in partes[3:]:
                try: info.append(int(d))
                except: info.append(d)
        return Mensaje(tipo, origen, sec, info)
    except: return None

def emit(evt, **fields):
    s = '{"evt":"%s","src":"MMo","id_mmo":%d' % (evt, MI_ID_PROPIO)
    for k in fields:
        v = fields[k]
        if isinstance(v, str): s += ',"%s":"%s"' % (k, v)
        else: s += ',"%s":%s' % (k, v)
    s += '}'
    print(s)

# --- LÓGICA MATCH ---
GRUPO_RADIO = 7
MATCH_WINDOW_MS = 3000
SIM_THRESHOLD_BLOCKS = 2000

def now_ms(): return running_time()

mp_seq = {}     
mme_seq = {}    
mp_to_mme = {}  

def compress_blocks(seq, blocks=4):
    if not seq: return []
    n = len(seq)
    if n < blocks: return seq[:]
    out = []
    for b in range(blocks):
        start = (b * n) // blocks
        end = ((b + 1) * n) // blocks
        if end <= start: end = start + 1
        s = 0; c = 0; i = start
        while i < end and i < n:
            s += seq[i]; c += 1; i += 1
        out.append(s // c if c > 0 else 0)
    return out

def score_blocks(a4, b4):
    if not a4 or not b4: return 10**9
    n = min(len(a4), len(b4))
    if n == 0: return 10**9
    s = 0
    for i in range(n): s += abs(a4[i] - b4[i])
    return s // n

def try_match(id_mp):
    if id_mp not in mp_seq or id_mp not in mme_seq: return
    t_mp, seq_mp = mp_seq[id_mp]
    t_mme, id_mme, seq_mme = mme_seq[id_mp]
    
    # Si ha pasado mucho tiempo entre una señal y otra, descartar
    if abs(t_mp - t_mme) > MATCH_WINDOW_MS: return

    mp4 = compress_blocks(seq_mp, 4)
    mme4 = compress_blocks(seq_mme, 4)
    score = score_blocks(mp4, mme4)
    emit("MATCH_TRY", id_mp=id_mp, id_mme=id_mme, score=score, thr=SIM_THRESHOLD_BLOCKS)

    if score <= SIM_THRESHOLD_BLOCKS:
        mp_to_mme[id_mp] = id_mme
        # Enviamos confirmación (Tipo 6) al MP
        enviar_mensaje(6, [id_mp])
        emit("ASSOC_OK", id_mp=id_mp, id_mme=id_mme, score=score)
        display.show(Image.YES); sleep(300); display.show(Image.TARGET)

def cleanup_mp(id_mp):
    mp_seq.pop(id_mp, None); mme_seq.pop(id_mp, None)
    if id_mp in mp_to_mme:
        old = mp_to_mme[id_mp]
        mp_to_mme.pop(id_mp, None)
        emit("ASSOC_CLEAR", id_mp=id_mp, id_mme=old)

# En MMo.py

def handle_usb_command(cmd_str):
    if not cmd_str.startswith("CMD:SEND7:"): return
    parts = cmd_str.split(":")
    
    # CAMBIO: Ahora esperamos 6 partes (CMD, SEND7, MC, MP, MESA, PEDIDO)
    if len(parts) != 6:
        emit("DEBUG_FAIL", reason="length_error", len=len(parts))
        return

    try:
        id_mc = int(parts[2])
        id_mp = int(parts[3]) 
        id_mme = int(parts[4])
        num_pedido = int(parts[5]) # <--- NUEVO DATO

        # Enviamos Tipo 7 con 4 datos: [MC, MP, MESA, PEDIDO]
        enviar_mensaje(7, [id_mc, id_mp, id_mme, num_pedido])
        
        emit("SEND7_CMD_OK", target=id_mp)
        display.show("7"); sleep(500); display.show(Image.TARGET)
    except Exception as e:
        emit("SEND7_EXCEPTION", error=str(e))

def main():
    configurar_radio(grupo=GRUPO_RADIO)
    display.scroll("MMO:" + str(MI_ID_PROPIO))
    display.show(Image.TARGET)
    emit("MMO_READY", grupo=GRUPO_RADIO)

    while True:
        # 1. RECEPCIÓN RAW
        msg_raw = radio.receive()
        
        if msg_raw:
            msg = parsear_raw(msg_raw)
            if msg:
                # 2. FILTRO DE ECO Y DUPLICADOS
                # Si soy yo mismo el origen, ignorar
                if msg.id_origen != MI_ID_PROPIO:
                    
                    clave = (msg.tipo, msg.id_origen, msg.secuencia)
                    
                    # Si ya lo vi, no hago NADA (ni reenvío, ni emito al PC)
                    if clave not in historial:
                        historial.append(clave)
                        if len(historial) > MAX_HISTORIAL: historial.pop(0)

                        # A) ENVIAR A PC (JSON)
                        emit("RX", tipo=msg.tipo, id_origen=msg.id_origen, sec=msg.secuencia,
                             id_mp=(msg.id_mp if msg.id_mp is not None else -1),
                             id_mme=(msg.id_mme if msg.id_mme is not None else -1),
                             n=len(msg.aceleraciones))

                        # B) LÓGICA INTERNA (MATCH)
                        if msg.tipo == 4 and msg.id_mp is not None and msg.id_mme is not None:
                            mme_seq[msg.id_mp] = (now_ms(), msg.id_mme, msg.aceleraciones)
                            try_match(msg.id_mp)
                        elif msg.tipo == 5 and msg.id_mp is not None:
                            mp_seq[msg.id_mp] = (now_ms(), msg.aceleraciones)
                            try_match(msg.id_mp)
                        elif msg.tipo == 8 and msg.id_mp is not None:
                            cleanup_mp(msg.id_mp)

                        # C) REENVÍO (MESH)
                        # El MMo ayuda a propagar mensajes importantes si es necesario
                        should_forward = False
                        if msg.tipo in (6, 7, 8): should_forward = True
                        
                        if should_forward:
                            radio.send(msg_raw)

        # 3. LECTURA USB
        if uart.any():
            display.set_pixel(0,0,9) 
            cmd = uart.readline()
            if cmd:
                try:
                    cmd_str = cmd.decode("utf-8").strip()
                    if cmd_str:
                        # Eco de depuración opcional
                        # print("DEBUG_USB_RX: " + cmd_str)
                        handle_usb_command(cmd_str)
                except Exception as e:
                    print("DEBUG_USB_ERR: " + str(e))
            sleep(50)
            display.set_pixel(0,0,0)

        if button_a.was_pressed(): emit("DEBUG", assoc_count=len(mp_to_mme))
        sleep(20)

main()