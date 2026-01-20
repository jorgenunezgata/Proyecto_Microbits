import time
from db import get_db

class StateController:
    """
    Controlador que gestiona la lógica de negocio usando SQLite.
    Sustituye a los diccionarios en memoria.
    """

    def __init__(self):
        pass

    # -------------------
    # LECTURA DE DATOS (GET)
    # -------------------
    def get_tables_with_orders(self):
        """
        Devuelve la estructura completa para la Interfaz:
        Lista de mesas, y dentro de cada una, su lista de 'active_orders'.
        """
        db = get_db()
        cursor = db.cursor()

        # 1. Obtener todas las mesas
        cursor.execute("SELECT numero_mesa, id_mme FROM mesas")
        rows_mesas = cursor.fetchall()

        resultado = []

        for row in rows_mesas:
            mesa_id = row["numero_mesa"]
            
            # 2. Para cada mesa, buscar sus pedidos activos
            cursor.execute("""
                SELECT numero_pedido, id_mp, id_mc, turno_mc_id 
                FROM pedidos 
                WHERE mesa_actual_id = ? AND hora_recogida IS NULL
            """, (mesa_id,))
            
            orders_rows = cursor.fetchall()
            
            active_orders = []
            for o in orders_rows:
                # Si hay ID_MC guardado, es que cocina ya avisó -> READY
                status = "READY" if o["id_mc"] is not None else "COOKING"
                
                active_orders.append({
                    "order_number": o["numero_pedido"],
                    "id_mp": o["id_mp"],
                    "id_mc": o["id_mc"], 
                    "status": status
                })

            resultado.append({
                "table_id": mesa_id,
                "id_mme": row["id_mme"],
                "occupied": len(active_orders) > 0,
                "active_orders": active_orders
            })

        return resultado

    def get_pending_orders(self):
        """Devuelve pedidos asignados a MP pero que aún NO están en mesa"""
        db = get_db()
        cursor = db.cursor()
        cursor.execute("""
            SELECT numero_pedido, id_mp 
            FROM pedidos 
            WHERE mesa_actual_id IS NULL AND hora_recogida IS NULL
        """)
        rows = cursor.fetchall()
        return [{"order_number": r["numero_pedido"], "id_mp": r["id_mp"]} for r in rows]
    
    def get_free_waiters(self):
        """Devuelve lista de camareros que están trabajando y NO tienen pedidos activos"""
        db = get_db()
        cursor = db.cursor()

        # 1. Obtener todos los camareros con turno abierto (trabajando ahora)
        cursor.execute("""
            SELECT t.id_mc, c.nombre 
            FROM turnos_mc t
            JOIN camareros c ON t.dni_camarero = c.dni
            WHERE t.hora_fin IS NULL
        """)
        working = cursor.fetchall() 

        # 2. Obtener los ID de camareros que están ocupados
        cursor.execute("""
            SELECT DISTINCT id_mc FROM pedidos 
            WHERE id_mc IS NOT NULL AND hora_recogida IS NULL
        """)
        busy_rows = cursor.fetchall()
        busy_ids = [row["id_mc"] for row in busy_rows]

        # 3. Filtrar
        disponibles = []
        for w in working:
            if w["id_mc"] not in busy_ids:
                disponibles.append(f"{w['id_mc']} ({w['nombre']})")
        
        return disponibles

    # -------------------
    # ESCRITURA (POST/PUT)
    # -------------------

    def assign_order_to_mp(self, order_number: int, id_mp: int):
        """
        Crea un nuevo registro en la tabla pedidos con VALIDACIÓN.
        """
        db = get_db()
        cursor = db.cursor()
        
        # Validación 1: ¿MP ocupado?
        cursor.execute("""
            SELECT numero_pedido FROM pedidos 
            WHERE id_mp = ? AND hora_recogida IS NULL
        """, (id_mp,))
        existing = cursor.fetchone()
        
        if existing:
            print(f"ERROR: El MP {id_mp} ya tiene el pedido activo {existing['numero_pedido']}")
            return False 
            
        # Validación 2: ¿Número duplicado hoy?
        fecha_dia = time.strftime("%Y-%m-%d")
        cursor.execute("""
            SELECT id FROM pedidos 
            WHERE numero_pedido = ? AND fecha = ?
        """, (order_number, fecha_dia))
        if cursor.fetchone():
             print(f"ERROR: El Pedido {order_number} ya existe hoy")
             return False

        ahora = time.strftime("%Y-%m-%d %H:%M:%S")

        try:
            cursor.execute("""
                INSERT INTO pedidos (numero_pedido, fecha, id_mp, hora_creacion)
                VALUES (?, ?, ?, ?)
            """, (order_number, fecha_dia, id_mp, ahora))
            db.commit() 
            return True
        except Exception as e:
            print(f"Error asignando pedido: {e}")
            return False

    def detect_mp_on_table(self, id_mp: int, id_mme_recibido: int):
        """
        El cliente se sienta (o se cambia de mesa).
        Registra la asociación y, si es un cambio, lo guarda en el historial.
        """
        db = get_db()
        cursor = db.cursor()
        ahora = time.strftime("%Y-%m-%d %H:%M:%S")

        # 1. TRADUCCIÓN (Buscar qué mesa tiene este Microbit)
        cursor.execute("SELECT numero_mesa FROM mesas WHERE id_mme = ?", (id_mme_recibido,))
        row_mesa = cursor.fetchone()

        if not row_mesa:
            print(f"Error: El Microbit Mesa {id_mme_recibido} no está registrado en la BD.")
            return False
        
        nueva_mesa = row_mesa["numero_mesa"]

        # 2. OBTENER ESTADO ACTUAL DEL PEDIDO
        cursor.execute("""
            SELECT id, mesa_actual_id FROM pedidos 
            WHERE id_mp = ? AND hora_recogida IS NULL
        """, (id_mp,))
        pedido_actual = cursor.fetchone()

        if not pedido_actual:
            print(f"No se encontró pedido activo para MP {id_mp}")
            return False

        pedido_db_id = pedido_actual["id"]
        mesa_anterior = pedido_actual["mesa_actual_id"]

        # 3. LÓGICA DE CAMBIO DE MESA
        # Si ya tenía una mesa y es diferente a la nueva -> Es un cambio
        if mesa_anterior is not None and mesa_anterior != nueva_mesa:
            print(f"⚡ CAMBIO DE MESA DETECTADO: {mesa_anterior} -> {nueva_mesa}")
            try:
                cursor.execute("""
                    INSERT INTO cambios_mesa (pedido_db_id, mesa_origen, mesa_destino, hora_cambio)
                    VALUES (?, ?, ?, ?)
                """, (pedido_db_id, mesa_anterior, nueva_mesa, ahora))
            except Exception as e:
                print(f"Error guardando historial de cambio: {e}")

        # 4. ACTUALIZACIÓN (Usando el número de mesa real)
        cursor.execute("""
            UPDATE pedidos 
            SET mesa_actual_id = ?, hora_asociacion = ?
            WHERE id = ?
        """, (nueva_mesa, ahora, pedido_db_id))
        
        db.commit()
        print(f"ASOCIACIÓN ÉXITO: Pedido (MP {id_mp}) -> Mesa {nueva_mesa}")
        return True

    def mark_order_ready(self, order_number: int, id_mc: int):
        db = get_db()
        cursor = db.cursor()
        
        cursor.execute("""
            UPDATE pedidos 
            SET id_mc = ? 
            WHERE numero_pedido = ? AND hora_recogida IS NULL
        """, (id_mc, order_number))
        
        db.commit()
        
        cursor.execute("""
            SELECT id_mp, mesa_actual_id FROM pedidos 
            WHERE numero_pedido = ?
        """, (order_number,))
        return cursor.fetchone()

    def pickup_order(self, id_mp: int):
        db = get_db()
        cursor = db.cursor()
        ahora = time.strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute("""
            UPDATE pedidos 
            SET hora_recogida = ? 
            WHERE id_mp = ? AND hora_recogida IS NULL
        """, (ahora, id_mp))
        
        db.commit()
        return cursor.rowcount > 0