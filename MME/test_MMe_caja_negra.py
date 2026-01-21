import pytest


def test_blackbox_MP_envia_tipo3_y_MMe_emite_tipo4(mocker, microbit_stubs, roles):

    # 1) Preparación
    import mesa as dut

    dut.MAX_SAMPLES = 3
    dut.SAMPLE_MS = 1

    # Mocks HW
    display = mocker.Mock()
    mocker.patch("mesa.display", display)

    accel = mocker.Mock()
    accel.get_z.side_effect = [100, 200, 300]
    mocker.patch("mesa.accelerometer", accel)

    mocker.patch("mesa.sleep", return_value=None)
    mocker.patch("mesa.running_time", return_value=99999)

    button_b = mocker.Mock()
    button_b.was_pressed.return_value = False
    mocker.patch("mesa.button_b", button_b)

    # Radio send
    dut.MI_ID_PROPIO = roles["MMe"]
    radio_send = mocker.patch("mesa.radio.send")

    # Entrada: un tipo 3 y luego paramos el bucle
    msg = dut.Mensaje(3, id_origen=roles["MP"], secuencia=1, info=[roles["MP"]])
    recv = mocker.patch("mesa.recibir_mensaje")
    recv.side_effect = [msg, StopIteration]

    # No probamos configurar_radio en caja negra aquí
    mocker.patch("mesa.configurar_radio", return_value=None)

    # 2) Ejecución
    with pytest.raises(StopIteration):
        dut.main()

    # 3) Verificación: se envió un Tipo 4
    sent_packets = [c.args[0] for c in radio_send.call_args_list]
    assert any(p.startswith("4:") for p in sent_packets)

    # Verificación adicional: incluye el id_mp en el payload
    # (sin depender del formato exacto más allá del protocolo)
    assert any(f":{roles['MP']}:" in (p + ":") for p in sent_packets if p.startswith("4:"))


def test_blackbox_cooldown_impide_enviar_tipo4(mocker, microbit_stubs, roles):

    # 1) Preparación
    import mesa as dut

    dut.MAX_SAMPLES = 2
    dut.SAMPLE_MS = 1
    dut.COOLDOWN_MS = 1500

    display = mocker.Mock()
    mocker.patch("mesa.display", display)

    mocker.patch("mesa.running_time", return_value=100)
    dut.last_assoc_ms = 0  # 100 - 0 < 1500 => cooldown activo

    button_b = mocker.Mock()
    button_b.was_pressed.return_value = False
    mocker.patch("mesa.button_b", button_b)

    dut.MI_ID_PROPIO = roles["MMe"]
    radio_send = mocker.patch("mesa.radio.send")

    msg = dut.Mensaje(3, id_origen=roles["MP"], secuencia=2, info=[roles["MP"]])
    recv = mocker.patch("mesa.recibir_mensaje")
    recv.side_effect = [msg, StopIteration]

    mocker.patch("mesa.configurar_radio", return_value=None)
    mocker.patch("mesa.sleep", return_value=None)

    # 2) Ejecución
    with pytest.raises(StopIteration):
        dut.main()

    # 3) Verificación: no hay Tipo 4 en lo enviado
    sent_packets = [c.args[0] for c in radio_send.call_args_list]
    assert not any(p.startswith("4:") for p in sent_packets)


def test_blackbox_mesh_reenvia_tipo7_de_MMo(mocker, microbit_stubs, roles):

    # 1) Preparación
    import mesa as dut

    dut.MI_ID_PROPIO = roles["MMe"]
    radio_send = mocker.patch("mesa.radio.send")

    msg7 = dut.Mensaje(7, id_origen=roles["MMo"], secuencia=10, info=[roles["MC"], roles["MP"], roles["MMe"]])

    # 2) Ejecución
    dut.reenviar_si_mesh(msg7)

    # 3) Verificación
    sent_packets = [c.args[0] for c in radio_send.call_args_list]
    assert any(p.startswith("7:") for p in sent_packets)
