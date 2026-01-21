import sys
import pytest
from unittest.mock import MagicMock, patch

# Excepción para cortar la ejecución si entramos en main()
class FinDelTest(Exception):
    pass

@pytest.fixture
def entorno_mmo():
    """
    Configura el entorno simulado exponiendo las funciones internas.
    """
    mock_microbit = MagicMock()
    mock_radio = MagicMock()
    mock_machine = MagicMock()
    mock_uart = MagicMock()
    
    # Evitar errores de tipo matemático
    mock_microbit.running_time.return_value = 0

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
            
            # TRUCO DE CAJA BLANCA:
            # Usamos '__test__' para que el if __name__ == "__main__": 
            # del final de MMo.py NO se ejecute automáticamente.
            '__name__': '__test__',
            
            'display': mock_microbit.display,
            'button_a': mock_microbit.button_a,
            'Image': mock_microbit.Image,
            'sleep': mock_microbit.sleep,
            'running_time': mock_microbit.running_time,
            'uart': mock_uart 
        }
        
        with patch('builtins.print'):
            yield mocks

def cargar_funciones(mocks):
    """
    Lee MMo.py y ejecuta sus definiciones para que estén disponibles en 'mocks'.
    """
    with open("MMo.py", "r") as f:
        codigo = f.read()
    try:
        exec(codigo, mocks)
    except Exception as e:
        raise e

# ==============================================================================
# TESTS DE CAJA BLANCA (Algoritmos y Lógica Interna)
# ==============================================================================

def test_CB_01_dtw_identico(entorno_mmo):
    """CB-01: Prueba unitaria de la función dtw_distance."""
    cargar_funciones(entorno_mmo)
    dtw_func = entorno_mmo['dtw_distance']
    seq = [100, 200, 300, 200, 100]
    assert dtw_func(seq, seq) == 0

def test_CB_02_dtw_diferente(entorno_mmo):
    """CB-02: Prueba unitaria de la función dtw_distance."""
    cargar_funciones(entorno_mmo)
    dtw_func = entorno_mmo['dtw_distance']
    s1 = [0, 0, 0]
    s2 = [100, 100, 100]
    assert dtw_func(s1, s2) >= 300

def test_CB_03_centrar_onda(entorno_mmo):
    """CB-03: Prueba unitaria de la función centrar_onda."""
    cargar_funciones(entorno_mmo)
    centrar_func = entorno_mmo['centrar_onda']
    entrada = [110, 120, 130]
    assert centrar_func(entrada) == [-10, 0, 10]

def test_CB_04_parsear_raw(entorno_mmo):
    """CB-04: Prueba unitaria de parsear_raw."""
    cargar_funciones(entorno_mmo)
    parsear_func = entorno_mmo['parsear_raw']
    raw = "4:10:1:50:99:100:200:300"
    msg = parsear_func(raw)
    
    assert msg is not None
    assert msg.tipo == 4
    assert msg.id_origen == 10
    assert msg.id_mme == 50
    assert msg.id_mp == 99
    assert msg.aceleraciones == [100, 200, 300]

def test_CB_05_historial_rechazo_propio(entorno_mmo):
    """
    CB-05: Verificación de lógica de filtrado en bucle.
    Si recibo un mensaje cuyo ORIGEN soy yo mismo, NO debe añadirse al historial.
    """
    cargar_funciones(entorno_mmo)
    
    mi_id = 1234
    
    # CORRECCIÓN: Configuramos el hardware para que al iniciar main(),
    # el ID calculado sea exactamente 1234.
    # (1234).to_bytes(4, 'big') genera los bytes necesarios.
    entorno_mmo['machine'].unique_id.return_value = (1234).to_bytes(4, 'big')
    
    # Simulamos recibir un mensaje enviado por MÍ MISMO (ID 1234)
    msg_propio = f"4:{mi_id}:1:0:0:0"
    entorno_mmo['radio'].receive.return_value = msg_propio
    
    # Forzamos salida del bucle tras la primera iteración
    entorno_mmo['sleep'].side_effect = FinDelTest
    
    # Ejecutamos main() manualmente
    try:
        entorno_mmo['main']()
    except FinDelTest:
        pass
    
    # VERIFICACIÓN:
    historial = entorno_mmo['historial']
    clave = (4, mi_id, 1)
    
    # El mensaje propio NO debe estar en el historial
    assert clave not in historial