from state_controller import StateController  # :contentReference[oaicite:6]{index=6}


def seed_waiters(db):
    cur = db.cursor()
    # camareros y turnos abiertos
    cur.execute("INSERT INTO camareros(dni,nombre) VALUES (?,?)", ("dni1", "Ana"))
    cur.execute("INSERT INTO camareros(dni,nombre) VALUES (?,?)", ("dni2", "Luis"))
    cur.execute("INSERT INTO camareros(dni,nombre) VALUES (?,?)", ("dni3", "Marta"))

    # turnos abiertos (hora_fin NULL)
    cur.execute("INSERT INTO turnos_mc(id_mc, dni_camarero, hora_fin) VALUES (?,?,NULL)", (101, "dni1"))
    cur.execute("INSERT INTO turnos_mc(id_mc, dni_camarero, hora_fin) VALUES (?,?,NULL)", (102, "dni2"))
    cur.execute("INSERT INTO turnos_mc(id_mc, dni_camarero, hora_fin) VALUES (?,?,NULL)", (103, "dni3"))
    db.commit()


def seed_tables_and_orders(db):
    cur = db.cursor()
    cur.execute("INSERT INTO mesas(numero_mesa, id_mme) VALUES (?,?)", (1, 7001))
    cur.execute("INSERT INTO mesas(numero_mesa, id_mme) VALUES (?,?)", (2, 7002))

    # Pedido en mesa 1 cocinando (id_mc NULL)
    cur.execute("""
        INSERT INTO pedidos(numero_pedido, fecha, id_mp, hora_creacion, mesa_actual_id, id_mc, hora_recogida)
        VALUES (?,?,?,?,?,?,NULL)
    """, (10, "2026-01-01", 1111, "2026-01-01 10:00:00", 1, None))

    # Pedido en mesa 1 listo (id_mc != NULL)
    cur.execute("""
        INSERT INTO pedidos(numero_pedido, fecha, id_mp, hora_creacion, mesa_actual_id, id_mc, hora_recogida)
        VALUES (?,?,?,?,?,?,NULL)
    """, (11, "2026-01-01", 2222, "2026-01-01 10:10:00", 1, 101))

    db.commit()


def test_WB_get_tables_with_orders_status_ready_vs_cooking(patch_get_db, fixed_time, db_conn):
    seed_tables_and_orders(db_conn)
    sc = StateController()
    out = sc.get_tables_with_orders()

    # Debe haber 2 mesas
    assert len(out) == 2

    mesa1 = next(x for x in out if x["table_id"] == 1)
    assert mesa1["id_mme"] == 7001
    assert mesa1["occupied"] is True
    assert len(mesa1["active_orders"]) == 2

    statuses = {o["order_number"]: o["status"] for o in mesa1["active_orders"]}
    assert statuses[10] == "COOKING"
    assert statuses[11] == "READY"

    mesa2 = next(x for x in out if x["table_id"] == 2)
    assert mesa2["occupied"] is False
    assert mesa2["active_orders"] == []


def test_WB_get_free_waiters_filtra_ocupados(patch_get_db, fixed_time, db_conn):
    seed_waiters(db_conn)
    cur = db_conn.cursor()

    # camarero 102 tiene pedido activo -> ocupado
    cur.execute("""
        INSERT INTO pedidos(numero_pedido, fecha, id_mp, hora_creacion, id_mc, hora_recogida)
        VALUES (?,?,?,?,?,NULL)
    """, (50, "2026-01-01", 9999, "2026-01-01 10:00:00", 102))
    db_conn.commit()

    sc = StateController()
    free = sc.get_free_waiters()

    # Deben estar 101 (Ana) y 103 (Marta), pero no 102
    assert "102 (Luis)" not in free
    assert "101 (Ana)" in free
    assert "103 (Marta)" in free


def test_WB_detect_mp_on_table_inserta_cambio_mesa_si_habia_mesa_anterior_distinta(patch_get_db, fixed_time, db_conn):
    cur = db_conn.cursor()
    # mesas
    cur.execute("INSERT INTO mesas(numero_mesa, id_mme) VALUES (?,?)", (1, 7001))
    cur.execute("INSERT INTO mesas(numero_mesa, id_mme) VALUES (?,?)", (2, 7002))

    # pedido activo con mesa_anterior=1
    cur.execute("""
        INSERT INTO pedidos(numero_pedido, fecha, id_mp, hora_creacion, mesa_actual_id, hora_recogida)
        VALUES (?,?,?,?,?,NULL)
    """, (10, "2026-01-01", 1111, "2026-01-01 10:00:00", 1))
    db_conn.commit()

    sc = StateController()
    ok = sc.detect_mp_on_table(id_mp=1111, id_mme_recibido=7002)  # cambia a mesa 2
    assert ok is True

    # Debe existir un registro en cambios_mesa
    cur.execute("SELECT mesa_origen, mesa_destino, hora_cambio FROM cambios_mesa")
    row = cur.fetchone()
    assert row["mesa_origen"] == 1
    assert row["mesa_destino"] == 2
    assert row["hora_cambio"] == "2026-01-01 12:00:00"


def test_WB_pickup_order_actualiza_hora_recogida_y_devuelve_true(patch_get_db, fixed_time, db_conn):
    cur = db_conn.cursor()
    cur.execute("""
        INSERT INTO pedidos(numero_pedido, fecha, id_mp, hora_creacion, hora_recogida)
        VALUES (?,?,?,?,NULL)
    """, (10, "2026-01-01", 1111, "2026-01-01 10:00:00"))
    db_conn.commit()

    sc = StateController()
    ok = sc.pickup_order(id_mp=1111)
    assert ok is True

    cur.execute("SELECT hora_recogida FROM pedidos WHERE id_mp=1111")
    row = cur.fetchone()
    assert row["hora_recogida"] == "2026-01-01 12:00:00"
