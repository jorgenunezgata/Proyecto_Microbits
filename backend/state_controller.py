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
        working = cursor.fetchall() # Lista de filas (id_mc, nombre)

        # 2. Obtener los ID de camareros que están ocupados (tienen pedido sin recoger)
        cursor.execute("""
            SELECT DISTINCT id_mc FROM pedidos 
            WHERE id_mc IS NOT NULL AND hora_recogida IS NULL
        """)
        busy_rows = cursor.fetchall()
        busy_ids = [row["id_mc"] for row in busy_rows]

        # 3. Filtrar: Solo devolvemos los que NO están en la lista de ocupados
        disponibles = []
        for w in working:
            if w["id_mc"] not in busy_ids:
                disponibles.append(f"{w['id_mc']} ({w['nombre']})")
        
        return disponibles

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

    # -------------------
    # ESCRITURA (POST/PUT)
    # -------------------
# En backend/state_controller.py

    def assign_order_to_mp(self, order_number: int, id_mp: int):
        """
        Crea un nuevo registro en la tabla pedidos con VALIDACIÓN.
        """
        db = get_db()
        cursor = db.cursor()
        
        # --- VALIDACIÓN 1: ¿Este MP ya tiene un pedido activo? ---
        cursor.execute("""
            SELECT numero_pedido FROM pedidos 
            WHERE id_mp = ? AND hora_recogida IS NULL
        """, (id_mp,))
        existing = cursor.fetchone()
        
        if existing:
            print(f"ERROR: El MP {id_mp} ya tiene el pedido activo {existing['numero_pedido']}")
            return False # Devuelve fallo para que la interfaz se entere
            
        # --- VALIDACIÓN 2: ¿Este Número de Pedido ya existe hoy? ---
        # (Opcional: evita duplicar el ticket 100 dos veces el mismo día)
        fecha_dia = time.strftime("%Y-%m-%d")
        cursor.execute("""
            SELECT id FROM pedidos 
            WHERE numero_pedido = ? AND fecha = ?
        """, (order_number, fecha_dia))
        if cursor.fetchone():
             print(f"ERROR: El Pedido {order_number} ya existe hoy")
             return False

        # Si pasa las validaciones, insertamos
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
        El cliente se sienta: 
        1. Traducimos el ID del Microbit (ej: 4582) al Número de Mesa (ej: 1).
        2. Actualizamos el pedido.
        """
        db = get_db()
        cursor = db.cursor()
        ahora = time.strftime("%Y-%m-%d %H:%M:%S")

        # PASO 1: TRADUCCIÓN (Buscar qué mesa tiene este Microbit)
        cursor.execute("SELECT numero_mesa FROM mesas WHERE id_mme = ?", (id_mme_recibido,))
        row_mesa = cursor.fetchone()

        if not row_mesa:
            print(f"Error: El Microbit Mesa {id_mme_recibido} no está registrado en la BD.")
            return False
        
        numero_mesa_real = row_mesa["numero_mesa"]

        # PASO 2: ACTUALIZACIÓN (Usando el número de mesa real, ej: 1)
        cursor.execute("""
            UPDATE pedidos 
            SET mesa_actual_id = ?, hora_asociacion = ?
            WHERE id_mp = ? AND hora_recogida IS NULL
        """, (numero_mesa_real, ahora, id_mp))
        
        if cursor.rowcount > 0:
            db.commit()
            print(f"ASOCIACIÓN ÉXITO: Pedido (MP {id_mp}) -> Mesa {numero_mesa_real}")
            return True
        else:
            print("No se encontró pedido activo para ese MP")
            return False

    def mark_order_ready(self, order_number: int, id_mc: int):
        """
        Cocina avisa: Marcamos qué camarero (MC) lo lleva.
        """
        db = get_db()
        cursor = db.cursor()
        
        # Guardamos el ID del camarero en la columna id_mc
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
        """
        El camarero recoge el MP: Ponemos hora_recogida (Soft Delete).
        """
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