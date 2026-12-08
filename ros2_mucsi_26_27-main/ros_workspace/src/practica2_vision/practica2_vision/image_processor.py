"""Nodo procesador de ROS 2 para corregir la distorsión de cámara con OpenCV."""

from pathlib import Path
import cv2
import numpy as np
import rclpy
import yaml
from cv_bridge import CvBridge, CvBridgeError
from rclpy.node import Node
from sensor_msgs.msg import Image


class ImageProcessor(Node):
    """Suscriptor que aplica los parámetros de calibración sobre las imágenes recibidas."""

    INPUT_TOPIC: str = "/image_raw"
    OUTPUT_TOPIC: str = "/image_corrected"
    QUEUE_SIZE: int = 10
    IMAGE_ENCODING: str = "bgr8"
    CALIBRATION_FILE: Path = (
        Path.home()
        / "ros_workspace"
        / "src"
        / "practica2_vision"
        / "config"
        / "camera_calibration.yaml"
    )
    OUTPUT_DIR: Path = Path.home() / "ros_workspace" / "images" / "corrected"

    def __init__(self) -> None:
        """Inicializa el nodo, carga la calibración y configura suscripción y publicación."""
        super().__init__("image_processor")
        self._bridge: CvBridge = CvBridge()
        self._saved_evidence: bool = False
        self._camera_matrix: np.ndarray | None = None
        self._dist_coeffs: np.ndarray | None = None
        self._calibrated_size: tuple[int, int] | None = None

        self.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        self._load_calibration_parameters()

        self._publisher = self.create_publisher(
            Image, self.OUTPUT_TOPIC, self.QUEUE_SIZE
        )
        self._subscription = self.create_subscription(
            Image,
            self.INPUT_TOPIC,
            self._image_callback,
            self.QUEUE_SIZE,
        )
        self.get_logger().info(
            f"Escuchando en {self.INPUT_TOPIC} y publicando corregida en {self.OUTPUT_TOPIC}."
        )

    def _load_calibration_parameters(self) -> None:
        """Carga la matriz intrínseca y los coeficientes de distorsión desde el YAML."""
        if not self.CALIBRATION_FILE.exists():
            self.get_logger().error(
                f"No se encontró el archivo de calibración: {self.CALIBRATION_FILE}"
            )
            return

        try:
            with self.CALIBRATION_FILE.open("r", encoding="utf-8") as file:
                data = yaml.safe_load(file)

            matrix_data = data["camera_matrix"]["data"]
            dist_data = data["distortion_coefficients"]["data"]
            width = int(data["image_width"])
            height = int(data["image_height"])

            self._camera_matrix = np.array(matrix_data, dtype=np.float64).reshape((3, 3))
            self._dist_coeffs = np.array(dist_data, dtype=np.float64)
            self._calibrated_size = (width, height)
            self.get_logger().info(
                f"Calibración cargada correctamente ({width}x{height})."
            )
        except (OSError, KeyError, ValueError, yaml.YAMLError) as error:
            self.get_logger().error(
                f"Error al leer los parámetros de calibración: {error}"
            )

    def _undistort_image(self, image: np.ndarray) -> np.ndarray:
        """Aplica la corrección de distorsión de OpenCV si la calibración está cargada.

        Args:
            image: Imagen original en formato OpenCV (BGR).

        Returns:
            Imagen corregida (o la original si falta la calibración).
        """
        if self._camera_matrix is None or self._dist_coeffs is None:
            return image

        height, width = image.shape[:2]
        if self._calibrated_size is not None and (width, height) != self._calibrated_size:
            self.get_logger().warning(
                f"Resolución recibida ({width}x{height}) distinta a la calibrada "
                f"({self._calibrated_size[0]}x{self._calibrated_size[1]})."
            )

        return cv2.undistort(image, self._camera_matrix, self._dist_coeffs)

    def _save_comparison_images(
        self, original: np.ndarray, corrected: np.ndarray
    ) -> None:
        """Guarda una pareja de imágenes (original y corregida) como evidencia."""
        original_path = self.OUTPUT_DIR / "original.png"
        corrected_path = self.OUTPUT_DIR / "corrected.png"

        ok_orig = cv2.imwrite(str(original_path), original)
        ok_corr = cv2.imwrite(str(corrected_path), corrected)

        if ok_orig and ok_corr:
            self._saved_evidence = True
            self.get_logger().info(
                f"Evidencias guardadas en {self.OUTPUT_DIR} (original.png y corrected.png)."
            )
        else:
            self.get_logger().error("No se pudieron guardar las imágenes de comparación.")

    def _image_callback(self, msg: Image) -> None:
        """Convierte el mensaje ROS 2, corrige la distorsión y publica el resultado.

        Args:
            msg: Mensaje sensor_msgs/msg/Image recibido del topic de entrada.
        """
        try:
            cv_image: np.ndarray = self._bridge.imgmsg_to_cv2(
                msg, desired_encoding=self.IMAGE_ENCODING
            )
        except CvBridgeError as error:
            self.get_logger().error(f"Error al convertir la imagen con cv_bridge: {error}")
            return

        corrected_image = self._undistort_image(cv_image)

        if not self._saved_evidence:
            self._save_comparison_images(cv_image, corrected_image)

        try:
            out_msg = self._bridge.cv2_to_imgmsg(
                corrected_image, encoding=self.IMAGE_ENCODING
            )
            out_msg.header = msg.header
            self._publisher.publish(out_msg)
        except CvBridgeError as error:
            self.get_logger().error(f"Error al publicar la imagen corregida: {error}")


def main(args: list[str] | None = None) -> None:
    """Punto de entrada principal del nodo procesador."""
    rclpy.init(args=args)
    node = ImageProcessor()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()