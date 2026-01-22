import unittest
import json
from unittest.mock import MagicMock, patch

import app 

class TestBackendApp(unittest.TestCase):
    
    def setUp(self):
        # Configuración inicial antes de cada test
        app.app.testing = True
        self.client = app.app.test_client()
        
        # MOCK DEL CONTROLADOR DE BASE DE DATOS
        # Reemplazamos el objeto 'controller' real de app.py por un clon falso (Mock)
        self.mock_db = MagicMock()
        app.controller = self.mock_db
        
        # MOCK DEL GESTOR SERIAL
        # Reemplazamos el 'serial_mgr' real
        self.mock_serial = MagicMock()
        app.serial_mgr = self.mock_serial

    # ==========================================
    # PRUEBAS DE CAJA NEGRA (API ENDPOINTS)
    # ==========================================

    def test_CN_APP_01_assign_order_success(self):
        """CN-APP-01: Asignar pedido correctamente"""
        # Simulamos que la BD dice "Todo OK" (True)
        self.mock_db.assign_order_to_mp.return_value = True
        
        # Hacemos la petición POST simulada
        payload = {"order_number": 100, "id_mp": 55}
        response = self.client.post('/orders/assign', data=json.dumps(payload))
        
        # Verificaciones
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"status": "ok"})
        # Verificamos que se llamó a la función de la BD con los datos correctos
        self.mock_db.assign_order_to_mp.assert_called_with(100, 55)

    def test_CN_APP_02_order_ready_success(self):
        """CN-APP-02: Pedido listo -> Aviso Serial y BD"""
        # Configurar Mock DB: Cuando pidan marcar listo, devuelve datos del MP y Mesa
        # Esto simula que el pedido existía y estaba en la mesa 5
        self.mock_db.mark_order_ready.return_value = {
            "id_mp": 9999,      # ID Real del Hardware MP
            "mesa_actual_id": 5 # Mesa donde está sentado
        }
        
        payload = {"order_number": 101, "id_mc": 1} # id_mc = Camarero 1
        response = self.client.post('/orders/ready', data=json.dumps(payload))
        
        # 1. Verificar HTTP
        self.assertEqual(response.status_code, 200)
        
        # 2. Verificar que se intentó enviar por Serial el comando correcto
        # Formato esperado: CMD:SEND7:ID_MC:ID_MP:MESA:NUM_PEDIDO
        expected_cmd = "CMD:SEND7:1:9999:5:101"
        self.mock_serial.send_line.assert_called_with(expected_cmd)

    def test_CN_APP_03_get_tables(self):
        """CN-APP-03: Obtener estado de mesas"""
        # Simulamos datos de la BD
        self.mock_db.get_tables_with_orders.return_value = [{"mesa": 1, "estado": "ocupada"}]
        self.mock_db.get_pending_orders.return_value = [100, 101]
        
        response = self.client.get('/tables')
        
        self.assertEqual(response.status_code, 200)
        data = response.json
        self.assertEqual(len(data["tables"]), 1)
        self.assertEqual(len(data["pending"]), 2)

    def test_CN_APP_04_order_ready_not_found(self):
        """CN-APP-04: Pedido listo pero no existe -> Error 404"""
        # La BD devuelve None (no encontró el pedido o ya se recogió)
        self.mock_db.mark_order_ready.return_value = None
        
        payload = {"order_number": 999, "id_mc": 1}
        response = self.client.post('/orders/ready', data=json.dumps(payload))
        
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.json)
        # Aseguramos que NO se envió nada por serial
        self.mock_serial.send_line.assert_not_called()

    # ==========================================
    # PRUEBAS DE CAJA BLANCA (LÓGICA INTERNA)
    # ==========================================

    def test_CB_APP_01_ingest_assoc_event(self):
        """CB-APP-01: Parsing de evento ASSOC_OK desde Hardware"""
        # Simulamos el evento que llega del SerialManager
        event = {
            "evt": "ASSOC_OK",
            "id_mp": "1205",
            "id_mme": "4582"
        }
        
        # Llamamos directamente a la función interna de app.py
        app.ingest_microbit_event(event)
        
        # Verificamos que la lógica llamó al controlador correctamente
        # Nota: Los IDs suelen llegar como strings del JSON, app.py los convierte a int
        self.mock_db.detect_mp_on_table.assert_called_with(1205, 4582)

    def test_CB_APP_02_db_error_handling(self):
        """CB-APP-02: Manejo de error si la BD falla al asignar"""
        # Simulamos que la BD devuelve False (ej: pedido duplicado)
        self.mock_db.assign_order_to_mp.return_value = False
        
        payload = {"order_number": 100, "id_mp": 55}
        response = self.client.post('/orders/assign', data=json.dumps(payload))
        
        # Debe devolver error 500 según el código de app.py
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json, {"error": "db_error_or_duplicate"})

    def test_CB_APP_03_ingest_pickup_event(self):
        """CB-APP-03: Parsing de evento RECOGIDO"""
        # Caso: Evento tipo 8 o evt="RECOGIDO"
        event = {"evt": "RECOGIDO", "id_mp": 55}
        
        app.ingest_microbit_event(event)
        
        self.mock_db.pickup_order.assert_called_with(55)

if __name__ == '__main__':
    unittest.main()