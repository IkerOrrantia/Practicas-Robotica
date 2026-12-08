# Práctica 2: Ingesta, Calibración y Procesamiento de Imágenes con ROS 2

Paquete de ROS 2 Jazzy (`practica2_vision`) desarrollado para la asignatura de **Robótica y Automatización Inteligente** (Máster Universitario en Computación y Sistemas Inteligentes, Universidad de Deusto).

El paquete implementa un flujo completo de visión artificial en ROS 2:
1. Publicación de vídeo desde una cámara USB mediante `usb_cam`.
2. Suscripción e ingesta de 10 imágenes distintas entre sí (`image_subscriber`).
3. Calibración de la cámara con `camera_calibration`.
4. Corrección de distorsión con OpenCV y `cv_bridge` (`image_processor`).

---

## Estructura del paquete

```text
practica2_vision/
├── config/
│   └── camera_calibration.yaml     # Parámetros intrínsecos y de distorsión reales
├── practica2_vision/
│   ├── __init__.py
│   ├── image_subscriber.py         # Nodo suscriptor (captura 10 imágenes distintas)
│   └── image_processor.py          # Nodo procesador (undistort con OpenCV y cv_bridge)
├── package.xml
├── setup.cfg
└── setup.py
```

Las evidencias generadas se almacenan en:
- `ros_workspace/images/captured/` → 10 imágenes PNG distintas (`imagen_01.png` a `imagen_10.png`).
- `ros_workspace/images/corrected/` → Comparativa `original.png` y `corrected.png`.

---

## Requisitos y preparación del entorno

1. **Arrancar el contenedor Docker** desde la raíz del repositorio base:
   - Windows: `.\lab.bat iniciar`
   - Linux/macOS: `./lab.sh iniciar`
   - Escritorio gráfico (noVNC): `http://localhost:6081` (contraseña: `laboratorio`).

2. **Exposición de cámara USB en Windows (WSL 2 + Docker):**
   - Compartir la webcam con WSL 2 usando `usbipd` (desde PowerShell como Administrador):
     ```powershell
     usbipd list
     usbipd bind --busid <BUSID>
     usbipd attach --wsl --busid <BUSID>
     ```
   - Exponer `/dev/video0` y `/dev/video1` en el servicio `desktop` de `docker-compose.yml`.

3. **Instalar `camera_calibration` (si no está presente en el contenedor):**
   ```bash
   sudo apt update
   sudo apt install -y ros-jazzy-camera-calibration
   ```

---

## Compilación

Dentro de una terminal del contenedor (`.\lab.bat terminal`):

```bash
cd ~/ros_workspace
colcon build --symlink-install --packages-select practica2_vision
source install/setup.bash
```

*(Recuerda ejecutar `source ~/ros_workspace/install/setup.bash` en cada terminal nueva).*

---

## Ejecución paso a paso

### 1. Lanzar el publicador de cámara (`usb_cam`)
En la **Terminal 1** del contenedor:
```bash
ros2 run usb_cam usb_cam_node_exe --ros-args -p pixel_format:=mjpeg2rgb -p framerate:=15.0
```

Para verificar que el topic está activo:
```bash
ros2 topic list
ros2 topic info /image_raw
ros2 topic hz /image_raw
```

### 2. Capturar 10 imágenes distintas (`image_subscriber`)
Con `usb_cam` activo, en la **Terminal 2** del contenedor:
```bash
source ~/ros_workspace/install/setup.bash
ros2 run practica2_vision image_subscriber
```
El nodo convierte cada mensaje con `cv_bridge`, compara cada imagen candidata con todas las almacenadas mediante `cv2.absdiff` (umbral de diferencia media `15.0`) y guarda 10 imágenes únicas en `~/ros_workspace/images/captured/`.

### 3. Calibrar la cámara (`camera_calibration`)
Desde una terminal dentro del escritorio noVNC (`http://localhost:6081`), sustituyendo `--size` y `--square` por las dimensiones reales del tablero de ajedrez:
```bash
ros2 run camera_calibration cameracalibrator \
  --size 9x6 --square 0.025 --no-service-check \
  --ros-args -r image:=/image_raw
```
Tras pulsar **CALIBRATE** y **SAVE**, extraer el archivo de calibración:
```bash
mkdir -p ~/ros_workspace/src/practica2_vision/config
tar -xzf /tmp/calibrationdata.tar.gz -C /tmp ost.yaml
cp /tmp/ost.yaml ~/ros_workspace/src/practica2_vision/config/camera_calibration.yaml
```

### 4. Corregir las imágenes con OpenCV (`image_processor`)
Con `usb_cam` activo, en la **Terminal 2** del contenedor:
```bash
source ~/ros_workspace/install/setup.bash
ros2 run practica2_vision image_processor
```
El nodo lee `config/camera_calibration.yaml`, convierte los mensajes de `/image_raw` mediante `cv_bridge`, aplica `cv2.undistort`, publica el resultado en `/image_corrected` y guarda `original.png` y `corrected.png` en `~/ros_workspace/images/corrected/`.

---

## Verificación de nodos y topics

Con los nodos en ejecución, se puede inspeccionar el grafo de comunicaciones:
```bash
ros2 node list
ros2 run rqt_graph rqt_graph
```

## Autores
- **Nombre Apellido 1** (`@usuario_github_1`)
- **Nombre Apellido 2** (`@usuario_github_2`)