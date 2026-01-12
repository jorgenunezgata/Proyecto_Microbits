from graphics import *
import time

# Cantidad de mesas del restaurante
CANT_MESAS = 10


class Mesa:
    def __init__(self, mesa_id: int):
        self.mesa_id = mesa_id
        self.ocupada = False          # False = libre (verde), True = ocupada (rojo)
        self.numero_pedido = None     # p.ej. 123
        self.microbit_id = None       # p.ej. "mb-01"


def dibujar_mesa(win, x, y, ancho, alto, mesa: Mesa):
    rect = Rectangle(Point(x, y), Point(x + ancho, y + alto))
    rect.setOutline("black")
    rect.setWidth(2)

    # Color según estado inicial (todas libres)
    if mesa.ocupada:
        rect.setFill("red")
    else:
        rect.setFill("green")

    # Texto con 2 líneas: Mesa X y estado/pedido
    if mesa.ocupada and mesa.numero_pedido is not None:
        texto_contenido = f"Mesa {mesa.mesa_id}\nPedido {mesa.numero_pedido}"
    else:
        texto_contenido = f"Mesa {mesa.mesa_id}\nLibre"

    texto = Text(Point(x + ancho / 2, y + alto / 2), texto_contenido)
    texto.setSize(10)

    rect.draw(win)
    texto.draw(win)

    return rect, texto


def actualizar_vista_mesa(rect, texto: Text, mesa: Mesa):
    """
    Actualiza color y texto de la mesa según su estado.
    """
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
    """
    Muestra un input gráfico simple:
    - prompt: texto que se muestra en la barra de estado
    - solo_numeros = True: solo permite dígitos 0-9
    - Enter para confirmar
    - BackSpace para borrar
    Devuelve la cadena ingresada ('' si no se ingresó nada).
    """
    estado_texto.setText(prompt)

    # Coordenadas del cuadro de entrada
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
            # Si cerrás la ventana mientras estás escribiendo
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
                # permitimos letras, números y algunos símbolos básicos
                buffer += key

        texto_input.setText(buffer)

    # Limpiar el cuadro
    cuadro.undraw()
    texto_input.undraw()
    estado_texto.setText("Estado: listo")

    return buffer.strip()


def main():
    win = GraphWin("Gestión de Mesas - Restaurante", 900, 520)
    win.setBackground("white")

    # ----- Modelo en memoria -----
    # Mesas
    mesas = [Mesa(i + 1) for i in range(CANT_MESAS)]
    # Asociación microbit -> pedido (simula lo que después hará el backend)
    microbit_a_pedido = {}   # dict[str, int]

    # ----- Dibujo de mesas en grilla -----
    ancho_mesa = 120
    alto_mesa = 70
    margen_x = 40
    margen_y = 40
    espacio_x = 20
    espacio_y = 20

    # mesa_id -> (mesa, rect, texto)
    mesas_dibujadas = {}

    for i, mesa in enumerate(mesas):
        fila = i // 5   # 5 mesas por fila
        col = i % 5

        x = margen_x + col * (ancho_mesa + espacio_x)
        y = margen_y + fila * (alto_mesa + espacio_y)

        rect, texto = dibujar_mesa(win, x, y, ancho_mesa, alto_mesa, mesa)
        mesas_dibujadas[mesa.mesa_id] = (mesa, rect, texto)

    # ----- Zona de botones e info -----
    # Botones en la parte inferior
    boton_ocupar = dibujar_boton(win, 30, 360, 190, 400, "OCUPAR MESA")
    boton_liberar = dibujar_boton(win, 210, 360, 370, 400, "LIBERAR MESA")
    boton_proceso = dibujar_boton(win, 390, 360, 620, 400, "PROCESO (pedido-microbit)")
    boton_simular = dibujar_boton(win, 640, 360, 870, 400, "SIMULAR DETECCIÓN")

    # Texto de estado general
    estado_texto = Text(Point(450, 440), "Estado: listo")
    estado_texto.setSize(12)
    estado_texto.setTextColor("blue")
    estado_texto.draw(win)

    # Bucle principal
    while True:
        # Si cerrás la ventana, salimos
        try:
            click = win.checkMouse()
        except GraphicsError:
            break

        if click:
            # ----- OCUPAR MESA (manual, sin pedido) -----
            if click_en_rectangulo(click, boton_ocupar):
                buffer = pedir_cadena(win, "Ingrese número de mesa a OCUPAR y presione Enter", estado_texto, solo_numeros=True)
                if buffer == "":
                    print("No se ingresó mesa.")
                    estado_texto.setText("Estado: Número de mesa vacío")
                else:
                    try:
                        nro = int(buffer)
                        if nro in mesas_dibujadas:
                            mesa, rect, texto = mesas_dibujadas[nro]
                            mesa.ocupada = True
                            actualizar_vista_mesa(rect, texto, mesa)
                            print(f"Mesa {nro} ocupada (sin pedido)")
                            estado_texto.setText(f"Estado: Mesa {nro} ocupada (sin pedido)")
                        else:
                            print("Mesa inexistente.")
                            estado_texto.setText("Estado: Mesa inexistente")
                        # pequeña pausa opcional para ver el estado
                    except ValueError:
                        print("Número inválido.")
                        estado_texto.setText("Estado: Número de mesa inválido")

            # ----- LIBERAR MESA -----
            elif click_en_rectangulo(click, boton_liberar):
                buffer = pedir_cadena(win, "Ingrese número de mesa a LIBERAR y presione Enter", estado_texto, solo_numeros=True)
                if buffer == "":
                    print("No se ingresó mesa.")
                    estado_texto.setText("Estado: Número de mesa vacío")
                else:
                    try:
                        nro = int(buffer)
                        if nro in mesas_dibujadas:
                            mesa, rect, texto = mesas_dibujadas[nro]
                            mesa.ocupada = False
                            mesa.numero_pedido = None
                            mesa.microbit_id = None
                            actualizar_vista_mesa(rect, texto, mesa)
                            print(f"Mesa {nro} liberada")
                            estado_texto.setText(f"Estado: Mesa {nro} liberada")
                        else:
                            print("Mesa inexistente.")
                            estado_texto.setText("Estado: Mesa inexistente")
                    except ValueError:
                        print("Número inválido.")
                        estado_texto.setText("Estado: Número de mesa inválido")

            # ----- PROCESO: asociar pedido a microbit (simula la caja) -----
            elif click_en_rectangulo(click, boton_proceso):
                buffer_pedido = pedir_cadena(win, "Ingrese número de PEDIDO y presione Enter", estado_texto, solo_numeros=True)
                if buffer_pedido == "":
                    print("No se ingresó número de pedido.")
                    estado_texto.setText("Estado: Número de pedido vacío")
                else:
                    try:
                        numero_pedido = int(buffer_pedido)
                    except ValueError:
                        print("Número de pedido inválido.")
                        estado_texto.setText("Estado: Número de pedido inválido")
                        numero_pedido = None

                    if numero_pedido is not None:
                        microbit_id = pedir_cadena(win, "Ingrese ID de MICROBIT y presione Enter", estado_texto, solo_numeros=False)
                        if not microbit_id:
                            print("Microbit vacío.")
                            estado_texto.setText("Estado: ID de microbit vacío")
                        else:
                            microbit_a_pedido[microbit_id] = numero_pedido
                            print(f"Asociado pedido {numero_pedido} al microbit {microbit_id}")
                            estado_texto.setText(
                                f"Estado: Pedido {numero_pedido} asociado a microbit {microbit_id}"
                            )

            # ----- SIMULAR DETECCIÓN: microbit detectado en mesa -----
            elif click_en_rectangulo(click, boton_simular):
                microbit_id = pedir_cadena(win, "Ingrese ID de MICROBIT detectado y presione Enter", estado_texto, solo_numeros=False)
                if not microbit_id:
                    print("Microbit vacío.")
                    estado_texto.setText("Estado: ID de microbit vacío")
                elif microbit_id not in microbit_a_pedido:
                    print("Ese microbit no tiene pedido asociado.")
                    estado_texto.setText(
                        f"Estado: Microbit {microbit_id} sin pedido asociado"
                    )
                else:
                    buffer_mesa = pedir_cadena(win, "Ingrese número de MESA donde se detectó y presione Enter", estado_texto, solo_numeros=True)
                    if buffer_mesa == "":
                        print("No se ingresó mesa.")
                        estado_texto.setText("Estado: Número de mesa vacío")
                    else:
                        try:
                            nro_mesa = int(buffer_mesa)
                            if nro_mesa in mesas_dibujadas:
                                mesa, rect, texto = mesas_dibujadas[nro_mesa]
                                pedido = microbit_a_pedido[microbit_id]
                                mesa.ocupada = True
                                mesa.numero_pedido = pedido
                                mesa.microbit_id = microbit_id
                                actualizar_vista_mesa(rect, texto, mesa)
                                print(
                                    f"Microbit {microbit_id} con pedido {pedido} asignado a mesa {nro_mesa}"
                                )
                                estado_texto.setText(
                                    f"Estado: Mesa {nro_mesa} ocupada con pedido {pedido}"
                                )
                            else:
                                print("Mesa inexistente.")
                                estado_texto.setText("Estado: Mesa inexistente")
                        except ValueError:
                            print("Número de mesa inválido.")
                            estado_texto.setText("Estado: Número de mesa inválido")

        time.sleep(0.05)  # pequeña pausa para no consumir 100% CPU

    win.close()


if __name__ == "__main__":
    main()