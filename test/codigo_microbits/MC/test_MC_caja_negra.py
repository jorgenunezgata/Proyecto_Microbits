import sys
import pytest
from unittest.mock import MagicMock, patch

class FinDelTest(Exception):
    pass

@pytest.fixture
def entorno_mc():
    mock_microbit = MagicMock()
    mock_radio = MagicMock()
    mock_machine = MagicMock()
    mock_music = MagicMock()

    # CORRECCIÓN 1: Evitar TypeError (MagicMock > int)
    mock_microbit.running_time.return_value = 0

    # Parchear sys.modules es OBLIGATORIO para que funcione "import microbit"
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
        }
        yield mocks

def ejecutar_script(mocks):
    with open("MC.py", "r") as f:
        codigo = f.read()
    try:
        exec(codigo, mocks)
    except FinDelTest:
        pass
    except Exception as e:
        raise e

# --- TESTS ---

def test_CN_01_recepcion_pedido_propio(entorno_mc):
    """CN-01: Recibe pedido para mí -> Suena y Muestra info."""
    entorno_mc['machine'].unique_id.return_value = b'\x00\x00\x00c' # ID 99
    
    # CORRECCIÓN 2: Extendemos la lista de radio para que no se agote
    entorno_mc['radio'].receive.side_effect = ["7:10:1:99:50:5"] + [None] * 50
    
    # CORRECCIÓN 3: Aumentamos sleeps para superar la animación de diamantes (8 sleeps)
    entorno_mc['sleep'].side_effect = [None] * 20 + [FinDelTest] 

    ejecutar_script(entorno_mc)

    entorno_mc['music'].play.assert_any_call(entorno_mc['music'].BA_DING, wait=False)
    
    # Verificamos que llegó a mostrar el texto
    llamadas_display = [str(arg) for args, _ in entorno_mc['display'].scroll.call_args_list for arg in args]
    assert any("PEDIDO 50" in s for s in llamadas_display)

def test_CN_02_confirmacion_recogida(entorno_mc):
    """CN-02: Recibe confirmación -> Limpia pedido y muestra cara feliz."""
    entorno_mc['machine'].unique_id.return_value = b'\x00\x00\x00c'
    
    # Llega pedido -> Animación -> Llega Confirmación -> Fin
    entorno_mc['radio'].receive.side_effect = [
        "7:10:1:99:50:5", # Pedido
        "8:20:2:50",      # Confirmación
    ] + [None] * 50       # Relleno
    
    # Muchos sleeps para procesar la animación del pedido y luego la confirmación
    entorno_mc['sleep'].side_effect = [None]*30 + [FinDelTest]

    ejecutar_script(entorno_mc)

    entorno_mc['display'].show.assert_any_call(entorno_mc['Image'].YES)

def test_CN_03_reenvio_mesh(entorno_mc):
    """CN-03: Mensaje para otro -> Se reenvía."""
    entorno_mc['machine'].unique_id.return_value = b'\x00\x00\x00c'
    
    msg_ajeno = "7:10:1:88:50:5"
    # Este caso es rápido, no entra en animación, requiere menos sleeps/nones
    entorno_mc['radio'].receive.side_effect = [msg_ajeno] + [None] * 10
    entorno_mc['sleep'].side_effect = [None, None, FinDelTest]

    ejecutar_script(entorno_mc)

    entorno_mc['radio'].send.assert_called_with(msg_ajeno)
    entorno_mc['music'].play.assert_not_called()

def test_CN_05_mensaje_basura(entorno_mc):
    """CN-05: Mensaje corrupto -> No crashea."""
    entorno_mc['radio'].receive.return_value = "BASURA:ZZZ"
    entorno_mc['sleep'].side_effect = [FinDelTest]

    ejecutar_script(entorno_mc)