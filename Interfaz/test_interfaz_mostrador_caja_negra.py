import sys
import pytest
from unittest.mock import MagicMock, patch

# Excepción para salir del bucle infinito app.run() limpiamente
class FinApp(Exception):
    pass

# Excepción falsa para simular GraphicsError
class MockGraphicsError(Exception):
    pass

@pytest.fixture
def entorno_gui():
    """
    Simula todo el entorno gráfico y de red para interfaz_mostrador.py
    """
    mock_graphics = MagicMock()
    mock_requests = MagicMock()
    mock_time = MagicMock()
    mock_threading = MagicMock()

    # Configuración de Mocks gráficos básicos
    mock_graphics.GraphWin.return_value = MagicMock()
    # Importante: Point debe devolver objetos con getX/getY para los tests de geometría
    mock_graphics.Point = MagicMock()
    mock_graphics.Rectangle = MagicMock()
    mock_graphics.Text = MagicMock()
    mock_graphics.Entry = MagicMock()
    
    with patch.dict(sys.modules, {
        'graphics': mock_graphics,
        'requests': mock_requests,
        'time': mock_time,
        'threading': mock_threading
    }):
        mocks = {
            'graphics': mock_graphics,
            'requests': mock_requests,
            'time': mock_time,
            'threading': mock_threading,
            '__name__': '__test__',
            
            # --- CORRECCIÓN 1: Inyección manual para 'from graphics import *' ---
            'GraphWin': mock_graphics.GraphWin,
            'Point': mock_graphics.Point,
            'Rectangle': mock_graphics.Rectangle,
            'Text': mock_graphics.Text,
            'Entry': mock_graphics.Entry,
            'GraphicsError': MockGraphicsError, # Usamos una clase de excepción real
        }
        yield mocks

def cargar_clase_interfaz(mocks):
    """Lee el archivo correcto: interfaz_mostrador.py"""
    with open("interfaz_mostrador.py", "r") as f:
        codigo = f.read()
    exec(codigo, mocks)
    return mocks['Interfaz']

# ==============================================================================
# TESTS DE CAJA NEGRA (Funcionalidad Externa)
# ==============================================================================

def test_CN_01_asignar_pedido(entorno_gui):
    """
    CN-01: Clic en 'NUEVO PEDIDO' -> Rellena datos -> Envía a API
    """
    # 1. Cargamos la clase
    Interfaz = cargar_clase_interfaz(entorno_gui)
    
    # --- CORRECCIÓN 2: Mockeamos pedir_input DESPUÉS de cargar el código ---
    # Si lo hacemos antes, exec() lo sobrescribe con la función real.
    entorno_gui['pedir_input'] = MagicMock(side_effect=["10", "5"])
    
    app = Interfaz()
    
    # 2. Simulamos Clic en el botón "Asignar"
    # checkMouse devuelve un punto (clic) y luego lanza FinApp para acabar el test
    app.win.checkMouse.side_effect = [MagicMock(), FinApp]
    
    # Forzamos que click_en devuelva True SOLO para el botón de asignar
    app.click_en = MagicMock(side_effect=lambda pt, btn: btn == app.btn_asignar)
    
    # 3. Simulamos respuesta API OK
    entorno_gui['requests'].post.return_value.ok = True

    # Ejecutamos
    try: app.run()
    except FinApp: pass
    except MockGraphicsError: pass