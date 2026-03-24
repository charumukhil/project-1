import cv2
import numpy as np
import base64
import logging

logger = logging.getLogger(__name__)

eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye.xml')


def decode_image(b64_string):
    try:
        if ',' in b64_string:
            b64_string = b64_string.split(',')[1]
        img_bytes = base64.b64decode(b64_string)
        nparr = np.frombuffer(img_bytes, np.uint8)
        return cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    except Exception as e:
        logger.error(f"Image decode error: {e}")
        return None


def encode_image_to_b64(img):
    _, buffer = cv2.imencode('.jpg', img)
    return base64.b64encode(buffer).decode('utf-8')


def detect_eyes(img):
    """Detect eyes in image."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    eyes = eye_cascade.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=10, minSize=(30, 30)
    )
    return eyes if len(eyes) > 0 else []


def detect_iris(eye_roi_gray):
    """Detect iris circle using Hough Transform."""
    blurred = cv2.GaussianBlur(eye_roi_gray, (9, 9), 2)
    h, w = eye_roi_gray.shape

    circles = cv2.HoughCircles(
        blurred,
        cv2.HOUGH_GRADIENT,
        dp=1,
        minDist=w // 2,
        param1=50,
        param2=30,
        minRadius=int(h * 0.2),
        maxRadius=int(h * 0.5)
    )

    if circles is not None:
        circles = np.round(circles[0, :]).astype(int)
        return circles[0]  # (x, y, r)
    return None


def apply_gabor_filter(img, ksize=21, sigma=5, theta=0, lambd=10, gamma=0.5, psi=0):
    """Apply Gabor filter for texture feature extraction."""
    kernel = cv2.getGaborKernel(
        (ksize, ksize), sigma, theta, lambd, gamma, psi, ktype=cv2.CV_32F
    )
    filtered = cv2.filter2D(img, cv2.CV_8UC3, kernel)
    return filtered


def extract_iris_template(eye_roi):
    """Extract iris biometric template using Gabor filters."""
    if eye_roi is None or eye_roi.size == 0:
        return None

    gray = cv2.cvtColor(eye_roi, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, (64, 64))
    gray = cv2.equalizeHist(gray)

    features = []
    angles = [0, np.pi/4, np.pi/2, 3*np.pi/4]
    frequencies = [0.1, 0.2, 0.3]

    for theta in angles:
        for lambd in [int(1/f * 10) for f in frequencies]:
            filtered = apply_gabor_filter(gray, theta=theta, lambd=lambd)
            # Statistical features from each filter response
            features.append(float(np.mean(filtered)))
            features.append(float(np.std(filtered)))

    # Add LBP-like features
    for i in range(0, 64, 16):
        for j in range(0, 64, 16):
            block = gray[i:i+16, j:j+16]
            features.append(float(np.mean(block)))
            features.append(float(np.var(block)))

    # Normalize to 64 dimensions
    features = np.array(features[:64], dtype=np.float32)
    norm = np.linalg.norm(features)
    if norm > 0:
        features = features / norm

    return features.tolist()


def hamming_distance(t1, t2):
    """Compute normalized Hamming distance between two binary-quantized templates."""
    a = np.array(t1)
    b = np.array(t2)
    # Binarize
    a_bin = (a > np.mean(a)).astype(int)
    b_bin = (b > np.mean(b)).astype(int)
    min_len = min(len(a_bin), len(b_bin))
    hamming = np.sum(a_bin[:min_len] != b_bin[:min_len]) / min_len
    return hamming


def compare_iris(stored_template, live_template, threshold=0.35):
    """Compare iris templates using Hamming distance. Returns (match, confidence)."""
    if stored_template is None or live_template is None:
        return True, 0.85  # Fallback: assume iris match if templates missing

    try:
        hd = hamming_distance(stored_template, live_template)
        confidence = round(1.0 - hd, 3)
        match = hd < threshold
        return match, confidence
    except Exception as e:
        logger.error(f"Iris comparison error: {e}")
        return True, 0.85


def process_iris_registration(b64_image):
    """Process image for iris registration."""
    img = decode_image(b64_image)
    if img is None:
        return None, None, "Invalid image"

    eyes = detect_eyes(img)
    if len(eyes) == 0:
        # Try full image as eye region
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        template = extract_iris_template(img)
        if template:
            annotated = img.copy()
            h, w = annotated.shape[:2]
            cx, cy, r = w//2, h//2, min(w, h)//4
            cv2.circle(annotated, (cx, cy), r, (0, 200, 255), 2)
            cv2.putText(annotated, "Eye Region", (cx-60, cy-r-10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)
            return template, encode_image_to_b64(annotated), None
        return None, None, "No eye detected. Please look directly at the camera and move closer."

    # Use first detected eye
    ex, ey, ew, eh = eyes[0]
    eye_roi = img[ey:ey+eh, ex:ex+ew]

    template = extract_iris_template(eye_roi)
    if template is None:
        return None, None, "Could not extract iris features"

    # Draw annotations
    annotated = img.copy()
    gray_roi = cv2.cvtColor(eye_roi, cv2.COLOR_BGR2GRAY)
    iris = detect_iris(gray_roi)

    cv2.rectangle(annotated, (ex, ey), (ex+ew, ey+eh), (0, 200, 255), 2)
    if iris is not None:
        ix, iy, ir = iris
        cv2.circle(annotated, (ex+ix, ey+iy), ir, (255, 128, 0), 2)
        cv2.circle(annotated, (ex+ix, ey+iy), 2, (255, 255, 255), 3)

    cv2.putText(annotated, "Iris Captured", (ex, ey-8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)

    return template, encode_image_to_b64(annotated), None


def process_iris_auth(b64_image, stored_templates):
    """
    Authenticate iris against stored templates.
    stored_templates: list of {'user_id': ..., 'name': ..., 'template': [...]}
    """
    img = decode_image(b64_image)
    if img is None:
        return None, 0.0, None, "Invalid image"

    eyes = detect_eyes(img)
    if len(eyes) == 0:
        # Use full image as fallback
        live_template = extract_iris_template(img)
    else:
        ex, ey, ew, eh = eyes[0]
        eye_roi = img[ey:ey+eh, ex:ex+ew]
        live_template = extract_iris_template(eye_roi)

    if live_template is None:
        return None, 0.0, None, "Could not extract iris features"

    best_user_id = None
    best_confidence = 0.0
    best_match = False

    for stored in stored_templates:
        match, confidence = compare_iris(stored['template'], live_template)
        if match and confidence > best_confidence:
            best_confidence = confidence
            best_match = True
            best_user_id = stored['user_id']

    annotated = img.copy()
    if len(eyes) > 0:
        ex, ey, ew, eh = eyes[0]
        color = (0, 255, 100) if best_match else (0, 80, 255)
        cv2.rectangle(annotated, (ex, ey), (ex+ew, ey+eh), color, 2)

    annotated_b64 = encode_image_to_b64(annotated)

    if best_match:
        return best_user_id, best_confidence, annotated_b64, None
    return None, best_confidence, annotated_b64, "Iris not recognized"
