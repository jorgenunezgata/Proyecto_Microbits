# 🍽️ HitEat

Este proyecto implementa un sistema distribuido de avisadores para restaurantes utilizando placas **BBC Micro:bit** comunicadas por radiofrecuencia (Red Mesh) y un servidor central en **Python**.

El sistema permite la localización automática de clientes en mesas mediante detección de gestos (algoritmo DTW), gestión de pedidos en cocina y aviso a camareros mediante dispositivos *wearables*.

## 🚀 Características Principales

* **Red Mesh Descentralizada:** Comunicación robusta entre múltiples dispositivos Microbit con sistema de reenvío de mensajes y gestión de historial para evitar duplicados.
* **Detección de Mesa por Gestos (DTW):** Algoritmo *Dynamic Time Warping* para asociar el avisador del cliente (MP) con la mesa (MMe) comparando patrones de vibración sincronizados.
* **Interfaz Gráfica de Gestión:** Panel de control para el mostrador desarrollado en Python (`graphics.py`) conectado a una API REST (Flask).
* **Gestión de Estados:** Base de datos SQLite para persistencia de pedidos, mesas, camareros y turnos.
* **Notificaciones Inteligentes:** Avisos visuales y sonoros para los camareros, con recordatorios automáticos si un pedido no se recoge.

## 🛠️ Arquitectura del Sistema

### Hardware (Microbits)
El sistema utiliza 4 roles de Microbit funcionando simultáneamente:
1.  **MMo (Microbit Mostrador):** Gateway que conecta la red de radio con el servidor PC vía Serial/USB.
2.  **MP (Microbit Pedido):** Dispositivo que lleva el cliente. Detecta golpes y recibe avisos.
3.  **MMe (Microbit Mesa):** Instalado en cada mesa. Escucha vibraciones para la asociación.
4.  **MC (Microbit Camarero):** Wearable del camarero. Recibe avisos de pedidos listos.

### Diagrama de Comunicación

```text
      [CLIENTE]              [CAMARERO]
          |                      ^
      (Golpe)                (Aviso)
          v                      |
    +-----------+          +-----------+
    |    MP     |  < - - > |    MC     |
    +-----------+          +-----------+
          ^                      ^
          : (Radio RF / Mesh)    :
          v                      v
    +-----------+          +-----------+
    |    MMe    | - - - -> |    MMo    | <==USB==> [PC / SERVIDOR]
    +-----------+          +-----------+              |
       (Mesa)              (Mostrador)             [Base de Datos]
                                                      |
                                                   [Interfaz]
```

## 📋 Requisitos e Instalación

### 1. Clonar el repositorio
```bash
git clone [https://gitlab.eif.urjc.es/miriam/proyecto-isi.git]
cd [proyecto-isi]
```

### 2. Activar el Entorno Virtual
Este proyecto ya incluye un entorno virtual preconfigurado con todas las librerías necesarias (`flask`, `pyserial`, `requests`) y el archivo `graphics.py`. No es necesario instalar nada, solo activar el entorno:

**En Windows:**
```bash
.\src\backend\venv\Scripts\activate
```
*(Nota: Si tu carpeta de entorno se llama diferente, ajusta la ruta).*

**En macOS / Linux:**
```bash
source src/backend/venv/bin/activate
```

### 3. Flashear los Microbits
Carga el código correspondiente (archivos `.py`) en cada placa utilizando [Python Editor for Microbit](https://python.microbit.org/):
* `MP.py` → Avisadores de clientes.
* `MMe.py` → Mesas.
* `MC.py` → Camareros.
* `MMo.py` → Gateway (conectado al PC).

> **Nota:** Para verificar el ID único de cada dispositivo sin reiniciarlo, pulsa el **Botón B** en cualquier momento.

## ⚙️ Configuración y Ejecución

### 1. Inicializar Base de Datos
Crea las tablas e inserta los datos de prueba (mesas y camareros). Asegúrate de haber editado `init_db.py` con los IDs reales de tus Microbits si es necesario.
```bash
python src/backend/init_db.py
```

### 2. Iniciar el Backend (Servidor)
Asegúrate de que el **MMo** está conectado por USB. Si no lo tienes, para probarlo en modo simulación.
```bash
python src/backend/app.py
```

Sino (en linux, sino cambiar nombre del puerto al que corresponda):
```bash
python MICROBIT_PORT=/dev/ttyACM0 python3 app.py
```

### 3. Iniciar la Interfaz de Mostrador
En una nueva terminal (con el entorno activado):
```bash
python src/interfaz/interfaz_mostrador.py
```

## 📖 Guía de Uso

1.  **Inicio de Turno:** Enciende todos los Microbits. Pulsa el **Botón B** en los MPs para despertarlos del modo reposo (pasan de `-` a `♪`).
2.  **Asignar Pedido:** En la interfaz, crea un pedido y asigna el ID del MP que le das al cliente.
3.  **Asociación:** El cliente se sienta y golpea el MP contra la mesa. El sistema detecta la ubicación mediante DTW y actualiza la interfaz automáticamente.
4.  **Cocina:** Cuando el pedido está listo, pulsa "PEDIDO LISTO" en la interfaz y selecciona un camarero libre.
5.  **Entrega:** El MC del camarero suena y vibra. Al entregar la comida, el camarero pulsa el **Botón A** en el MP del cliente para finalizar el ciclo.
6.  **Cambio de Mesa:** Si el cliente cambia de mesa, pulsa el **Botón A** en el MP (mientras espera comida) para reactivar la asociación y golpea en la nueva mesa.

## ✒️ Autores

* **Miriam Tirado Bueno**
* **Jorge Núñez Gata**
* **Pedro Cao Belinchón**
* **Agustín Gino Viroga Bracco**
* **Juan Ignacio Izquierdo Gallo**