import cv2
import numpy as np
import base64
import json
import os
import logging

logger = logging.getLogger(__name__)

# Try to import face_recognition (may require dlib)
try:
    import face_recognition
    FACE_RECOGNITION_AVAILABLE = True
except ImportError:
    FACE_RECOGNITION_AVAILABLE = False
    logger.warning("face_recognition not available - using fallback mode")

# Haar cascade path
CASCADE_PATH = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
EYE_CASCADE_PATH = cv2.data.haarcascades + 'haarcascade_eye.xml'

face_cascade = cv2.CascadeClassifier(CASCADE_PATH)
eye_cascade = cv2.CascadeClassifier(EYE_CASCADE_PATH)


def decode_image(b64_string):
    """Decode base64 image string to numpy array."""
    try:
        if ',' in b64_string:
            b64_string = b64_string.split(',')[1]
        img_bytes = base64.b64decode(b64_string)
        nparr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        return img
    except Exception as e:
        logger.error(f"Image decode error: {e}")
        return None


def encode_image_to_b64(img):
    """Encode numpy image to base64 string."""
    _, buffer = cv2.imencode('.jpg', img)
    return base64.b64encode(buffer).decode('utf-8')


def detect_faces(img):
    """Detect faces in image. Returns list of (x, y, w, h)."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=5, minSize=(80, 80)
    )
    return faces if len(faces) > 0 else []


def extract_face_encoding(img):
    """Extract 128-dim face encoding. Falls back to HOG-based feature if dlib unavailable."""
    if FACE_RECOGNITION_AVAILABLE:
        try:
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            locations = face_recognition.face_locations(rgb, model='hog')
            if not locations:
                return None, "No face detected"
            encodings = face_recognition.face_encodings(rgb, locations)
            if encodings:
                return encodings[0].tolist(), None
            return None, "Could not encode face"
        except Exception as e:
            logger.error(f"face_recognition error: {e}")

    # Fallback: HOG-like feature using OpenCV
    return _fallback_face_encoding(img)


def _fallback_face_encoding(img):
    """Fallback face encoding using histogram features."""
    faces = detect_faces(img)
    if len(faces) == 0:
        return None, "No face detected"

    x, y, w, h = faces[0]
    face_roi = img[y:y+h, x:x+w]
    face_roi = cv2.resize(face_roi, (64, 64))
    gray = cv2.cvtColor(face_roi, cv2.COLOR_BGR2GRAY)

    # LBP-like texture features
    features = []
    for i in range(0, 64, 8):
        for j in range(0, 64, 8):
            block = gray[i:i+8, j:j+8]
            hist = cv2.calcHist([block], [0], None, [16], [0, 256])
            features.extend(hist.flatten().tolist())

    features = np.array(features[:128], dtype=np.float32)
    norm = np.linalg.norm(features)
    if norm > 0:
        features = features / norm
    return features.tolist(), None


def is_placeholder_encoding(encoding):
    """Return True if encoding is an all-zero placeholder (not a real biometric)."""
    if encoding is None:
        return True
    arr = np.array(encoding)
    return np.all(arr == 0.0)


def compare_faces(stored_encoding, live_encoding, threshold=0.5):
    """Compare two face encodings. Returns (match, confidence)."""
    if stored_encoding is None or live_encoding is None:
        return False, 0.0

    # Never match against a placeholder encoding
    if is_placeholder_encoding(stored_encoding):
        return False, 0.0

    stored = np.array(stored_encoding)
    live = np.array(live_encoding)

    if FACE_RECOGNITION_AVAILABLE and len(stored) == 128:
        # face_recognition library uses Euclidean distance; lower = better match
        # Typical threshold: 0.6 (stricter = 0.5)
        distance = np.linalg.norm(stored - live)
        confidence = max(0.0, 1.0 - distance)
        match = distance < threshold
    else:
        # Cosine similarity for fallback HOG features
        dot = np.dot(stored, live)
        norms = np.linalg.norm(stored) * np.linalg.norm(live)
        similarity = dot / norms if norms > 0 else 0
        confidence = float(similarity)
        # Stricter threshold for fallback to avoid false positives
        match = similarity > 0.92

    return match, round(confidence, 3)


def draw_face_annotations(img, faces, match=None, name=None):
    """Draw face detection boxes and labels on image."""
    annotated = img.copy()
    for (x, y, w, h) in faces:
        color = (0, 255, 100) if match else (0, 80, 255)
        cv2.rectangle(annotated, (x, y), (x+w, y+h), color, 2)

        # Corner markers
        corner_len = 20
        thickness = 3
        # Top-left
        cv2.line(annotated, (x, y), (x+corner_len, y), color, thickness)
        cv2.line(annotated, (x, y), (x, y+corner_len), color, thickness)
        # Top-right
        cv2.line(annotated, (x+w, y), (x+w-corner_len, y), color, thickness)
        cv2.line(annotated, (x+w, y), (x+w, y+corner_len), color, thickness)
        # Bottom-left
        cv2.line(annotated, (x, y+h), (x+corner_len, y+h), color, thickness)
        cv2.line(annotated, (x, y+h), (x, y+h-corner_len), color, thickness)
        # Bottom-right
        cv2.line(annotated, (x+w, y+h), (x+w-corner_len, y+h), color, thickness)
        cv2.line(annotated, (x+w, y+h), (x+w, y+h-corner_len), color, thickness)

        if name:
            label = f"{name}" if match else "Unknown"
            cv2.putText(annotated, label, (x, y-10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

    return annotated


def process_registration_image(b64_image):
    """Process image for user registration. Returns encoding and annotated image."""
    img = decode_image(b64_image)
    if img is None:
        return None, None, "Invalid image data"

    faces = detect_faces(img)
    if len(faces) == 0:
        return None, None, "No face detected. Please ensure good lighting and face the camera directly."

    if len(faces) > 1:
        return None, None, "Multiple faces detected. Please ensure only one person is in frame."

    encoding, error = extract_face_encoding(img)
    if error:
        return None, None, error

    annotated = draw_face_annotations(img, faces, match=True, name="Registered")
    annotated_b64 = encode_image_to_b64(annotated)

    return encoding, annotated_b64, None


def process_auth_image(b64_image, stored_encodings):
    """
    Authenticate face against stored encodings.
    stored_encodings: list of {'user_id': ..., 'name': ..., 'encoding': [...]}
    Returns: (user_id, name, confidence, annotated_b64, error)
    """
    img = decode_image(b64_image)
    if img is None:
        return None, None, 0.0, None, "Invalid image data"

    faces = detect_faces(img)
    if len(faces) == 0:
        return None, None, 0.0, None, "No face detected"

    live_encoding, error = extract_face_encoding(img)
    if error:
        return None, None, 0.0, None, error

    best_match = False
    best_confidence = 0.0
    best_user_id = None
    best_name = None

    for stored in stored_encodings:
        # Skip placeholder (all-zero) encodings — they are not real biometrics
        if is_placeholder_encoding(stored.get('encoding')):
            logger.debug(f"Skipping placeholder encoding for user {stored.get('user_id')}")
            continue
        match, confidence = compare_faces(stored['encoding'], live_encoding)
        if match and confidence > best_confidence:
            best_confidence = confidence
            best_match = True
            best_user_id = stored['user_id']
            best_name = stored['name']

    annotated = draw_face_annotations(
        img, faces,
        match=best_match,
        name=best_name
    )
    annotated_b64 = encode_image_to_b64(annotated)

    if best_match:
        logger.info(f"Face matched: {best_name} (user_id={best_user_id}, confidence={best_confidence:.3f})")
        return best_user_id, best_name, best_confidence, annotated_b64, None
    else:
        logger.info(f"Face not recognized (best_confidence={best_confidence:.3f})")
        return None, None, best_confidence, annotated_b64, "Face not recognized"
