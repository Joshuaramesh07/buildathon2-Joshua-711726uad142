import streamlit as st
import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import numpy as np
from PIL import Image
import urllib.request
import os
import io

# Page configuration
st.set_page_config(
    page_title="Air-Canvas & Hand-Gesture Studio",
    layout="wide"
)

st.title("Real-Time Hand-Gesture Controller & Air-Canvas")
st.markdown("Draw in mid-air using your webcam and hand gestures, or switch brush colors and clear the canvas hands-free.")

# --- Auto-Download Official Hand Landmarker Task Model ---
MODEL_PATH = "hand_landmarker.task"
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"

if not os.path.exists(MODEL_PATH):
    with st.spinner("Downloading MediaPipe Hand Landmarker model (first-time setup)..."):
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)

# Hand skeleton connections for drawing landmarks manually
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),        # Thumb
    (0, 5), (5, 6), (6, 7), (7, 8),        # Index
    (5, 9), (9, 10), (10, 11), (11, 12),   # Middle
    (9, 13), (13, 14), (14, 15), (15, 16), # Ring
    (13, 17), (17, 18), (18, 19), (19, 20),# Pinky
    (0, 17)                                # Palm base
]

# --- Session State for Persistent Drawing Canvas ---
if "canvas" not in st.session_state:
    st.session_state.canvas = None
if "prev_point" not in st.session_state:
    st.session_state.prev_point = None
if "brush_color" not in st.session_state:
    st.session_state.brush_color = (235, 99, 37)  # Default Royal Blue (BGR)
if "detected_gesture" not in st.session_state:
    st.session_state.detected_gesture = "None"

# --- Sidebar Controls ---
st.sidebar.header("Air-Canvas Controls")
mode = st.sidebar.radio(
    "Camera Mode",
    ["Live Webcam Stream (OpenCV)", "Snapshot Gesture Mode (Browser Camera)"]
)

brush_thickness = st.sidebar.slider("Brush Thickness", 2, 25, 7)
show_landmarks = st.sidebar.checkbox("Show 21 Hand Landmarks", value=True)

color_map = {
    "Blue": (235, 99, 37),     # BGR
    "Red": (38, 38, 220),      # BGR
    "Green": (74, 163, 22),    # BGR
    "Purple": (234, 51, 147),  # BGR
    "Orange": (22, 115, 249),  # BGR
    "Eraser (Black)": (0, 0, 0)
}
manual_color = st.sidebar.selectbox("Manual Brush Color Override", list(color_map.keys()))
st.session_state.brush_color = color_map[manual_color]

if st.sidebar.button("Clear Canvas", use_container_width=True):
    st.session_state.canvas = None
    st.session_state.prev_point = None

st.sidebar.markdown("---")
st.sidebar.subheader("Hand Gesture Guide")
st.sidebar.markdown(
    """
    * **1 Finger Up (Index):** Draw on canvas
    * **2 Fingers Up (Index + Middle):** Hover / Pause drawing
    * **3 Fingers Up (Index + Middle + Ring):** Switch brush color
    * **5 Fingers Open (Palm):** Clear entire canvas
    """
)

# --- Helper Functions ---
def draw_hand_skeleton(frame, landmarks):
    h, w, _ = frame.shape
    points = [(int(lm.x * w), int(lm.y * h)) for lm in landmarks]
    for start_idx, end_idx in HAND_CONNECTIONS:
        cv2.line(frame, points[start_idx], points[end_idx], (200, 200, 200), 2)
    for pt in points:
        cv2.circle(frame, pt, 4, (37, 99, 235), -1)

def count_fingers_up(landmarks):
    tips_ids = [4, 8, 12, 16, 20]
    fingers = []

    # Thumb (horizontal check for mirrored webcam view)
    if landmarks[tips_ids[0]].x < landmarks[tips_ids[0] - 1].x:
        fingers.append(True)
    else:
        fingers.append(False)

    # Other 4 fingers (vertical check: fingertip y < PIP joint y)
    for id_idx in range(1, 5):
        if landmarks[tips_ids[id_idx]].y < landmarks[tips_ids[id_idx] - 2].y:
            fingers.append(True)
        else:
            fingers.append(False)

    return fingers

def create_landmarker():
    base_options = python.BaseOptions(model_asset_path=MODEL_PATH)
    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.IMAGE,
        num_hands=1,
        min_hand_detection_confidence=0.6,
        min_hand_presence_confidence=0.6,
        min_tracking_confidence=0.6
    )
    return vision.HandLandmarker.create_from_options(options)

def process_frame(frame, detector):
    frame = cv2.flip(frame, 1)
    h, w, _ = frame.shape

    if st.session_state.canvas is None or st.session_state.canvas.shape != frame.shape:
        st.session_state.canvas = np.zeros_like(frame)

    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
    detection_result = detector.detect(mp_image)

    gesture_label = "No Hand Detected"

    if detection_result.hand_landmarks:
        for landmarks in detection_result.hand_landmarks:
            if show_landmarks:
                draw_hand_skeleton(frame, landmarks)

            fingers = count_fingers_up(landmarks)
            total_up = sum(fingers)

            idx_x = int(landmarks[8].x * w)
            idx_y = int(landmarks[8].y * h)

            # Gesture 1: Only Index Finger Up -> DRAW
            if fingers[1] and not fingers[2] and not fingers[3] and not fingers[4]:
                gesture_label = "Drawing Mode (Index Up)"
                cv2.circle(frame, (idx_x, idx_y), brush_thickness + 4, st.session_state.brush_color, 2)

                if st.session_state.prev_point is None:
                    st.session_state.prev_point = (idx_x, idx_y)

                cv2.line(
                    st.session_state.canvas,
                    st.session_state.prev_point,
                    (idx_x, idx_y),
                    st.session_state.brush_color,
                    brush_thickness
                )
                st.session_state.prev_point = (idx_x, idx_y)

            # Gesture 2: Index + Middle Up -> HOVER
            elif fingers[1] and fingers[2] and not fingers[3]:
                gesture_label = "Hover / Pause Mode (2 Fingers)"
                st.session_state.prev_point = None
                cv2.circle(frame, (idx_x, idx_y), brush_thickness + 6, (255, 255, 255), 2)

            # Gesture 3: Index + Middle + Ring Up -> CYCLE COLOR
            elif fingers[1] and fingers[2] and fingers[3] and not fingers[4]:
                gesture_label = "Color Switch Gesture (3 Fingers)"
                st.session_state.prev_point = None
                palette = [(235, 99, 37), (38, 38, 220), (74, 163, 22), (234, 51, 147), (22, 115, 249)]
                curr_idx = palette.index(st.session_state.brush_color) if st.session_state.brush_color in palette else 0
                st.session_state.brush_color = palette[(curr_idx + 1) % len(palette)]

            # Gesture 4: All 5 Fingers Open -> CLEAR CANVAS
            elif total_up == 5:
                gesture_label = "Clear Canvas (Open Palm)"
                st.session_state.canvas = np.zeros_like(frame)
                st.session_state.prev_point = None

            else:
                gesture_label = f"Neutral ({total_up} Fingers)"
                st.session_state.prev_point = None
    else:
        st.session_state.prev_point = None

    st.session_state.detected_gesture = gesture_label

    # Merge drawing canvas onto camera feed
    gray_canvas = cv2.cvtColor(st.session_state.canvas, cv2.COLOR_BGR2GRAY)
    _, inv_mask = cv2.threshold(gray_canvas, 10, 255, cv2.THRESH_BINARY_INV)
    inv_mask = cv2.cvtColor(inv_mask, cv2.COLOR_GRAY2BGR)
    combined = cv2.bitwise_and(frame, inv_mask)
    combined = cv2.bitwise_or(combined, st.session_state.canvas)

    return combined

# --- Main UI Execution ---
if mode == "Live Webcam Stream (OpenCV)":
    col1, col2 = st.columns([3, 1])
    with col2:
        run_cam = st.toggle("Start Live Webcam", value=False)
        status_placeholder = st.empty()
        status_placeholder.metric("Active Gesture", st.session_state.detected_gesture)

    with col1:
        frame_placeholder = st.empty()

    if run_cam:
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            st.error("Could not access webcam. Make sure no other app is using your camera, or try Snapshot Gesture Mode.")
        else:
            with create_landmarker() as detector:
                while run_cam:
                    ret, frame = cap.read()
                    if not ret:
                        st.warning("Failed to grab frame from webcam.")
                        break

                    output_frame = process_frame(frame, detector)
                    output_rgb = cv2.cvtColor(output_frame, cv2.COLOR_BGR2RGB)
                    frame_placeholder.image(output_rgb, channels="RGB", use_container_width=True)
                    status_placeholder.metric("Active Gesture", st.session_state.detected_gesture)

            cap.release()
    else:
        st.info("Toggle **Start Live Webcam** on the right to begin drawing in mid-air.")

else:
    st.write("### Browser Camera Mode")
    st.caption("Take a snapshot holding up 1 finger (draw), 2 fingers (hover), or 5 fingers (clear).")
    cam_image = st.camera_input("Capture Hand Gesture")

    if cam_image is not None:
        file_bytes = np.asarray(bytearray(cam_image.read()), dtype=np.uint8)
        frame = cv2.imdecode(file_bytes, 1)
        with create_landmarker() as detector:
            output_frame = process_frame(frame, detector)
            output_rgb = cv2.cvtColor(output_frame, cv2.COLOR_BGR2RGB)
            st.metric("Detected Gesture", st.session_state.detected_gesture)
            st.image(output_rgb, caption="Processed Air-Canvas Output", use_container_width=True)

# --- Download Artwork Option ---
if st.session_state.canvas is not None and np.any(st.session_state.canvas):
    st.markdown("---")
    st.subheader("Export Your Air-Canvas Artwork")
    canvas_rgb = cv2.cvtColor(st.session_state.canvas, cv2.COLOR_BGR2RGB)
    pil_img = Image.fromarray(canvas_rgb)
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    st.download_button(
        label="Download Drawing as PNG",
        data=buf.getvalue(),
        file_name="air_canvas_drawing.png",
        mime="image/png"
    )