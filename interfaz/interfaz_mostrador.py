from graphics import *
import time
import requests
import threading

# CONFIGURACIÓN
API_BASE = "http://127.0.0.1:5000"
ANCHO, ALTO = 1200, 600

def api_post(path, data):
    """Envía datos al servidor y devuelve True si todo fue bien"""
    try:
        r = requests.post(API_BASE + path, json=data, timeout=1)
        return r.ok
    except: return False

def pedir_input(win, msg, es_numero=True):
    """Muestra un cuadro de diálogo sobre la ventana gráfica"""
    # --- CAMBIO: VENTANA MÁS GRANDE ---
    # Aumentamos las dimensiones para que quepa la lista de camareros.
    # Antes: (350, 200) a (850, 350). Ahora es más alta (de 100 a 500 en Y).
    overlay = Rectangle(Point(300, 100), Point(900, 500))
    overlay.setFill("white"); overlay.setOutline("blue"); overlay.setWidth(2)
    overlay.draw(win)
    
    # Ajustamos la posición del texto para que esté centrado en el nuevo espacio
    txt = Text(Point(600, 250), msg)
    txt.setSize(12) # Un poco más pequeño por si la lista es larga
    txt.setStyle("bold")
    txt.draw(win)
    
    # Bajamos el cuadro de entrada para dejar sitio al texto de arriba
    entry = Entry(Point(600, 430), 25)
    entry.setSize(12)
    entry.draw(win)
    
    # Bajamos las instrucciones
    instr = Text(Point(600, 470), "[Escribe y presiona ENTER para confirmar]")
    instr.setSize(9)
    instr.setTextColor("gray")
    instr.draw(win)
    
    while True:
        key = win.getKey()
        if key == "Return": break
            
    valor = entry.getText()
    
    # Limpiamos todo al terminar
    overlay.undraw(); txt.undraw(); entry.undraw(); instr.undraw()
    
    if es_numero and not valor.isdigit(): return None
    return valor

class Interfaz:
    def __init__(self):
        self.win = GraphWin("Sistema Localizador - Vista Camarero", ANCHO, ALTO)
        self.win.setBackground("#f0f0f0")
        self.mesas_gfx = {}
        
        titulo = Text(Point(ANCHO/2, 30), "ESTADO DE SALA EN TIEMPO REAL")
        titulo.setSize(16); titulo.setStyle("bold")
        titulo.draw(self.win)

        self.msg_estado = Text(Point(ANCHO/2, ALTO-20), "Conectando...")
        self.msg_estado.draw(self.win)
        
        self.crear_mesas()
        self.crear_barra_lateral()
        self.crear_botones()

    def crear_mesas(self):
        start_x, start_y = 50, 70
        w, h = 150, 90
        gap_x, gap_y = 30, 40
        
        for i in range(1, 11):
            col = (i-1) % 5
            row = (i-1) // 5
            x1 = start_x + col * (w + gap_x)
            y1 = start_y + row * (h + gap_y)
            x2, y2 = x1 + w, y1 + h
            
            sombra = Rectangle(Point(x1+3, y1+3), Point(x2+3, y2+3))
            sombra.setFill("gray"); sombra.setOutline("gray")
            sombra.draw(self.win)
            
            rect = Rectangle(Point(x1, y1), Point(x2, y2))
            rect.setFill("lightgreen")
            rect.setWidth(2)
            rect.draw(self.win)
            
            txt_id = Text(Point((x1+x2)/2, y1+20), f"MESA {i}")
            txt_id.setSize(12); txt_id.setStyle("bold")
            txt_id.draw(self.win)
            
            txt_info = Text(Point((x1+x2)/2, y1+55), "Libre")
            txt_info.setSize(10)
            txt_info.draw(self.win)
            
            self.mesas_gfx[i] = {"rect": rect, "t_id": txt_id, "t_info": txt_info}

    def crear_barra_lateral(self):
        x1, y1 = 980, 70
        x2, y2 = 1180, 430
        
        bg = Rectangle(Point(x1, y1), Point(x2, y2))
        bg.setFill("#ffffcc")
        bg.setOutline("gray")
        bg.draw(self.win)
        
        title = Text(Point((x1+x2)/2, y1+20), "PEDIDOS PENDIENTES\n(En barra)")
        title.setSize(10); title.setStyle("bold")
        title.draw(self.win)
        
        self.txt_pendientes = Text(Point((x1+x2)/2, (y1+y2)/2 + 10), "")
        self.txt_pendientes.setSize(10)
        self.txt_pendientes.draw(self.win)

    def crear_botones(self):
        y_pos = 450
        h_btn = 60
        self.btn_asignar = self.dibujar_btn(100, y_pos, 300, y_pos+h_btn, "NUEVO PEDIDO\n(Asociar MP)", "lightblue")
        self.btn_listo = self.dibujar_btn(375, y_pos, 575, y_pos+h_btn, "PEDIDO LISTO\n(Avisar Camarero)", "orange")
        self.btn_refresh = self.dibujar_btn(650, y_pos, 850, y_pos+h_btn, "Forzar Refresco", "lightgray")

    def dibujar_btn(self, x1, y1, x2, y2, label, color):
        r = Rectangle(Point(x1, y1), Point(x2, y2))
        r.setFill(color)
        r.setOutline("black")
        r.setWidth(2)
        r.draw(self.win)
        t = Text(Point((x1+x2)/2, (y1+y2)/2), label)
        t.setSize(11)
        t.setStyle("bold")
        t.draw(self.win)
        return r

    def click_en(self, pt, rect):
        p1, p2 = rect.getP1(), rect.getP2()
        return p1.getX() <= pt.getX() <= p2.getX() and p1.getY() <= pt.getY() <= p2.getY()

    def actualizar(self):
        try:
            r = requests.get(API_BASE + "/tables", timeout=0.2)
            if not r.ok: return
            json_resp = r.json()
            
            data_mesas = json_resp["tables"]
            data_pendientes = json_resp.get("pending", [])
            
            # --- ACTUALIZACIÓN DE MESAS ---
            for t in data_mesas:
                tid = t["table_id"]
                gfx = self.mesas_gfx.get(tid)
                if not gfx: continue
                
                pedidos = t.get("active_orders", [])
                
                if len(pedidos) > 0:
                    # Contadores para lógica de color
                    total = len(pedidos)
                    listos = 0
                    info_text = ""
                    
                    for p in pedidos:
                        n_p = p.get('order_number') or "?"
                        n_mp = p.get('id_mp') or "?"
                        
                        # FORMATO DE TEXTO DIFERENCIADO
                        if p.get("status") == "READY":
                            listos += 1
                            # Usamos ">>" para destacar visualmente
                            mc_id = p.get("id_mc")
                            info_text += f">> P:{n_p} (MC:{mc_id})\n"
                        else:
                            # Texto normal para lo que sigue cocinándose
                            info_text += f"   P:{n_p} (MP:{n_mp})\n"
                    
                    # LÓGICA DE COLOR (SEMÁFORO)
                    if listos == 0:
                        # Nada listo -> Rojo suave (Esperando)
                        gfx["rect"].setFill("#ff9999") 
                    elif listos < total:
                        # Mixto -> Amarillo (Atención parcial)
                        gfx["rect"].setFill("#ffff99") 
                    else:
                        # Todos listos -> Naranja Fuerte (Servicio completo)
                        gfx["rect"].setFill("orange")
                    
                    gfx["t_info"].setText(info_text.strip())
                    gfx["t_info"].setSize(9 if total > 1 else 11)
                    gfx["t_info"].setTextColor("black")

                else:
                    # MESA LIBRE
                    gfx["rect"].setFill("lightgreen")
                    gfx["t_info"].setText("Libre")
                    gfx["t_info"].setSize(10)
                    gfx["t_info"].setTextColor("darkgreen")
            
            # --- ACTUALIZACIÓN DE BARRA LATERAL ---
            str_pendientes = ""
            for p in data_pendientes:
                str_pendientes += f"• Pedido {p['order_number']}\n  [MP: {p['id_mp']}]\n\n"
            if not str_pendientes: str_pendientes = "(Ninguno)"
            self.txt_pendientes.setText(str_pendientes)

            self.msg_estado.setText("Sistema Sincronizado")
            self.msg_estado.setTextColor("green")
        except:
            self.msg_estado.setText("CONEXIÓN PERDIDA CON SERVIDOR")
            self.msg_estado.setTextColor("red")

    def run(self):
        while True:
            self.actualizar()
            try:
                pt = self.win.checkMouse()
                if pt:
                    if self.click_en(pt, self.btn_asignar):
                        p = pedir_input(self.win, "Número de Pedido:")
                        if p:
                            mp = pedir_input(self.win, f"ID Microbit para Pedido {p}:")
                            if mp:
                                if api_post("/orders/assign", {"order_number": int(p), "id_mp": int(mp)}):
                                    self.msg_estado.setText(f"Pedido {p} asignado a MP {mp}")

                    elif self.click_en(pt, self.btn_listo):
                        # 1. Pedimos primero el número de pedido
                        p = pedir_input(self.win, "Nº Pedido LISTO:")
                        
                        if p:
                            # 2. Consultamos a la API quién está libre
                            try:
                                r = requests.get(API_BASE + "/waiters/free", timeout=1)
                                libres = r.json() # Recibimos lista ej: ["1205 (Juan)"]
                            except:
                                libres = []

                            if not libres:
                                # Si no hay nadie, mostramos aviso
                                pedir_input(self.win, "¡NO HAY CAMAREROS LIBRES!\nPresiona Enter", es_numero=False)
                            else:
                                # 3. Mostramos los libres en el mensaje
                                msg_waiters = "IDs Libres:\n" + "\n".join(libres)
                                # Esta ventana ahora es mucho más grande para que quepan todos
                                mc_input = pedir_input(self.win, f"Escribe ID Camarero:\n{msg_waiters}")
                                
                                if mc_input:
                                    mc_id_limpio = mc_input.split(" ")[0] 
                                    if api_post("/orders/ready", {"order_number": int(p), "id_mc": int(mc_id_limpio)}):
                                        self.msg_estado.setText(f"Aviso enviado a MC {mc_id_limpio}")

                    elif self.click_en(pt, self.btn_refresh):
                        self.msg_estado.setText("Refrescando...")
                        self.actualizar()

            except GraphicsError: break
            
            # Sondeo cada 0.1s.
            time.sleep(0.1)

if __name__ == "__main__":
    app = Interfaz()
    app.run()