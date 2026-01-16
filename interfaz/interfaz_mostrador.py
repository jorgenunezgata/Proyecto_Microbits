from graphics import *
import time
import requests

# --------------------------
# Config API
# --------------------------
API_BASE = "http://127.0.0.1:5000"
CANT_MESAS = 10

# --------------------------
# Modelo UI (solo para dibujar)
# --------------------------
class Mesa:
    def __init__(self, mesa_id: int):
        self.mesa_id = mesa_id
        self.ocupada = False
        self.numero_pedido = None
        self.id_mp = None
        self.id_mme = mesa_id  # por defecto


# --------------------------
# HTTP helpers
# --------------------------
def api_get(path: str):
    url = API_BASE + path
    r = requests.get(url, timeout=3)
    r.raise_for_status()
    return r.json()

def api_post(path: str, payload: dict):
    url = API_BASE + path
    r = requests.post(url, json=payload, timeout=3)
    # Si backend devuelve 4xx/5xx, acá explota y lo atrapamos
    r.raise_for_status()
    return r.json()

# --------------------------
# Dibujo
# --------------------------
def dibujar_mesa(win, x, y, ancho, alto, mesa: Mesa):
    rect = Rectangle(Point(x, y), Point(x + ancho, y + alto))
    rect.setOutline("black")
    rect.setWidth(2)
    rect.setFill("green")

    texto = Text(Point(x + ancho / 2, y + alto / 2), f"Mesa {mesa.mesa_id}\nLibre")
    texto.setSize(10)

    rect.draw(win)
    texto.draw(win)
    return rect, texto

def actualizar_vista_mesa(rect, texto: Text, mesa: Mesa):
    if mesa.ocupada:
        rect.setFill("red")
        if mesa.numero_pedido is not None:
            texto.setText(f"Mesa {mesa.mesa_id}\nPedido {mesa.numero_pedido}")
        else:
            texto.setText(f"Mesa {mesa.mesa_id}\nOcupada")
    else:
        rect.setFill("green")
        texto.setText(f"Mesa {mesa.mesa_id}\nLibre")

def dibujar_boton(win, x1, y1, x2, y2, etiqueta):
    rect = Rectangle(Point(x1, y1), Point(x2, y2))
    rect.setFill("lightgray")
    rect.setOutline("black")
    rect.draw(win)

    texto = Text(Point((x1 + x2) / 2, (y1 + y2) / 2), etiqueta)
    texto.setSize(10)
    texto.draw(win)

    return rect

def click_en_rectangulo(p, rect):
    if p is None:
        return False
    x = p.getX()
    y = p.getY()
    p1 = rect.getP1()
    p2 = rect.getP2()
    return (p1.getX() <= x <= p2.getX()) and (p1.getY() <= y <= p2.getY())

def pedir_cadena(win: GraphWin, prompt: str, estado_texto: Text, solo_numeros: bool = False):
    estado_texto.setText(prompt)

    x1, y1, x2, y2 = 250, 460, 650, 500
    cuadro = Rectangle(Point(x1, y1), Point(x2, y2))
    cuadro.setFill("white")
    cuadro.setOutline("black")
    cuadro.draw(win)

    texto_input = Text(Point((x1 + x2) / 2, (y1 + y2) / 2), "")
    texto_input.setSize(12)
    texto_input.draw(win)

    buffer = ""

    while True:
        try:
            key = win.getKey()
        except GraphicsError:
            buffer = ""
            break

        if key == "Return":
            break
        elif key == "BackSpace":
            buffer = buffer[:-1]
        elif len(key) == 1:
            if solo_numeros:
                if key.isdigit():
                    buffer += key
            else:
                buffer += key

        texto_input.setText(buffer)

    cuadro.undraw()
    texto_input.undraw()
    estado_texto.setText("Estado: listo")
    return buffer.strip()

# --------------------------
# Sync UI con backend
# --------------------------
def sync_tables_from_backend(mesas_locales, mesas_dibujadas, estado_texto):
    """
    Trae GET /tables y actualiza lo dibujado.
    """
    try:
        data = api_get("/tables")
        for t in data.get("tables", []):
            table_id = int(t["table_id"])
            if table_id in mesas_dibujadas:
                mesa, rect, texto = mesas_dibujadas[table_id]
                mesa.ocupada = bool(t["occupied"])
                mesa.numero_pedido = t.get("order_number", None)
                mesa.id_mp = t.get("id_mp", None)
                mesa.id_mme = t.get("id_mme", mesa.id_mme)
                actualizar_vista_mesa(rect, texto, mesa)
        estado_texto.setText("Estado: sincronizado con backend")
        print("SYNC OK")
    except Exception as e:
        print("SYNC ERROR:", e)
        estado_texto.setText("Estado: error al sincronizar (backend?)")

# --------------------------
# Main UI
# --------------------------
def main():
    win = GraphWin("Gestión de Mesas - Restaurante", 900, 520)
    win.setBackground("white")

    # Mesas locales (solo para dibujar)
    mesas = [Mesa(i + 1) for i in range(CANT_MESAS)]

    # Dibujo de mesas en grilla
    ancho_mesa = 120
    alto_mesa = 70
    margen_x = 40
    margen_y = 40
    espacio_x = 20
    espacio_y = 20

    mesas_dibujadas = {}
    for i, mesa in enumerate(mesas):
        fila = i // 5
        col = i % 5
        x = margen_x + col * (ancho_mesa + espacio_x)
        y = margen_y + fila * (alto_mesa + espacio_y)
        rect, texto = dibujar_mesa(win, x, y, ancho_mesa, alto_mesa, mesa)
        mesas_dibujadas[mesa.mesa_id] = (mesa, rect, texto)

    # Botones
    boton_ocupar = dibujar_boton(win, 30, 360, 190, 400, "OCUPAR MESA")
    boton_liberar = dibujar_boton(win, 210, 360, 370, 400, "LIBERAR MESA")
    boton_proceso = dibujar_boton(win, 390, 360, 620, 400, "PROCESO (pedido->MP)")
    boton_detectar = dibujar_boton(win, 640, 360, 870, 400, "SIMULAR DETECCIÓN")
    boton_ready = dibujar_boton(win, 30, 410, 250, 450, "PEDIDO LISTO (cocina)")
    boton_sync = dibujar_boton(win, 270, 410, 450, 450, "REFRESCAR (GET /tables)")

    estado_texto = Text(Point(650, 430), "Estado: listo")
    estado_texto.setSize(12)
    estado_texto.setTextColor("blue")
    estado_texto.draw(win)

    # Sync inicial (si backend está corriendo)
    sync_tables_from_backend(mesas, mesas_dibujadas, estado_texto)

    while True:
        try:
            click = win.checkMouse()
        except GraphicsError:
            break

        if click:
            # OCUPAR
            if click_en_rectangulo(click, boton_ocupar):
                buffer = pedir_cadena(win, "Ingrese número de mesa a OCUPAR", estado_texto, solo_numeros=True)
                if buffer:
                    try:
                        nro = int(buffer)
                        api_post("/tables/occupy", {"table_id": nro})
                        print(f"API ocupar mesa {nro}")
                        sync_tables_from_backend(mesas, mesas_dibujadas, estado_texto)
                    except Exception as e:
                        print("ERROR ocupar:", e)
                        estado_texto.setText("Estado: error al ocupar")

            # LIBERAR
            elif click_en_rectangulo(click, boton_liberar):
                buffer = pedir_cadena(win, "Ingrese número de mesa a LIBERAR", estado_texto, solo_numeros=True)
                if buffer:
                    try:
                        nro = int(buffer)
                        api_post("/tables/free", {"table_id": nro})
                        print(f"API liberar mesa {nro}")
                        sync_tables_from_backend(mesas, mesas_dibujadas, estado_texto)
                    except Exception as e:
                        print("ERROR liberar:", e)
                        estado_texto.setText("Estado: error al liberar")

            # PROCESO: pedido->MP
            elif click_en_rectangulo(click, boton_proceso):
                b_pedido = pedir_cadena(win, "Ingrese número de PEDIDO", estado_texto, solo_numeros=True)
                if not b_pedido:
                    estado_texto.setText("Estado: pedido vacío")
                else:
                    try:
                        order_number = int(b_pedido)
                        b_mp = pedir_cadena(win, "Ingrese ID del MP (microbit cliente)", estado_texto, solo_numeros=True)
                        if not b_mp:
                            estado_texto.setText("Estado: MP vacío")
                        else:
                            id_mp = int(b_mp)
                            api_post("/orders/assign", {"order_number": order_number, "id_mp": id_mp})
                            print(f"API asignar pedido {order_number} -> MP {id_mp}")
                            sync_tables_from_backend(mesas, mesas_dibujadas, estado_texto)
                    except Exception as e:
                        print("ERROR proceso:", e)
                        estado_texto.setText("Estado: error en proceso")

            # SIMULAR DETECCIÓN: MP en mesa
            elif click_en_rectangulo(click, boton_detectar):
                b_mp = pedir_cadena(win, "Ingrese ID del MP detectado", estado_texto, solo_numeros=True)
                if not b_mp:
                    estado_texto.setText("Estado: MP vacío")
                else:
                    try:
                        id_mp = int(b_mp)
                        b_mesa = pedir_cadena(win, "Ingrese número de MESA detectada", estado_texto, solo_numeros=True)
                        if not b_mesa:
                            estado_texto.setText("Estado: mesa vacía")
                        else:
                            nro_mesa = int(b_mesa)
                            api_post("/detect", {"id_mp": id_mp, "table_id": nro_mesa})
                            print(f"API detectar MP {id_mp} en mesa {nro_mesa}")
                            sync_tables_from_backend(mesas, mesas_dibujadas, estado_texto)
                    except Exception as e:
                        print("ERROR detectar:", e)
                        estado_texto.setText("Estado: error en detección")

                        # PEDIDO LISTO
            elif click_en_rectangulo(click, boton_ready):
                b_pedido = pedir_cadena(win, "Ingrese número de PEDIDO listo", estado_texto, solo_numeros=True)
                if not b_pedido:
                    estado_texto.setText("Estado: pedido vacío")
                else:
                    b_mc = pedir_cadena(win, "Ingrese ID del CAMARERO (MC)", estado_texto, solo_numeros=True)
                    if not b_mc:
                        estado_texto.setText("Estado: id_mc vacío")
                    else:
                        try:
                            order_number = int(b_pedido)
                            id_mc = int(b_mc)

                            res = requests.post(
                                API_BASE + "/orders/ready",
                                json={"order_number": order_number, "id_mc": id_mc},
                                timeout=3
                            )

                            print("API pedido listo status:", res.status_code, res.text)
                            if res.ok:
                                estado_texto.setText(f"Estado: pedido {order_number} enviado a MC {id_mc}")
                            else:
                                estado_texto.setText(f"Estado: error pedido listo ({res.status_code})")

                        except Exception as e:
                            print("ERROR pedido listo:", e)
                            estado_texto.setText("Estado: error pedido listo")


            # REFRESCAR
            elif click_en_rectangulo(click, boton_sync):
                sync_tables_from_backend(mesas, mesas_dibujadas, estado_texto)

        time.sleep(0.05)

    win.close()


if __name__ == "__main__":
    main()
