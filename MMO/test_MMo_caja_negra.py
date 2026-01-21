import sys
import pytest
from unittest.mock import MagicMock, patch

# Excepción para salir del bucle infinito de main() de forma controlada
class FinDelTest(Exception):
    pass

@pytest.fixture
def entorno_mmo():
    """
    Configura el entorno simulado.
    """
    mock_microbit = MagicMock()
    mock_radio = MagicMock()
    mock_machine = MagicMock()
    mock_uart = MagicMock()
    
    # Valores por defecto
    mock_microbit.running_time.return_value = 0
    mock_uart.any.return_value = False 

    with patch.dict(sys.modules, {
        'microbit': mock_microbit,
        'radio': mock_radio,
        'machine': mock_machine
    }):
        mocks = {
            'microbit': mock_microbit,
            'radio': mock_radio,
            'machine': mock_machine,
            'uart': mock_uart,
            # IMPORTANTE: Forzamos __name__ a __main__ para que el script arranque
            '__name__': '__main__',
            'display': mock_microbit.display,
            'button_a': mock_microbit.button_a,
            'Image': mock_microbit.Image,
            'sleep': mock_microbit.sleep,
            'running_time': mock_microbit.running_time,
            'uart': mock_uart 
        }
        
        with patch('builtins.print') as mock_print:
            mocks['print'] = mock_print
            yield mocks

def ejecutar_script(mocks):
    with open("MMo.py", "r") as f:
        codigo = f.read()
    try:
        exec(codigo, mocks)
        
        # Si el script no arranca solo (por falta de if __name__), lo forzamos
        if 'main' in mocks:
             mocks['main']()
             
    except FinDelTest:
        pass # Salida esperada del bucle
    except Exception as e:
        raise e

# ==============================================================================
# TESTS DE CAJA NEGRA (Especificación Externa)
# ==============================================================================

def test_CN_01_match_exitoso(entorno_mmo):
    """
    CN-01: Flujo completo de Match (Emparejamiento).
    """
    entorno_mmo['machine'].unique_id.return_value = b'\x00\x01' # ID 1
    
    datos_golpe = "100:200:300:200:100"
    
    # Mensajes de entrada
    msg_mesa = f"4:10:1:50:99:{datos_golpe}"
    msg_mando = f"5:20:1:99:{datos_golpe}"
    
    # CORRECCIÓN: Aumentamos el relleno de [None] a 20 para evitar StopIteration
    entorno_mmo['radio'].receive.side_effect = [msg_mesa, msg_mando] + [None]*20
    
    # Sleeps suficientes para completar el proceso
    entorno_mmo['sleep'].side_effect = [None]*10 + [FinDelTest]
    
    ejecutar_script(entorno_mmo)
    
    # Verificaciones
    calls_uart = [str(c) for c in entorno_mmo['print'].mock_calls]
    assert any("ASSOC_OK" in c for c in calls_uart)
    
    calls_radio = [str(args[0]) for args, _ in entorno_mmo['radio'].send.call_args_list]
    assert any(c.startswith("6:") for c in calls_radio)

def test_CN_02_rechazo_baja_energia(entorno_mmo):
    """
    CN-02: Rechazo por señal plana (ruido).
    """
    entorno_mmo['machine'].unique_id.return_value = b'\x01'
    
    datos_planos = "100:100:100"
    msg_mesa = f"4:10:1:50:99:{datos_planos}"
    msg_mando = f"5:20:1:99:{datos_planos}"
    
    # CORRECCIÓN: Aumentamos el relleno de [None] a 20 (Antes era 5 y fallaba)
    entorno_mmo['radio'].receive.side_effect = [msg_mesa, msg_mando] + [None]*20
    
    entorno_mmo['sleep'].side_effect = [None]*10 + [FinDelTest]
    
    ejecutar_script(entorno_mmo)
    
    calls = [str(c) for c in entorno_mmo['print'].mock_calls]
    assert any("MATCH_REJECT" in c for c in calls)
    assert any("low_energy" in c for c in calls)

def test_CN_03_comando_usb(entorno_mmo):
    """
    CN-03: Comando UART -> Radio.
    """
    entorno_mmo['machine'].unique_id.return_value = b'\x01'
    entorno_mmo['radio'].receive.return_value = None
    
    # Simulamos datos UART
    entorno_mmo['uart'].any.side_effect = [True, False, False] 
    comando = b"CMD:SEND7:10:20:30:5\n"
    entorno_mmo['uart'].readline.return_value = comando
    
    entorno_mmo['sleep'].side_effect = [None, None, FinDelTest]
    
    ejecutar_script(entorno_mmo)
    
    # Verificar Radio
    radio_calls = [str(args[0]) for args, _ in entorno_mmo['radio'].send.call_args_list]
    assert any(":10:20:30:5" in c for c in radio_calls)
    
    # Verificar UART OK
    print_calls = [str(c) for c in entorno_mmo['print'].mock_calls]
    assert any("SEND7_CMD_OK" in c for c in print_calls)