"""Validación de imágenes por contenido real (bytes mágicos).

El `content_type` que declara el navegador es manipulable: aquí se inspeccionan
los primeros bytes para aceptar únicamente JPG, PNG o WebP auténticos.
"""
MAX_IMAGE_BYTES = 15 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


def detect_image_extension(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def read_image_upload(upload) -> tuple[bytes, str]:
    """Devuelve (contenido, extensión) o lanza ValueError con un mensaje claro."""
    data = upload.file.read()
    if not data:
        raise ValueError("La imagen está vacía")
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("La imagen supera el límite de 15 MB")
    extension = detect_image_extension(data)
    if extension is None:
        raise ValueError("La imagen debe ser un archivo JPG, PNG o WebP válido")
    return data, extension
