import pytest


def test_whitebox_recibir_mensaje_parsea_tipo3_de_MP(mocker, microbit_stubs, roles):

    # 1) Preparación
    import mesa as dut

    radio_receive = mocker.patch("mesa.radio.receive")
    radio_receive.return_value = f"3:{roles['MP']}:5:{roles['MP']}"

    # 2) Ejecución
    msg = dut.recibir_mensaje()

    # 3) Verificación
    assert msg is not None
    assert msg.tipo == 3
    assert msg.id_origen == roles["MP"]
    assert msg.secuencia == 5
    assert msg.id_mp == roles["MP"]


def test_whitebox_configurar_radio_setea_id_y_config(mocker, microbit_stubs):
    # 1) Preparación
    import mesa as dut

    machine_unique = mocker.patch(
        "mesa.machine.unique_id",
        return_value=b"\x00\x00\x00\x00\x00\x00\x04\xd2"  # 1234
    )
    radio_on = mocker.patch("mesa.radio.on")
    radio_config = mocker.patch("mesa.radio.config")

    # 2) Ejecución
    dut.configurar_radio(grupo=7)

    # 3) Verificación
    assert dut.MI_ID_PROPIO == 1234 % 10000
    radio_on.assert_called_once()
    radio_config.assert_called_once_with(group=7, length=251)
    machine_unique.assert_called_once()


def test_whitebox_capturar_aceleraciones_lee_Z_n_veces(mocker, microbit_stubs):

    # 1) Preparación
    import mesa as dut

    dut.MAX_SAMPLES = 4
    dut.SAMPLE_MS = 1

    display = mocker.Mock()
    mocker.patch("mesa.display", display)

    accel = mocker.Mock()
    accel.get_z.side_effect = [10, 20, 30, 40]
    mocker.patch("mesa.accelerometer", accel)

    mock_sleep = mocker.patch("mesa.sleep", return_value=None)

    # 2) Ejecución
    data = dut.capturar_aceleraciones()

    # 3) Verificación
    assert data == [10, 20, 30, 40]
    assert accel.get_z.call_count == 4
    assert mock_sleep.call_count == 4

    # Si tu implementación hace clear() lo verificamos suave
    assert display.clear.call_count in (0, 1)


def test_whitebox_reenviar_mesh_reenvia_tipo3_segun_implementacion_actual(mocker, microbit_stubs, roles):

    # 1) Preparación
    import mesa as dut

    dut.MI_ID_PROPIO = roles["MMe"]
    send = mocker.patch("mesa.radio.send")

    msg = dut.Mensaje(3, id_origen=roles["MMe"], secuencia=1, info=[roles["MP"]])

    # 2) Ejecución
    dut.reenviar_si_mesh(msg)

    # 3) Verificación
    assert send.call_count == 1
    assert send.call_args.args[0].startswith("3:")


def test_whitebox_enviar_mensaje_formato_y_secuencia(mocker, microbit_stubs, roles):
    
    # 1) Preparación
    import mesa as dut

    dut.MI_ID_PROPIO = roles["MMe"]
    dut._CONTADOR_SECUENCIA = 0
    send = mocker.patch("mesa.radio.send")

    # 2) Ejecución
    dut.enviar_mensaje(4, [roles["MMe"], roles["MP"], 1, 2, 3])

    # 3) Verificación
    send.assert_called_once()
    packet = send.call_args.args[0]
    assert packet.startswith(f"4:{roles['MMe']}:1:")
    assert packet.endswith(f"{roles['MMe']}:{roles['MP']}:1:2:3")
