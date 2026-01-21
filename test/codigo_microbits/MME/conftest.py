import sys
import types
import pytest


@pytest.fixture
def roles():
    """
    Roles del proyecto (para legibilidad y trazabilidad en pruebas):
    - MP  : Microbit Pedido
    - MMe : Microbit Mesa (SUT)
    - MMo : Microbit Mostrador
    - MC  : Microbit Camarero
    """
    return {"MP": 1111, "MMe": 2222, "MMo": 3333, "MC": 4444}


@pytest.fixture
def microbit_stubs(monkeypatch):
    """
    Stub mínimo de módulos de HW para poder importar el SUT en PC.
    En tests se sustituye con mocks usando mocker.patch(...).
    """
    microbit = types.ModuleType("microbit")

    class _Image:
        TARGET = "IMG_TARGET"
        SQUARE_SMALL = "IMG_SQUARE_SMALL"  # necesario por mesa.main()

    microbit.Image = _Image

    microbit.display = None
    microbit.accelerometer = None
    microbit.button_a = None
    microbit.button_b = None
    microbit.sleep = None
    microbit.running_time = None

    radio = types.ModuleType("radio")
    radio.on = None
    radio.config = None
    radio.send = None
    radio.receive = None

    machine = types.ModuleType("machine")
    machine.unique_id = None

    monkeypatch.setitem(sys.modules, "microbit", microbit)
    monkeypatch.setitem(sys.modules, "radio", radio)
    monkeypatch.setitem(sys.modules, "machine", machine)

    return {"microbit": microbit, "radio": radio, "machine": machine}
