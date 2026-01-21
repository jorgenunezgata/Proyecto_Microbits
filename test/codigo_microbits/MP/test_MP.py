import unittest
import sys
from unittest.mock import MagicMock

# --- 1. MOCKING DEL HARDWARE ---
mock_microbit = MagicMock()
mock_radio = MagicMock()
mock_machine = MagicMock()
mock_music = MagicMock()
mock_pin0 = MagicMock()

sys.modules['microbit'] = mock_microbit
sys.modules['radio'] = mock_radio
sys.modules['machine'] = mock_machine
sys.modules['music'] = mock_music

mock_microbit.display = MagicMock()
mock_microbit.button_a = MagicMock()
mock_microbit.button_b = MagicMock()
mock_microbit.accelerometer = MagicMock()
mock_microbit.pin0 = mock_pin0
mock_microbit.Image = MagicMock() 

# --- 2. CARGADOR DE CÓDIGO ---
class CodigoMicrobit:
    def __init__(self, archivo):
        with open(archivo, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        self.pre_loop_code = ""
        self.loop_code = ""
        self.context = {}
        
        found_loop = False
        loop_lines = []
        
        for line in lines:
            if "while True:" in line:
                found_loop = True
                continue
            
            if not found_loop:
                self.pre_loop_code += line
            else:
                if line.startswith("    "):
                    loop_lines.append(line[4:])
                elif line.strip() == "":
                    loop_lines.append(line)
                else:
                    loop_lines.append(line)

        self.loop_code = "".join(loop_lines)

        self.context = {
            'microbit': mock_microbit,
            'radio': mock_radio,
            'machine': mock_machine,
            'music': mock_music,
            'pin0': mock_pin0,
            'display': mock_microbit.display,
            'button_a': mock_microbit.button_a,
            'button_b': mock_microbit.button_b,
            'accelerometer': mock_microbit.accelerometer,
            'sleep': lambda x: None,
            'running_time': mock_microbit.running_time,
            'Image': mock_microbit.Image,
            'uart': MagicMock() 
        }

        exec(self.pre_loop_code, self.context)

    def ejecutar_bucle(self):
        exec(self.loop_code, self.context)

    def get_var(self, name):
        return self.context.get(name)

    def set_var(self, name, value):
        self.context[name] = value

# --- 3. TEST CAJA NEGRA (Los que ya tenías) ---

class TestCajaNegraMP(unittest.TestCase):
    
    def setUp(self):
        mock_microbit.reset_mock()
        mock_radio.reset_mock()
        mock_music.reset_mock()
        mock_microbit.button_a.was_pressed.return_value = False
        mock_microbit.button_b.was_pressed.return_value = False
        mock_radio.receive.return_value = None
        mock_microbit.running_time.return_value = 0
        mock_microbit.accelerometer.get_strength.return_value = 0
        
        try:
            self.mp_runner = CodigoMicrobit('MP.py')
        except FileNotFoundError:
            self.fail("No se encuentra 'MP.py'.")

        self.MY_ID = self.mp_runner.get_var('MI_ID_PROPIO')
        self.EN_REPOSO = self.mp_runner.get_var('EN_REPOSO')
        self.ESPERANDO_ASOCIACION = self.mp_runner.get_var('ESPERANDO_ASOCIACION')
        self.ESPERANDO_COMIDA = self.mp_runner.get_var('ESPERANDO_COMIDA')
        self.COMIDA_LISTA = self.mp_runner.get_var('COMIDA_LISTA')

    def test_CN_01_boton_b_despertar(self):
        mock_microbit.button_b.was_pressed.return_value = True
        self.mp_runner.ejecutar_bucle()
        mock_microbit.display.scroll.assert_any_call(str(self.MY_ID))
        self.assertEqual(self.mp_runner.get_var('estado_actual'), self.ESPERANDO_ASOCIACION)

    def test_CN_02_acelerometro_golpe(self):
        self.mp_runner.set_var('estado_actual', self.ESPERANDO_ASOCIACION)
        self.mp_runner.set_var('esperando_confirmacion', False)
        mock_microbit.accelerometer.get_strength.return_value = 1200
        self.mp_runner.ejecutar_bucle()
        self.assertTrue(self.mp_runner.get_var('esperando_confirmacion'))
        self.assertTrue(mock_radio.send.called)

    @unittest.skip("CN-03 OMITIDO: MP.py no implementa UART")
    def test_CN_03_uart_comando(self):
        pass

    def test_CN_04_radio_tipo_6_ajeno(self):
        self.mp_runner.set_var('estado_actual', self.ESPERANDO_ASOCIACION)
        msg = f"6:123:1:9999"
        mock_radio.receive.return_value = msg
        self.mp_runner.ejecutar_bucle()
        self.assertEqual(self.mp_runner.get_var('estado_actual'), self.ESPERANDO_ASOCIACION)
        mock_radio.send.assert_called_with(msg)

    def test_CN_05_radio_tipo_7_propio(self):
        self.mp_runner.set_var('estado_actual', self.ESPERANDO_COMIDA)
        msg = f"7:888:1:55:{self.MY_ID}"
        mock_radio.receive.return_value = msg
        self.mp_runner.ejecutar_bucle()
        self.assertEqual(self.mp_runner.get_var('estado_actual'), self.COMIDA_LISTA)
        mock_microbit.display.scroll.assert_any_call("LISTO!")

    def test_CN_06_boton_a_recogida(self):
        self.mp_runner.set_var('estado_actual', self.COMIDA_LISTA)
        mock_microbit.button_a.was_pressed.return_value = True
        self.mp_runner.ejecutar_bucle()
        mock_microbit.display.show.assert_any_call(mock_microbit.Image.YES)
        self.assertEqual(self.mp_runner.get_var('estado_actual'), self.EN_REPOSO)
        self.assertTrue(mock_radio.send.called)

    def test_CN_07_timeout_asociacion(self):
        self.mp_runner.set_var('estado_actual', self.ESPERANDO_ASOCIACION)
        self.mp_runner.set_var('esperando_confirmacion', True)
        self.mp_runner.set_var('tiempo_inicio_asociacion', 0)
        self.mp_runner.set_var('aviso_contacto_mostrado', False)
        mock_microbit.running_time.return_value = 61000
        self.mp_runner.ejecutar_bucle()
        mock_microbit.display.scroll.assert_any_call("AYUDA")
        self.assertFalse(self.mp_runner.get_var('esperando_confirmacion'))

    def test_CN_08_boton_a_cambio_mesa(self):
        self.mp_runner.set_var('estado_actual', self.ESPERANDO_COMIDA)
        mock_microbit.button_a.was_pressed.return_value = True
        self.mp_runner.ejecutar_bucle()
        mock_microbit.display.scroll.assert_any_call("CAMBIO")
        self.assertEqual(self.mp_runner.get_var('estado_actual'), self.ESPERANDO_ASOCIACION)

# --- 4. NUEVOS TEST DE CAJA BLANCA (CB) ---

class TestCajaBlancaMP(unittest.TestCase):
    
    def setUp(self):
        mock_microbit.reset_mock()
        mock_radio.reset_mock()
        mock_microbit.button_a.was_pressed.return_value = False
        mock_microbit.button_b.was_pressed.return_value = False
        mock_radio.receive.return_value = None
        mock_microbit.running_time.return_value = 0
        
        self.mp_runner = CodigoMicrobit('MP.py')
        self.MAX_HISTORIAL = self.mp_runner.get_var('MAX_HISTORIAL') # Debe ser 50
        self.MY_ID = self.mp_runner.get_var('MI_ID_PROPIO')

    def test_CB_01_gestion_historial_memoria(self):
        """CB-01: Historial no excede MAX_HISTORIAL (50)"""
        # 1. Llenamos artificialmente el historial hasta el límite
        historial = []
        for i in range(50):
            historial.append( (99, i, i) ) # Datos dummy
        
        self.mp_runner.set_var('historial', historial)
        
        # 2. Forzamos un envío de radio (que añade al historial)
        # Usamos la función interna enviar_mensaje si es posible, o forzamos un evento
        # Para hacerlo fácil, simulamos recibir un mensaje ajeno que se reenvía
        msg = f"6:999:100:888" # Mensaje ajeno
        mock_radio.receive.return_value = msg
        
        self.mp_runner.ejecutar_bucle()
        
        # 3. Verificamos variables internas
        historial_actual = self.mp_runner.get_var('historial')
        
        # Debe seguir siendo 50 (se borró el viejo y entró el nuevo)
        # Ojo: Si el código añade antes de borrar, podría ser momentáneamente 51, 
        # pero al final del ciclo debe ser <= MAX_HISTORIAL si se implementó pop.
        self.assertLessEqual(len(historial_actual), 50)
        
        # Verificamos que entró el nuevo (clave de reenvío)
        # La clave es (tipo, origen, secuencia) -> (6, 999, 100)
        ultima_entrada = historial_actual[-1]
        self.assertEqual(ultima_entrada, (6, 999, 100))

    def test_CB_02_parsing_robustez(self):
        """CB-02: Parsing robusto ante mensajes corruptos (Exception handling)"""
        # Entrada: Basura que haría fallar a un split o int()
        mock_radio.receive.return_value = "BASURA_SIN_SEPARADORES"
        
        # Ejecutar: No debe lanzar excepción en el test (crash)
        try:
            self.mp_runner.ejecutar_bucle()
        except Exception as e:
            self.fail(f"El código falló al recibir basura: {e}")
            
        # Verificamos que el estado sigue siendo el mismo (no afectó lógica)
        # Asumimos estado inicial EN_REPOSO
        estado = self.mp_runner.get_var('estado_actual')
        self.assertEqual(estado, self.mp_runner.get_var('EN_REPOSO'))

    def test_CB_03_incremento_secuencia(self):
        """CB-03: Incremento de contador interno de secuencia"""
        # Obtenemos contador inicial
        seq_inicial = self.mp_runner.get_var('_CONTADOR_SECUENCIA')
        
        # Forzamos situación que envíe mensaje (ej: Golpe para pedir mesa)
        self.mp_runner.set_var('estado_actual', self.mp_runner.get_var('ESPERANDO_ASOCIACION'))
        self.mp_runner.set_var('esperando_confirmacion', False)
        mock_microbit.accelerometer.get_strength.return_value = 1200 # Golpe
        
        self.mp_runner.ejecutar_bucle()
        
        # Verificamos nuevo contador
        seq_final = self.mp_runner.get_var('_CONTADOR_SECUENCIA')
        
        # Sabemos que el golpe envía al menos 2 mensajes (tipo 3 y tipo 5)
        # o 3 veces el tipo 3 según el bucle for _ in range(3)
        self.assertGreater(seq_final, seq_inicial)

    def test_CB_04_blink_timer(self):
        """CB-04: Lógica de parpadeo (blink) no bloqueante"""
        self.mp_runner.set_var('estado_actual', self.mp_runner.get_var('COMIDA_LISTA'))
        self.mp_runner.set_var('ultimo_blink', 0)
        self.mp_runner.set_var('blink_state', False)
        
        # Simulamos que el tiempo ha avanzado más de 300ms
        mock_microbit.running_time.return_value = 350 
        
        self.mp_runner.ejecutar_bucle()
        
        # Verificamos cambio de estado interno
        nuevo_blink = self.mp_runner.get_var('blink_state')
        ultimo_t = self.mp_runner.get_var('ultimo_blink')
        
        self.assertTrue(nuevo_blink, "El estado blink debería haber cambiado a True")
        self.assertEqual(ultimo_t, 350, "ultimo_blink debió actualizarse")

if __name__ == '__main__':
    print("Ejecutando Test Suite Completa (Caja Negra + Caja Blanca)...")
    unittest.main()