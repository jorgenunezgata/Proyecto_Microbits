import sqlite3
import pytest

@pytest.fixture
def fixed_time(mocker):
    """
    Congela time.strftime para que los tests sean deterministas.
    El StateController usa strftime("%Y-%m-%d") y strftime("%Y-%m-%d %H:%M:%S"). :contentReference[oaicite:2]{index=2}
    """
    def _fake_strftime(fmt):
        if fmt == "%Y-%m-%d":
            return "2026-01-01"
        if fmt == "%Y-%m-%d %H:%M:%S":
            return "2026-01-01 12:00:00"
        return "2026-01-01"
    return mocker.patch("state_controller.time.strftime", side_effect=_fake_strftime)

@pytest.fixture
def db_conn():
    """
    Crea una BD SQLite en memoria con el esquema mínimo que usa StateController. :contentReference[oaicite:3]{index=3}
    """
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # Tablas mínimas usadas por StateController
    cur.execute("""
        CREATE TABLE mesas (
            numero_mesa INTEGER PRIMARY KEY,
            id_mme INTEGER NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE pedidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero_pedido INTEGER NOT NULL,
            fecha TEXT NOT NULL,
            id_mp INTEGER NOT NULL,
            id_mc INTEGER NULL,
            turno_mc_id INTEGER NULL,
            mesa_actual_id INTEGER NULL,
            hora_creacion TEXT NULL,
            hora_asociacion TEXT NULL,
            hora_recogida TEXT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE cambios_mesa (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pedido_db_id INTEGER NOT NULL,
            mesa_origen INTEGER NOT NULL,
            mesa_destino INTEGER NOT NULL,
            hora_cambio TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE camareros (
            dni TEXT PRIMARY KEY,
            nombre TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE turnos_mc (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            id_mc INTEGER NOT NULL,
            dni_camarero TEXT NOT NULL,
            hora_fin TEXT NULL
        )
    """)

    conn.commit()
    yield conn
    conn.close()

@pytest.fixture
def patch_get_db(mocker, db_conn):
    """
    Parchea state_controller.get_db() para que devuelva la conexión en memoria. :contentReference[oaicite:4]{index=4}
    """
    return mocker.patch("state_controller.get_db", return_value=db_conn)
