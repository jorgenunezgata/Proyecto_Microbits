import sys
import pytest
from unittest.mock import MagicMock, patch

# Excepción personalizada para salir del bucle infinito de forma controlada
class FinDelTest(Exception):
    pass

@pytest.fixture
def entorno_mc():
    """
    Prepara el entorno simulando que las librerías existen en el sistema.
    """
    mock_microbit = MagicMock()
    mock_radio = MagicMock()
    mock_machine = MagicMock()
    mock_music = MagicMock()

    # IMPORTANTE: running_time siempre debe devolver un int por defecto
    # para evitar TypeError al restar (Mock - int)
    mock_microbit.running_time.return_value = 0

    # Parcheamos sys.modules para que 'import microbit' no falle
    with patch.dict(sys.modules, {
        'microbit': mock_microbit,
        'radio': mock_radio,
        'machine': mock_machine,
        'music': mock_music
    }):
        mocks = {
            'microbit': mock_microbit,
            'radio': mock_radio,
            'machine': mock_machine,
            'music': mock_music,
            '__name__': '__test__',
            'display': mock_microbit.display,
            'button_b': mock_microbit.button_b,
            'Image': mock_microbit.Image,
            'sleep': mock_microbit.sleep,
            'running_time': mock_microbit.running_time,
            'pin0': MagicMock(), 
        }
        yield mocks

def ejecutar_script(mocks):
    """Lee y ejecuta MC.py usando el entorno mockeado."""
    with open("MC.py", "r") as f:
        codigo = f.read()
    try:
        exec(codigo, mocks)
    except FinDelTest:
        pass
    except Exception as e:
        raise e

# --- TESTS ---

def test_CB_01_fallback_num_pedido(entorno_mc):
    """CB-01: Si el mensaje tipo 7 es corto, usa id_mp como num_pedido."""
    entorno_mc['machine'].unique_id.return_value = b'\x00\x00\x00c' # ID 99
    
    # Mensaje corto: Tipo:Origen:Sec:MC:MP:Mesa (Falta num_pedido)
    entorno_mc['radio'].receive.side_effect = ["7:10:1:99:50:5"] + [None] * 50
    
    # Sleeps suficientes para la animación
    entorno_mc['sleep'].side_effect = [None] * 20 + [FinDelTest]

    ejecutar_script(entorno_mc)

    # Verificamos que se mostró "PEDIDO 50" (usó el ID_MP como fallback)
    llamadas = [str(arg) for args, _ in entorno_mc['display'].scroll.call_args_list for arg in args]
    assert any("PEDIDO 50" in s for s in llamadas)

def test_CB_02_filtro_duplicados(entorno_mc):
    """CB-02: Mensaje repetido no entra en la lógica."""
    entorno_mc['machine'].unique_id.return_value = b'\x00\x00\x00c'
    
    msg = "7:10:1:88:50:5" 
    entorno_mc['radio'].receive.side_effect = [msg, msg] + [None] * 10
    entorno_mc['sleep'].side_effect = [None, None, FinDelTest]

    ejecutar_script(entorno_mc)

    assert entorno_mc['radio'].send.call_count == 1

def test_CB_03_recordatorio_sonoro(entorno_mc):
    """CB-03: Si pasa el tiempo INTERVALO_RECORDATORIO, suena alarma."""
    entorno_mc['machine'].unique_id.return_value = b'\x00\x00\x00c'
    
    # Extendemos la lista de recepción
    entorno_mc['radio'].receive.side_effect = ["7:10:1:99:50:5"] + [None] * 50
    
    # Definimos la secuencia de tiempos (Aquí estaba el error de nombre 'ti')
    # Primeras llamadas devuelven 0, luego salta a 25000 para activar alarma
    tiempos = [0] * 20 + [25000] * 20
    entorno_mc['running_time'].side_effect = tiempos
    
    # Sleeps para aguantar animación + bucles
    entorno_mc['sleep'].side_effect = [None] * 30 + [FinDelTest]

    ejecutar_script(entorno_mc)

    entorno_mc['music'].play.assert_any_call(entorno_mc['music'].JUMP_UP, wait=False)

def test_CB_04_excepcion_parsing(entorno_mc):
    """CB-04: parsear_raw maneja excepciones internas."""
    entorno_mc['radio'].receive.return_value = "7:A" 
    entorno_mc['sleep'].side_effect = [FinDelTest]

    try:
        ejecutar_script(entorno_mc)
    except Exception as e:
        pytest.fail(f"El script falló con excepción no controlada: {e}")