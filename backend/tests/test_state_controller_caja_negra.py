import pytest
from state_controller import StateController  # :contentReference[oaicite:5]{index=5}


def seed_basic(db):
    cur = db.cursor()
    cur.execute("INSERT INTO mesas(numero_mesa, id_mme) VALUES (?,?)", (1, 7001))
    cur.execute("INSERT INTO mesas(numero_mesa, id_mme) VALUES (?,?)", (2, 7002))
    db.commit()


def test_BB_assign_order_to_mp_ok(patch_get_db, fixed_time, db_conn):
    seed_basic(db_conn)
    sc = StateController()

    ok = sc.assign_order_to_mp(order_number=10, id_mp=1111)
    assert ok is True

    cur = db_conn.cursor()
    cur.execute("SELECT numero_pedido, fecha, id_mp, hora_creacion FROM pedidos")
    row = cur.fetchone()
    assert row["numero_pedido"] == 10
    assert row["fecha"] == "2026-01-01"
    assert row["id_mp"] == 1111
    assert row["hora_creacion"] == "2026-01-01 12:00:00"


def test_BB_assign_order_to_mp_falla_si_mp_ocupado(patch_get_db, fixed_time, db_conn):
    seed_basic(db_conn)
    cur = db_conn.cursor()
    # MP 1111 ya tiene un pedido activo (hora_recogida NULL)
    cur.execute("""
        INSERT INTO pedidos(numero_pedido, fecha, id_mp, hora_creacion, hora_recogida)
        VALUES (?,?,?,? ,NULL)
    """, (9, "2026-01-01", 1111, "2026-01-01 11:00:00"))
    db_conn.commit()

    sc = StateController()
    ok = sc.assign_order_to_mp(order_number=10, id_mp=1111)
    assert ok is False


def test_BB_assign_order_to_mp_falla_si_numero_duplicado_mismo_dia(patch_get_db, fixed_time, db_conn):
    seed_basic(db_conn)
    cur = db_conn.cursor()
    cur.execute("""
        INSERT INTO pedidos(numero_pedido, fecha, id_mp, hora_creacion, hora_recogida)
        VALUES (?,?,?,? ,NULL)
    """, (10, "2026-01-01", 2222, "2026-01-01 11:00:00"))
    db_conn.commit()

    sc = StateController()
    ok = sc.assign_order_to_mp(order_number=10, id_mp=1111)
    assert ok is False


def test_BB_get_pending_orders_devuelve_solo_sin_mesa_y_sin_recoger(patch_get_db, fixed_time, db_conn):
    seed_basic(db_conn)
    cur = db_conn.cursor()
    # pendiente: sin mesa_actual_id y sin hora_recogida
    cur.execute("""
        INSERT INTO pedidos(numero_pedido, fecha, id_mp, hora_creacion, mesa_actual_id, hora_recogida)
        VALUES (?,?,?,?,NULL,NULL)
    """, (1, "2026-01-01", 1111, "2026-01-01 10:00:00"))
    # no pendiente: ya en mesa
    cur.execute("""
        INSERT INTO pedidos(numero_pedido, fecha, id_mp, hora_creacion, mesa_actual_id, hora_recogida)
        VALUES (?,?,?,?,1,NULL)
    """, (2, "2026-01-01", 2222, "2026-01-01 10:00:00"))
    # no pendiente: recogido
    cur.execute("""
        INSERT INTO pedidos(numero_pedido, fecha, id_mp, hora_creacion, mesa_actual_id, hora_recogida)
        VALUES (?,?,?,?,NULL,'2026-01-01 11:00:00')
    """, (3, "2026-01-01", 3333, "2026-01-01 10:00:00"))
    db_conn.commit()

    sc = StateController()
    out = sc.get_pending_orders()
    assert out == [{"order_number": 1, "id_mp": 1111}]


def test_BB_detect_mp_on_table_ok_asocia_mesa_por_id_mme(patch_get_db, fixed_time, db_conn):
    seed_basic(db_conn)
    cur = db_conn.cursor()

    # pedido activo para MP 1111
    cur.execute("""
        INSERT INTO pedidos(numero_pedido, fecha, id_mp, hora_creacion, mesa_actual_id, hora_recogida)
        VALUES (?,?,?,?,NULL,NULL)
    """, (10, "2026-01-01", 1111, "2026-01-01 10:00:00"))
    db_conn.commit()

    sc = StateController()
    ok = sc.detect_mp_on_table(id_mp=1111, id_mme_recibido=7001)  # mesa 1
    assert ok is True

    cur.execute("SELECT mesa_actual_id, hora_asociacion FROM pedidos WHERE id_mp=1111 AND hora_recogida IS NULL")
    row = cur.fetchone()
    assert row["mesa_actual_id"] == 1
    assert row["hora_asociacion"] == "2026-01-01 12:00:00"


def test_BB_detect_mp_on_table_falla_si_id_mme_no_registrado(patch_get_db, fixed_time, db_conn):
    seed_basic(db_conn)
    cur = db_conn.cursor()
    cur.execute("""
        INSERT INTO pedidos(numero_pedido, fecha, id_mp, hora_creacion, mesa_actual_id, hora_recogida)
        VALUES (?,?,?,?,NULL,NULL)
    """, (10, "2026-01-01", 1111, "2026-01-01 10:00:00"))
    db_conn.commit()

    sc = StateController()
    ok = sc.detect_mp_on_table(id_mp=1111, id_mme_recibido=9999)  # no existe en mesas
    assert ok is False
