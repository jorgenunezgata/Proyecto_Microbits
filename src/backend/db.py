import sqlite3

DATABASE_NAME = "restaurante.db"

def get_db():
    conn = sqlite3.connect(DATABASE_NAME)
    conn.row_factory = sqlite3.Row 
    return conn

def create_tables():
    tables = [
        """CREATE TABLE IF NOT EXISTS camareros (
            dni TEXT PRIMARY KEY,
            nombre TEXT NOT NULL
        )""",

        """CREATE TABLE IF NOT EXISTS turnos_mc (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            id_mc INTEGER NOT NULL,
            dni_camarero TEXT NOT NULL,
            fecha TEXT NOT NULL,
            hora_inicio TEXT NOT NULL,
            hora_fin TEXT,
            FOREIGN KEY(dni_camarero) REFERENCES camareros(dni)
        )""",

        """CREATE TABLE IF NOT EXISTS mesas (
            numero_mesa INTEGER PRIMARY KEY,
            id_mme INTEGER NOT NULL UNIQUE
        )""",

        # --- AQUÍ ESTÁ EL CAMBIO ---
        """CREATE TABLE IF NOT EXISTS pedidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero_pedido INTEGER NOT NULL,
            fecha TEXT NOT NULL,
            id_mp INTEGER NOT NULL,
            hora_creacion TEXT NOT NULL,
            hora_asociacion TEXT,
            hora_recogida TEXT,
            mesa_actual_id INTEGER,
            id_mc INTEGER,            -- <--- ¡NUEVA COLUMNA AÑADIDA!
            turno_mc_id INTEGER,
            FOREIGN KEY(mesa_actual_id) REFERENCES mesas(numero_mesa),
            FOREIGN KEY(turno_mc_id) REFERENCES turnos_mc(id)
        )""",
        # ---------------------------

        """CREATE TABLE IF NOT EXISTS cambios_mesa (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pedido_db_id INTEGER NOT NULL,
            mesa_origen INTEGER NOT NULL,
            mesa_destino INTEGER NOT NULL,
            hora_cambio TEXT NOT NULL,
            FOREIGN KEY(pedido_db_id) REFERENCES pedidos(id)
        )"""
    ]

    db = get_db()
    cursor = db.cursor()
    try:
        for table in tables:
            cursor.execute(table)
        db.commit()
        print("Tablas creadas correctamente en 'restaurante.db'")
    except Exception as e:
        print(f"Error creando tablas: {e}")
    finally:
        db.close()