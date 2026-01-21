from db import create_tables, get_db
import time  # <--- Necesario para poner la fecha de hoy automáticamente

def init_data():
    """Inserta datos iniciales de prueba (Seed Data)"""
    create_tables()
    
    db = get_db()
    cursor = db.cursor()
    
    print("Insertando datos iniciales...")

    # 1. Insertar las 10 MESAS
    try:
        # TUS IDS REALES DE MESAS
        ID_REAL_MESA_1 = 5980
        ID_REAL_MESA_2 = 4924
        ID_REAL_MESA_3 = 4574
        ID_REAL_MESA_4 = 9921
        ID_REAL_MESA_5 = 5016

        # Insertamos mesas específicas
        cursor.execute("INSERT OR IGNORE INTO mesas (numero_mesa, id_mme) VALUES (?, ?)", (1, ID_REAL_MESA_1))
        cursor.execute("INSERT OR IGNORE INTO mesas (numero_mesa, id_mme) VALUES (?, ?)", (2, ID_REAL_MESA_2))
        cursor.execute("INSERT OR IGNORE INTO mesas (numero_mesa, id_mme) VALUES (?, ?)", (3, ID_REAL_MESA_3))
        cursor.execute("INSERT OR IGNORE INTO mesas (numero_mesa, id_mme) VALUES (?, ?)", (4, ID_REAL_MESA_4))
        cursor.execute("INSERT OR IGNORE INTO mesas (numero_mesa, id_mme) VALUES (?, ?)", (5, ID_REAL_MESA_5))

        # El resto de mesas (4 a 10) con IDs ficticios
        for i in range(6, 11):
            cursor.execute("INSERT OR IGNORE INTO mesas (numero_mesa, id_mme) VALUES (?, ?)", (i, i))
        
        # 2. Insertar PERFILES DE CAMAREROS
        camareros = [
            ("12345678A", "Juan Camarero"),
            ("87654321B", "Maria Encargada"),
            ("11223344C", "Pedro Prácticas")
        ]
        cursor.executemany("INSERT OR IGNORE INTO camareros (dni, nombre) VALUES (?, ?)", camareros)

        # 3. REGISTRAR TURNOS (Fichar a los camareros con sus Microbits)
        
        # TUS IDS REALES DE CAMAREROS (MC)
        ID_REAL_MC_JUAN = 1077 
        ID_REAL_MC_MARIA = 8990
        ID_REAL_MC_PEDRO = 1244
        
        fecha_hoy = time.strftime("%Y-%m-%d") # Fecha automática de hoy
        hora_ahora = time.strftime("%H:%M:%S")
        
        # --- TURNO DE JUAN ---
        cursor.execute("""
            INSERT INTO turnos_mc (id_mc, dni_camarero, fecha, hora_inicio)
            VALUES (?, ?, ?, ?)
        """, (ID_REAL_MC_JUAN, "12345678A", fecha_hoy, hora_ahora))

        # --- TURNO DE MARIA ---
        cursor.execute("""
            INSERT INTO turnos_mc (id_mc, dni_camarero, fecha, hora_inicio)
            VALUES (?, ?, ?, ?)
        """, (ID_REAL_MC_MARIA, "87654321B", fecha_hoy, hora_ahora))

        # --- TURNO DE PEDRO ---
        cursor.execute("""
            INSERT INTO turnos_mc (id_mc, dni_camarero, fecha, hora_inicio)
            VALUES (?, ?, ?, ?)
        """, (ID_REAL_MC_PEDRO, "11223344C", fecha_hoy, hora_ahora))

        db.commit()
        print(f"Turnos iniciados para:\n - Juan (MC {ID_REAL_MC_JUAN})\n - Maria (MC {ID_REAL_MC_MARIA})\n - Pedro (MC {ID_REAL_MC_PEDRO})")
        
    except Exception as e:
        print(f"Error insertando datos: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    init_data()