import sys
import pytest
from unittest.mock import MagicMock, patch

# Definimos una excepción real para poder capturarla en los try/except del código
class MockGraphicsError(Exception):
    pass

@pytest.fixture
def entorno_gui():
    """
    Configura el entorno simulando la librería graphics y requests.
    Inyecta explícitamente las clases gráficas para evitar NameError.
    """
    mock_graphics = MagicMock()
    mock_requests = MagicMock()
    mock_time = MagicMock()
    
    # 1. Configuración de los objetos gráficos
    # GraphWin debe ser un Mock que devuelva una instancia Mock al llamarse
    mock_graphics.GraphWin.return_value = MagicMock()
    
    # Point debe devolver un objeto con métodos getX() y getY()
    mock_point_instance = MagicMock()
    mock_point_instance.getX.return_value = 100
    mock_point_instance.getY.return_value = 100
    mock_graphics.Point.return_value = mock_point_instance
    
    # Entry debe devolver instancia
    mock_graphics.Entry.return_value = MagicMock()

    # 2. Parcheamos sys.modules para que las importaciones no fallen
    with patch.dict(sys.modules, {
        'graphics': mock_graphics,
        'requests': mock_requests,
        'time': mock_time
    }):
        # 3. Preparamos el diccionario de globales (namespace)
        mocks = {
            'graphics': mock_graphics,
            'requests': mock_requests,
            'time': mock_time,
            '__name__': '__test__', # Evita que arranque el main()
            
            # --- INYECCIÓN EXPLÍCITA DE CLASES GRÁFICAS ---
            # Esto soluciona el error "NameError: name 'GraphWin' is not defined"
            'GraphWin': mock_graphics.GraphWin,
            'Point': mock_graphics.Point,
            'Rectangle': mock_graphics.Rectangle,
            'Text': mock_graphics.Text,
            'Entry': mock_graphics.Entry,
            'GraphicsError': MockGraphicsError
        }
        yield mocks

def cargar_funciones(mocks):
    """
    Lee el archivo y lo ejecuta en el contexto de 'mocks'.
    Devuelve el diccionario actualizado con las funciones del usuario.
    """
    with open("interfaz_mostrador.py", "r") as f:
        codigo = f.read()
    exec(codigo, mocks)
    return mocks

# ==============================================================================
# TESTS DE CAJA BLANCA (Lógica Interna)
# ==============================================================================

def test_CB_01_api_post_excepcion(entorno_gui):
    """CB-01: api_post devuelve False si requests lanza excepción."""
    modulo = cargar_funciones(entorno_gui)
    api_post = modulo['api_post']
    
    # Simulamos fallo de red
    entorno_gui['requests'].post.side_effect = Exception("Error Red")
    
    resultado = api_post("/test", {})
    assert resultado is False

def test_CB_02_pedir_input_validacion(entorno_gui):
    """CB-02: pedir_input valida que sea número si se requiere."""
    modulo = cargar_funciones(entorno_gui)
    pedir_input = modulo['pedir_input']
    
    win_mock = MagicMock()
    # Simulamos que usuario presiona Enter ("Return") inmediatamente
    win_mock.getKey.return_value = "Return" 
    
    # Configuramos el Entry simulado para que devuelva texto no numérico
    # 'Entry' en el entorno es el constructor (Mock), su return_value es la instancia
    mock_entry_instance = entorno_gui['Entry'].return_value
    mock_entry_instance.getText.return_value = "texto_invalido"
    
    # Ejecutamos la función
    res = pedir_input(win_mock, "Titulo", es_numero=True)
    
    # Debe devolver None porque "texto_invalido" no es un número
    assert res is None

def test_CB_03_click_en_logica(entorno_gui):
    """CB-03: click_en verifica correctamente si un punto está dentro de un rect."""
    modulo = cargar_funciones(entorno_gui)
    Interfaz = modulo['Interfaz']
    
    # Instanciamos la clase (usará los mocks de GraphWin inyectados)
    app = Interfaz()
    
    # Creamos un rectángulo simulado (10,10) a (50,50)
    mock_rect = MagicMock()
    mock_rect.getP1.return_value.getX.return_value = 10
    mock_rect.getP1.return_value.getY.return_value = 10
    mock_rect.getP2.return_value.getX.return_value = 50
    mock_rect.getP2.return_value.getY.return_value = 50
    
    # Caso 1: Punto dentro (30,30)
    pt_in = MagicMock()
    pt_in.getX.return_value = 30
    pt_in.getY.return_value = 30
    assert app.click_en(pt_in, mock_rect) is True
    
    # Caso 2: Punto fuera (60,60)
    pt_out = MagicMock()
    pt_out.getX.return_value = 60
    pt_out.getY.return_value = 60
    assert app.click_en(pt_out, mock_rect) is False

def test_CB_semaphoro_colores(entorno_gui):
    """CB-04, 05, 06: Verifica lógica de colores (Rojo/Amarillo/Naranja)."""
    modulo = cargar_funciones(entorno_gui)
    app = modulo['Interfaz']()
    
    # Inyectamos una mesa gráfica falsa (ID 1) en el diccionario de la app
    mock_gfx = {"rect": MagicMock(), "t_info": MagicMock(), "t_id": MagicMock()}
    app.mesas_gfx = {1: mock_gfx}
    
    # --- PRUEBA ROJO (0 listos) ---
    data_rojo = {"tables": [{"table_id": 1, "active_orders": [{"status": "COOKING"}]}]}
    entorno_gui['requests'].get.return_value.json.return_value = data_rojo
    entorno_gui['requests'].get.return_value.ok = True
    
    app.actualizar()
    mock_gfx["rect"].setFill.assert_called_with("#ff9999")
    
    # --- PRUEBA AMARILLO (Mixto) ---
    data_amarillo = {"tables": [{"table_id": 1, "active_orders": [
        {"status": "COOKING"}, {"status": "READY"}
    ]}]}
    entorno_gui['requests'].get.return_value.json.return_value = data_amarillo
    
    app.actualizar()
    mock_gfx["rect"].setFill.assert_called_with("#ffff99")
    
    # --- PRUEBA NARANJA (Todos listos) ---
    data_naranja = {"tables": [{"table_id": 1, "active_orders": [{"status": "READY"}]}]}
    entorno_gui['requests'].get.return_value.json.return_value = data_naranja
    
    app.actualizar()
    mock_gfx["rect"].setFill.assert_called_with("orange")