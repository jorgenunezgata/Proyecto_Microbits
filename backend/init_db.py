from db import create_tables, get_db

def init_data():
    """Inserta datos iniciales de prueba (Seed Data)"""
    create_tables()
    
    db = get_db()
    cursor = db.cursor()
    
    print("Insertando datos iniciales...")

    # 1. Insertar las 10 MESAS (Asumimos que Mesa 1 tiene MMe ID 1, etc.)
    # Si tus microbits tienen otros IDs, cámbialos aquí.
    try:

        ID_REAL_MESA_1 = 2833
        ID_REAL_MESA_2 = 1077

        # Insertamos: La Mesa Nº 1 tiene el Microbit ID_REAL_MESA_1
        cursor.execute("INSERT OR IGNORE INTO mesas (numero_mesa, id_mme) VALUES (?, ?)", (1, ID_REAL_MESA_1))
        cursor.execute("INSERT OR IGNORE INTO mesas (numero_mesa, id_mme) VALUES (?, ?)", (2, ID_REAL_MESA_2))

        for i in range(3, 11):
            # Sintaxis: INSERT OR IGNORE para no fallar si ya existen
            cursor.execute("INSERT OR IGNORE INTO mesas (numero_mesa, id_mme) VALUES (?, ?)", (i, i))
        
        # 2. Insertar CAMAREROS de prueba
        camareros = [
            ("12345678A", "Juan Camarero"),
            ("87654321B", "Maria Encargada"),
            ("11223344C", "Pedro Prácticas")
        ]
        cursor.executemany("INSERT OR IGNORE INTO camareros (dni, nombre) VALUES (?, ?)", camareros)

        # ... (código anterior de mesas y camareros) ...

        # 3. REGISTRAR TURNO (Simulamos que Juan ficha con el Microbit del Camarero)
        # IMPORTANTE: Cambia 1205 por el ID REAL que te salga en tu Microbit MC
        ID_REAL_MC = 1077 
        fecha_hoy = "2023-10-27" # O la fecha actual
        hora_ahora = "09:00:00"
        
        # Insertamos turno activo (hora_fin es NULL)
        cursor.execute("""
            INSERT INTO turnos_mc (id_mc, dni_camarero, fecha, hora_inicio)
            VALUES (?, ?, ?, ?)
        """, (ID_REAL_MC, "12345678A", fecha_hoy, hora_ahora))

        db.commit()
        print(f"Turno iniciado para Juan con MC {ID_REAL_MC}")

        db.commit()
        print("Datos iniciales insertados: 10 Mesas y 3 Camareros.")
        
    except Exception as e:
        print(f"Error insertando datos: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    init_data()