"""Nodo suscriptor de ROS 2 para capturar y almacenar imágenes distintas."""

from pathlib import Path
import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge, CvBridgeError
from rclpy.node import Node
from sensor_msgs.msg import Image


class ImageSubscriber(Node):
    """Suscriptor que captura un número objetivo de imágenes diferentes entre sí."""

    TOPIC_NAME: str = "/image_raw"
    QUEUE_SIZE: int = 10
    TARGET_IMAGE_COUNT: int = 10
    # Umbral de diferencia media por canal (0-255) para descartar ruido o duplicados
    DIFFERENCE_THRESHOLD: float = 15.0
    OUTPUT_DIR: Path = Path.home() / "ros_workspace" / "images" / "captured"
    IMAGE_ENCODING: str = "bgr8"

    def __init__(self) -> None:
        """Inicializa el nodo, el puente CvBridge y la suscripción al topic."""
        super().__init__("image_subscriber")
        self._bridge: CvBridge = CvBridge()
        self._saved_images: list[np.ndarray] = []
        self._completed: bool = False

        # Crea la carpeta de salida si no existe
        self.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        self._subscription = self.create_subscription(
            Image,
            self.TOPIC_NAME,
            self._image_callback,
            self.QUEUE_SIZE,
        )
        self.get_logger().info(
            f"Escuchando en {self.TOPIC_NAME}. Objetivo: {self.TARGET_IMAGE_COUNT} imágenes distintas."
        )

    def _is_different_from_saved(self, candidate: np.ndarray) -> bool:
        """Compara la imagen candidata contra todas las ya guardadas.

        Args:
            candidate: Imagen actual en formato OpenCV (BGR).

        Returns:
            True si es suficientemente distinta a todas las anteriores, False si no.
        """
        for previous_image in self._saved_images:
            if candidate.shape != previous_image.shape:
                continue
            # Calculamos la diferencia absoluta píxel a píxel y su media en los 3 canales BGR
            diff = cv2.absdiff(candidate, previous_image)
            mean_diff = float(np.mean(cv2.mean(diff)[:3]))
            if mean_diff < self.DIFFERENCE_THRESHOLD:
                return False
        return True

    def _save_image(self, image: np.ndarray, index: int) -> bool:
        """Guarda una imagen en disco en formato PNG.

        Args:
            image: Imagen en formato OpenCV.
            index: Número secuencial de la imagen.

        Returns:
            True si se guardó correctamente, False en caso de error.
        """
        file_path = self.OUTPUT_DIR / f"imagen_{index:02d}.png"
        return bool(cv2.imwrite(str(file_path), image))

    def _image_callback(self, msg: Image) -> None:
        """Procesa cada mensaje de imagen recibido desde ROS 2.

        Args:
            msg: Mensaje sensor_msgs/msg/Image recibido del topic.
        """
        if self._completed:
            return

        try:
            cv_image: np.ndarray = self._bridge.imgmsg_to_cv2(
                msg, desired_encoding=self.IMAGE_ENCODING
            )
        except CvBridgeError as error:
            self.get_logger().error(f"Error al convertir la imagen con cv_bridge: {error}")
            return

        if not self._is_different_from_saved(cv_image):
            return

        next_index = len(self._saved_images) + 1
        if self._save_image(cv_image, next_index):
            self._saved_images.append(cv_image)
            self.get_logger().info(
                f"Imagen {next_index}/{self.TARGET_IMAGE_COUNT} guardada correctamente."
            )

            if len(self._saved_images) >= self.TARGET_IMAGE_COUNT:
                self._completed = True
                self.get_logger().info(
                    f"Captura completada. 10 imágenes guardadas en: {self.OUTPUT_DIR}"
                )
        else:
            self.get_logger().error(f"No se pudo guardar la imagen {next_index}.")


def main(args: list[str] | None = None) -> None:
    """Punto de entrada principal del nodo suscriptor."""
    rclpy.init(args=args)
    node = ImageSubscriber()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()