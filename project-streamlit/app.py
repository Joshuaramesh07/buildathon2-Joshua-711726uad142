import streamlit as st
import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import numpy as np
import urllib.request
import colorsys
import math
import time
import os

# Page configuration
st.set_page_config(
    page_title="Iron Man 3D Holo-HUD Studio",
    layout="wide"
)

st.title("3D Holo-HUD: Spatial Hologram Studio")
st.markdown(
    "Draw with **1 finger** (auto-snaps to crisp 3D shapes). **1-hand pinch** to move & join, "
    "**lock Index + Middle** to fast-rotate in 3D with live color shift, **2-hand pinch** to expand/minimize, "
    "or hold **3 fingers** to delete."
)

# --- Auto-Download Official Hand Landmarker Task Model ---
MODEL_PATH = "hand_landmarker.task"
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"

if not os.path.exists(MODEL_PATH):
    with st.spinner("Downloading MediaPipe Hand Landmarker model (first-time setup)..."):
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)

# --- Iron Man HUD Colors (BGR) ---
CYAN_GLOW = (255, 220, 40)
CYAN_CORE = (255, 250, 220)
GOLD_GLOW = (30, 180, 255)
RED_GLOW = (50, 50, 255)
GREEN_GLOW = (100, 255, 100)
PURPLE_GLOW = (245, 90, 210)

# --- Session State for 3D Holograms ---
if "holo_objects" not in st.session_state:
    st.session_state.holo_objects = []
if "next_obj_id" not in st.session_state:
    st.session_state.next_obj_id = 1
if "current_stroke" not in st.session_state:
    st.session_state.current_stroke = []
if "grabbed_obj_id" not in st.session_state:
    st.session_state.grabbed_obj_id = None
if "selected_obj_id" not in st.session_state:
    st.session_state.selected_obj_id = None
if "two_hand_obj_id" not in st.session_state:
    st.session_state.two_hand_obj_id = None
if "two_finger_obj_id" not in st.session_state:
    st.session_state.two_finger_obj_id = None
if "last_pinch" not in st.session_state:
    st.session_state.last_pinch = None
if "two_hand_state" not in st.session_state:
    st.session_state.two_hand_state = None
if "last_two_finger_lock" not in st.session_state:
    st.session_state.last_two_finger_lock = None
if "lock_hue" not in st.session_state:
    st.session_state.lock_hue = 310.0
if "delete_cooldown" not in st.session_state:
    st.session_state.delete_cooldown = 0.0
if "hud_status" not in st.session_state:
    st.session_state.hud_status = "3D HUD STANDBY"

# --- Sidebar Controls ---
st.sidebar.header("3D Holo-HUD Controls")
extrude_depth = st.sidebar.slider("3D Extrusion Thickness", 20, 100, 50)
auto_spin = st.sidebar.checkbox("Gentle Idle 3D Float / Spin", value=False)
auto_join = st.sidebar.checkbox("Auto-Join Overlapping Holograms", value=True)
darken_bg = st.sidebar.checkbox("Cinematic Darken Background", value=True)

if st.sidebar.button("Reset All Sizes & Angles", use_container_width=True):
    for obj in st.session_state.holo_objects:
        obj["scale"] = 1.0
        obj["rot"] = [0.2, 0.3, 0.0]

if st.sidebar.button("Clear All 3D Holograms", use_container_width=True):
    st.session_state.holo_objects = []
    st.session_state.current_stroke = []
    st.session_state.grabbed_obj_id = None
    st.session_state.selected_obj_id = None
    st.session_state.two_hand_obj_id = None
    st.session_state.two_finger_obj_id = None
    st.session_state.two_hand_state = None
    st.session_state.last_two_finger_lock = None
    st.session_state.next_obj_id = 1

st.sidebar.markdown("---")
st.sidebar.subheader("3D Gesture Guide")
st.sidebar.markdown(
    """
    * **1 Finger Up (Index):** Draw (auto-snaps to 3D Line, Box, Cylinder, or Prism)
    * **2 Fingers Locked Together (Index + Middle touching):** **3D Velocity Rotate + Live Color Change** (move fast for rapid spin!)
    * **2 Fingers Spread Apart (V-sign) / Open Palm:** Safe hover & navigation
    * **1-Hand Pinch (Thumb + Index):** Grab & move in **X, Y, Z**; drop on another object to **Join**
    * **2-Hand Pinch (Both Hands):** Pull apart / push together to **Expand / Minimize** and rotate in 3D
    * **3 Fingers Up:** Point at any hologram to delete **only that object**
    """
)

# --- Color & 3D Math Engine ---
def hsv_to_bgr(hue_deg):
    r, g, b = colorsys.hsv_to_rgb((hue_deg % 360.0) / 360.0, 0.92, 1.0)
    return (int(b * 255), int(g * 255), int(r * 255))

def rotate_point_3d(pt, rx, ry, rz):
    x, y, z = pt
    cos_x, sin_x = math.cos(rx), math.sin(rx)
    y, z = y * cos_x - z * sin_x, y * sin_x + z * cos_x

    cos_y, sin_y = math.cos(ry), math.sin(ry)
    x, z = x * cos_y + z * sin_y, -x * sin_y + z * cos_y

    cos_z, sin_z = math.cos(rz), math.sin(rz)
    x, y = x * cos_z - y * sin_z, x * sin_z + y * cos_z
    return (x, y, z)

def project_3d_to_2d(pt, center_x, center_y, z_offset, focal=520.0):
    x, y, z = pt
    depth = max(120.0, focal + z + z_offset)
    scale = focal / depth
    px = int(center_x + x * scale)
    py = int(center_y + y * scale)
    return (px, py)

def get_projected_edges_and_bbox(obj):
    if not obj["vertices"]:
        return [], (0, 0, 0, 0)
    cx, cy, cz = obj["pos"]
    rx, ry, rz = obj["rot"]
    s = obj.get("scale", 1.0)
    proj_pts = [
        project_3d_to_2d(
            rotate_point_3d((v[0] * s, v[1] * s, v[2] * s), rx, ry, rz),
            cx,
            cy,
            cz,
        )
        for v in obj["vertices"]
    ]
    xs = [p[0] for p in proj_pts]
    ys = [p[1] for p in proj_pts]
    bbox = (min(xs), min(ys), max(xs), max(ys))
    return proj_pts, bbox

def get_cached_proj(obj, proj_cache):
    if obj["id"] not in proj_cache:
        proj_cache[obj["id"]] = get_projected_edges_and_bbox(obj)
    return proj_cache[obj["id"]]

def point_in_bbox(px, py, bbox, margin=30):
    x1, y1, x2, y2 = bbox
    return (x1 - margin) <= px <= (x2 + margin) and (y1 - margin) <= py <= (y2 + margin)

def bboxes_overlap(b1, b2, pad=35):
    return not (b1[2] + pad < b2[0] or b2[2] + pad < b1[0] or b1[3] + pad < b2[1] or b2[3] + pad < b1[1])

def finalize_3d_object():
    stroke = st.session_state.current_stroke
    if len(stroke) >= 4:
        xs = [p[0] for p in stroke]
        ys = [p[1] for p in stroke]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        cx = (min_x + max_x) / 2.0
        cy = (min_y + max_y) / 2.0
        w_box = max(max_x - min_x, 1.0)
        h_box = max(max_y - min_y, 1.0)
        diag = math.hypot(w_box, h_box)
        half_d = extrude_depth / 2.0

        path_len = sum(
            math.hypot(stroke[i + 1][0] - stroke[i][0], stroke[i + 1][1] - stroke[i][1])
            for i in range(len(stroke) - 1)
        )
        end_dist = math.hypot(stroke[0][0] - stroke[-1][0], stroke[0][1] - stroke[-1][1])
        is_closed = len(stroke) >= 8 and end_dist <= max(45.0, diag * 0.25)

        vertices = []
        edges = []
        shape_label = "3D CURVE"

        # 1. Crisp 3D Straight Line (no ladder rungs)
        if not is_closed and (end_dist / max(path_len, 1.0)) > 0.85:
            shape_label = "3D LINE"
            vertices = [
                (stroke[0][0] - cx, stroke[0][1] - cy, 0.0),
                (stroke[-1][0] - cx, stroke[-1][1] - cy, 0.0),
            ]
            edges = [(0, 1)]

        # 2. Closed Shapes -> Cylinder, Box, Triangular Prism, or Polygon
        elif is_closed:
            radii = [math.hypot(x - cx, y - cy) for x, y in stroke]
            mean_r = sum(radii) / len(radii)
            std_r = math.sqrt(sum((r - mean_r) ** 2 for r in radii) / len(radii))
            aspect = w_box / h_box

            if (std_r / max(mean_r, 1.0)) < 0.16 and 0.65 <= aspect <= 1.5:
                shape_label = "3D CYLINDER"
                n = 24
                for i in range(n):
                    ang = 2 * math.pi * i / n
                    vertices.append((mean_r * math.cos(ang), mean_r * math.sin(ang), -half_d))
                for i in range(n):
                    ang = 2 * math.pi * i / n
                    vertices.append((mean_r * math.cos(ang), mean_r * math.sin(ang), half_d))
                for i in range(n):
                    nxt = (i + 1) % n
                    edges.append((i, nxt))
                    edges.append((n + i, n + nxt))
                for i in range(0, n, 4):
                    edges.append((i, n + i))
            else:
                pts_np = np.array(stroke, dtype=np.float32).reshape((-1, 1, 2))
                peri = cv2.arcLength(pts_np, True)
                approx = cv2.approxPolyDP(pts_np, 0.06 * peri, True)

                if len(approx) == 4:
                    shape_label = "3D BOX"
                    hw, hh = w_box / 2.0, h_box / 2.0
                    base_2d = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
                elif len(approx) == 3:
                    shape_label = "3D PRISM"
                    base_2d = [(float(pt[0][0]) - cx, float(pt[0][1]) - cy) for pt in approx]
                else:
                    shape_label = "3D POLYGON"
                    base_2d = [(float(pt[0][0]) - cx, float(pt[0][1]) - cy) for pt in approx]

                n = len(base_2d)
                for x, y in base_2d:
                    vertices.append((x, y, -half_d))
                for x, y in base_2d:
                    vertices.append((x, y, half_d))
                for i in range(n):
                    nxt = (i + 1) % n
                    edges.append((i, nxt))
                    edges.append((n + i, n + nxt))
                    edges.append((i, n + i))

        # 3. Open Freehand Curve (single clean line)
        else:
            step = max(1, len(stroke) // 24)
            sampled = stroke[::step]
            if sampled[-1] != stroke[-1]:
                sampled.append(stroke[-1])
            for x, y in sampled:
                vertices.append((x - cx, y - cy, 0.0))
            for i in range(len(sampled) - 1):
                edges.append((i, i + 1))

        new_id = st.session_state.next_obj_id
        st.session_state.holo_objects.append({
            "id": new_id,
            "vertices": vertices,
            "edges": edges,
            "pos": [cx, cy, 0.0],
            "rot": [0.2, 0.3, 0.0],
            "scale": 1.0,
        })
        st.session_state.selected_obj_id = new_id
        st.session_state.hud_status = f"CREATED {shape_label} (HOLO-0{new_id})"
        st.session_state.next_obj_id += 1

    st.session_state.current_stroke = []

def merge_3d_objects(target_obj, moving_obj):
    tx, ty, tz = target_obj["pos"]
    mx, my, mz = moving_obj["pos"]
    mrx, mry, mrz = moving_obj["rot"]
    trx, try_, trz = target_obj["rot"]
    ms = moving_obj.get("scale", 1.0)
    ts = max(0.05, target_obj.get("scale", 1.0))

    offset_idx = len(target_obj["vertices"])
    for v in moving_obj["vertices"]:
        wx, wy, wz = rotate_point_3d((v[0] * ms, v[1] * ms, v[2] * ms), mrx, mry, mrz)
        wx += (mx - tx)
        wy += (my - ty)
        wz += (mz - tz)
        lx, ly, lz = rotate_point_3d((wx, wy, wz), -trx, -try_, -trz)
        target_obj["vertices"].append((lx / ts, ly / ts, lz / ts))

    for u, v in moving_obj["edges"]:
        target_obj["edges"].append((u + offset_idx, v + offset_idx))

# --- MediaPipe Setup (Supports 2 Hands) ---
def create_landmarker():
    base_options = python.BaseOptions(model_asset_path=MODEL_PATH)
    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.IMAGE,
        num_hands=2,
        min_hand_detection_confidence=0.65,
        min_hand_presence_confidence=0.65,
        min_tracking_confidence=0.65
    )
    return vision.HandLandmarker.create_from_options(options)

def count_fingers_up(landmarks):
    tips = [4, 8, 12, 16, 20]
    fingers = [abs(landmarks[tips[0]].x - landmarks[9].x) > abs(landmarks[tips[0] - 1].x - landmarks[9].x)]
    for i in range(1, 5):
        fingers.append(landmarks[tips[i]].y < landmarks[tips[i] - 2].y)
    return fingers

def get_hand_pinch_info(landmarks, w, h):
    t_pt = (int(landmarks[4].x * w), int(landmarks[4].y * h))
    i_pt = (int(landmarks[8].x * w), int(landmarks[8].y * h))
    p_x, p_y = int(landmarks[9].x * w), int(landmarks[9].y * h)
    w_x, w_y = int(landmarks[0].x * w), int(landmarks[0].y * h)
    h_scale = max(30.0, math.hypot(p_x - w_x, p_y - w_y))
    p_dist = math.hypot(t_pt[0] - i_pt[0], t_pt[1] - i_pt[1])
    p_mid = ((t_pt[0] + i_pt[0]) // 2, (t_pt[1] + i_pt[1]) // 2)
    is_pinch = p_dist < (h_scale * 0.42)
    return is_pinch, p_mid, h_scale

# --- Iron Man HUD Drawing ---
def draw_holo_brackets(glow_layer, core_layer, bbox, color, label=""):
    x1, y1, x2, y2 = bbox
    pad = 12
    x1, y1, x2, y2 = x1 - pad, y1 - pad, x2 + pad, y2 + pad
    b = 14
    corners = [
        ((x1, y1), (x1 + b, y1), (x1, y1 + b)),
        ((x2, y1), (x2 - b, y1), (x2, y1 + b)),
        ((x1, y2), (x1 + b, y2), (x1, y2 - b)),
        ((x2, y2), (x2 - b, y2), (x2, y2 - b)),
    ]
    for c, p1, p2 in corners:
        cv2.line(glow_layer, c, p1, color, 2, cv2.LINE_AA)
        cv2.line(glow_layer, c, p2, color, 2, cv2.LINE_AA)
        cv2.line(core_layer, c, p1, CYAN_CORE, 1, cv2.LINE_AA)
        cv2.line(core_layer, c, p2, CYAN_CORE, 1, cv2.LINE_AA)
    if label:
        cv2.putText(core_layer, label, (x1, max(20, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)

def draw_iron_man_hand_hud(glow_layer, core_layer, landmarks, w, h, t, active_color):
    palm_x, palm_y = int(landmarks[9].x * w), int(landmarks[9].y * h)
    wrist_x, wrist_y = int(landmarks[0].x * w), int(landmarks[0].y * h)
    scale = max(30, int(math.hypot(palm_x - wrist_x, palm_y - wrist_y)))

    for idx, (r_mult, speed, span) in enumerate([(0.65, 95, 75), (0.9, -65, 110), (1.1, 45, 50)]):
        rad = int(scale * r_mult)
        start_ang = int((t * speed + idx * 120) % 360)
        cv2.ellipse(glow_layer, (palm_x, palm_y), (rad, rad), 0, start_ang, start_ang + span, active_color, 3, cv2.LINE_AA)
        cv2.ellipse(core_layer, (palm_x, palm_y), (rad, rad), 0, start_ang, start_ang + span, CYAN_CORE, 1, cv2.LINE_AA)

    for tip_id in [4, 8, 12, 16, 20]:
        tx, ty = int(landmarks[tip_id].x * w), int(landmarks[tip_id].y * h)
        cv2.line(glow_layer, (palm_x, palm_y), (tx, ty), active_color, 1, cv2.LINE_AA)
        cv2.circle(glow_layer, (tx, ty), 7, active_color, 2, cv2.LINE_AA)
        cv2.circle(core_layer, (tx, ty), 2, CYAN_CORE, -1, cv2.LINE_AA)

# --- Main Frame Processor ---
def process_frame(frame, detector):
    frame = cv2.flip(frame, 1)
    h, w, _ = frame.shape
    t = time.time()

    if darken_bg:
        frame = cv2.convertScaleAbs(frame, alpha=0.55, beta=-15)

    glow_layer = np.zeros_like(frame)
    core_layer = np.zeros_like(frame)

    proj_cache = {}
    for obj in st.session_state.holo_objects:
        if auto_spin and obj["id"] not in (
            st.session_state.grabbed_obj_id,
            st.session_state.two_hand_obj_id,
            st.session_state.two_finger_obj_id,
        ):
            obj["rot"][1] += 0.025
        proj_cache[obj["id"]] = get_projected_edges_and_bbox(obj)

    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
    result = detector.detect(mp_image)

    hovered_obj_id = None
    two_hand_active_id = None
    two_finger_active_id = None
    two_finger_speed_mult = 1.0
    two_finger_color = CYAN_GLOW
    link_target_id = None
    hud_color = CYAN_GLOW
    status_text = "3D HUD ONLINE - SHOW HAND"

    if result.hand_landmarks:
        # --- TWO-HAND PINCH -> EXPAND / MINIMIZE + 3D ROTATE ---
        two_hand_active = False
        if len(result.hand_landmarks) == 2 and st.session_state.holo_objects:
            p0, mid0, s0 = get_hand_pinch_info(result.hand_landmarks[0], w, h)
            p1, mid1, s1 = get_hand_pinch_info(result.hand_landmarks[1], w, h)

            if p0 and p1:
                two_hand_active = True
                finalize_3d_object()
                st.session_state.grabbed_obj_id = None
                st.session_state.last_pinch = None
                st.session_state.two_finger_obj_id = None
                st.session_state.last_two_finger_lock = None
                hud_color = PURPLE_GLOW

                if mid0[0] <= mid1[0]:
                    left_pt, right_pt = mid0, mid1
                    left_s, right_s = s0, s1
                else:
                    left_pt, right_pt = mid1, mid0
                    left_s, right_s = s1, s0

                cur_dist = max(20.0, math.hypot(right_pt[0] - left_pt[0], right_pt[1] - left_pt[1]))
                cur_angle = math.atan2(right_pt[1] - left_pt[1], right_pt[0] - left_pt[0])
                center_x = (left_pt[0] + right_pt[0]) / 2.0
                center_y = (left_pt[1] + right_pt[1]) / 2.0
                depth_diff = right_s - left_s

                if st.session_state.two_hand_obj_id is None:
                    picked_id = None
                    for pt in [(int(center_x), int(center_y)), left_pt, right_pt]:
                        for obj in reversed(st.session_state.holo_objects):
                            _, bbox = get_cached_proj(obj, proj_cache)
                            if point_in_bbox(pt[0], pt[1], bbox, margin=55):
                                picked_id = obj["id"]
                                break
                        if picked_id is not None:
                            break
                    if picked_id is None:
                        picked_id = st.session_state.selected_obj_id or st.session_state.holo_objects[-1]["id"]
                    st.session_state.two_hand_obj_id = picked_id
                    st.session_state.selected_obj_id = picked_id

                target_obj = next(
                    (o for o in st.session_state.holo_objects if o["id"] == st.session_state.two_hand_obj_id),
                    None
                )

                if target_obj is not None:
                    two_hand_active_id = target_obj["id"]
                    if st.session_state.two_hand_state is not None:
                        prev_dist, prev_angle, prev_cx, prev_cy, prev_dd = st.session_state.two_hand_state

                        scale_ratio = cur_dist / prev_dist
                        target_obj["scale"] = max(0.22, min(3.5, target_obj["scale"] * scale_ratio))

                        d_angle = (cur_angle - prev_angle + math.pi) % (2 * math.pi) - math.pi
                        target_obj["rot"][2] += d_angle

                        dx_c = center_x - prev_cx
                        d_dd = depth_diff - prev_dd
                        target_obj["rot"][1] += (dx_c * 0.014) + (d_dd * 0.025)

                        dy_c = center_y - prev_cy
                        target_obj["rot"][0] += dy_c * 0.014

                        proj_cache[target_obj["id"]] = get_projected_edges_and_bbox(target_obj)

                    st.session_state.two_hand_state = (cur_dist, cur_angle, center_x, center_y, depth_diff)
                    pct = int(target_obj["scale"] * 100)
                    status_text = f"2-HAND SCALE & ROTATE HOLO-0{target_obj['id']} [{pct}%]"

                cv2.line(glow_layer, left_pt, right_pt, PURPLE_GLOW, 3, cv2.LINE_AA)
                cv2.line(core_layer, left_pt, right_pt, CYAN_CORE, 1, cv2.LINE_AA)
                cv2.circle(glow_layer, (int(center_x), int(center_y)), 12, PURPLE_GLOW, 2, cv2.LINE_AA)

        if not two_hand_active:
            st.session_state.two_hand_state = None
            st.session_state.two_hand_obj_id = None

            landmarks = result.hand_landmarks[0]
            fingers = count_fingers_up(landmarks)

            thumb_pt = (int(landmarks[4].x * w), int(landmarks[4].y * h))
            index_pt = (int(landmarks[8].x * w), int(landmarks[8].y * h))
            middle_pt = (int(landmarks[12].x * w), int(landmarks[12].y * h))
            palm_x, palm_y = int(landmarks[9].x * w), int(landmarks[9].y * h)
            wrist_x, wrist_y = int(landmarks[0].x * w), int(landmarks[0].y * h)
            hand_scale = max(30.0, math.hypot(palm_x - wrist_x, palm_y - wrist_y))
            wrist_angle = math.atan2(palm_y - wrist_y, palm_x - wrist_x)

            pinch_dist = math.hypot(thumb_pt[0] - index_pt[0], thumb_pt[1] - index_pt[1])
            pinch_mid = ((thumb_pt[0] + index_pt[0]) // 2, (thumb_pt[1] + index_pt[1]) // 2)
            is_pinching = pinch_dist < (hand_scale * 0.36)

            two_finger_gap = math.hypot(index_pt[0] - middle_pt[0], index_pt[1] - middle_pt[1])
            is_two_finger_up = fingers[1] and fingers[2] and not fingers[3] and not fingers[4]
            is_two_finger_locked = is_two_finger_up and (two_finger_gap < hand_scale * 0.36) and not is_pinching

            cursor_pt = pinch_mid if is_pinching else index_pt
            for obj in reversed(st.session_state.holo_objects):
                _, bbox = get_cached_proj(obj, proj_cache)
                if point_in_bbox(cursor_pt[0], cursor_pt[1], bbox):
                    hovered_obj_id = obj["id"]
                    break

            # Reset 2-finger lock state whenever not locked
            if not is_two_finger_locked:
                st.session_state.two_finger_obj_id = None
                st.session_state.last_two_finger_lock = None

            # --- GESTURE 1: 1-HAND PINCH -> MOVE IN 3D (X, Y, Z) & JOIN ---
            if is_pinching:
                finalize_3d_object()
                hud_color = GOLD_GLOW

                if st.session_state.grabbed_obj_id is None and hovered_obj_id is not None:
                    st.session_state.grabbed_obj_id = hovered_obj_id
                    st.session_state.selected_obj_id = hovered_obj_id
                    st.session_state.last_pinch = (pinch_mid[0], pinch_mid[1], hand_scale, wrist_angle)

                if st.session_state.grabbed_obj_id is not None:
                    grabbed = next((o for o in st.session_state.holo_objects if o["id"] == st.session_state.grabbed_obj_id), None)
                    if grabbed and st.session_state.last_pinch is not None:
                        lx, ly, l_scale, l_ang = st.session_state.last_pinch
                        dx = pinch_mid[0] - lx
                        dy = pinch_mid[1] - ly
                        d_scale = hand_scale - l_scale
                        d_ang = wrist_angle - l_ang

                        grabbed["pos"][0] += dx
                        grabbed["pos"][1] += dy
                        grabbed["pos"][2] = max(-260.0, min(420.0, grabbed["pos"][2] - d_scale * 4.0))
                        grabbed["rot"][2] += d_ang

                        st.session_state.last_pinch = (pinch_mid[0], pinch_mid[1], hand_scale, wrist_angle)
                        proj_cache[grabbed["id"]] = get_projected_edges_and_bbox(grabbed)
                        status_text = f"3D MOVE HOLO-0{grabbed['id']} (Z: {int(grabbed['pos'][2])})"

                        if auto_join:
                            _, gb_bbox = get_cached_proj(grabbed, proj_cache)
                            for other in st.session_state.holo_objects:
                                if other["id"] != grabbed["id"]:
                                    _, ot_bbox = get_cached_proj(other, proj_cache)
                                    if bboxes_overlap(gb_bbox, ot_bbox):
                                        link_target_id = other["id"]
                                        p1 = (int(grabbed["pos"][0]), int(grabbed["pos"][1]))
                                        p2 = (int(other["pos"][0]), int(other["pos"][1]))
                                        cv2.line(glow_layer, p1, p2, GREEN_GLOW, 3, cv2.LINE_AA)
                                        status_text = f"LINK READY: RELEASE TO JOIN HOLO-0{grabbed['id']} + HOLO-0{other['id']}"
                                        break
                else:
                    status_text = "PINCH OVER A 3D OBJECT TO MOVE"

            else:
                # --- RELEASE PINCH: DROP & JOIN IF OVERLAPPING ---
                if st.session_state.grabbed_obj_id is not None:
                    grabbed = next((o for o in st.session_state.holo_objects if o["id"] == st.session_state.grabbed_obj_id), None)
                    if grabbed and auto_join:
                        _, gb_bbox = get_cached_proj(grabbed, proj_cache)
                        for other in list(st.session_state.holo_objects):
                            if other["id"] != grabbed["id"]:
                                _, ot_bbox = get_cached_proj(other, proj_cache)
                                if bboxes_overlap(gb_bbox, ot_bbox):
                                    merge_3d_objects(other, grabbed)
                                    st.session_state.holo_objects.remove(grabbed)
                                    proj_cache[other["id"]] = get_projected_edges_and_bbox(other)
                                    st.session_state.selected_obj_id = other["id"]
                                    status_text = f"JOINED INTO 3D HOLO-0{other['id']}"
                                    break
                    st.session_state.grabbed_obj_id = None
                    st.session_state.last_pinch = None

                # --- GESTURE 2: INDEX + MIDDLE LOCKED TOGETHER -> VELOCITY 3D ROTATE + COLOR SHIFT ---
                if is_two_finger_locked:
                    finalize_3d_object()
                    lock_mid = ((index_pt[0] + middle_pt[0]) // 2, (index_pt[1] + middle_pt[1]) // 2)

                    if st.session_state.holo_objects:
                        if st.session_state.two_finger_obj_id is None:
                            picked_id = hovered_obj_id or st.session_state.selected_obj_id or st.session_state.holo_objects[-1]["id"]
                            st.session_state.two_finger_obj_id = picked_id
                            st.session_state.selected_obj_id = picked_id
                            st.session_state.lock_hue = (st.session_state.lock_hue + 55.0) % 360.0

                        target_obj = next(
                            (o for o in st.session_state.holo_objects if o["id"] == st.session_state.two_finger_obj_id),
                            None
                        )

                        speed = 0.0
                        if target_obj is not None:
                            two_finger_active_id = target_obj["id"]
                            if st.session_state.last_two_finger_lock is not None:
                                lx, ly, l_ang = st.session_state.last_two_finger_lock
                                dx = lock_mid[0] - lx
                                dy = lock_mid[1] - ly
                                d_ang = (wrist_angle - l_ang + math.pi) % (2 * math.pi) - math.pi
                                speed = math.hypot(dx, dy)

                                # Fast finger movement -> nonlinearly faster 3D rotation
                                two_finger_speed_mult = 1.0 + min(4.0, (speed / 10.0) ** 1.35)
                                target_obj["rot"][1] += dx * 0.013 * two_finger_speed_mult
                                target_obj["rot"][0] += dy * 0.013 * two_finger_speed_mult
                                target_obj["rot"][2] += d_ang * (1.0 + min(2.0, speed / 20.0))

                                proj_cache[target_obj["id"]] = get_projected_edges_and_bbox(target_obj)

                            st.session_state.last_two_finger_lock = (lock_mid[0], lock_mid[1], wrist_angle)

                        # Dynamic color change while fingers are locked (shifts faster with faster motion)
                        st.session_state.lock_hue = (st.session_state.lock_hue + 2.5 + speed * 0.5) % 360.0
                        two_finger_color = hsv_to_bgr(st.session_state.lock_hue)
                        hud_color = two_finger_color

                        # Glowing lock reticle around locked Index & Middle tips
                        ring_r = int(14 + min(18, speed * 0.6))
                        cv2.circle(glow_layer, lock_mid, ring_r, two_finger_color, 3, cv2.LINE_AA)
                        cv2.circle(core_layer, lock_mid, max(4, ring_r // 2), CYAN_CORE, 1, cv2.LINE_AA)
                        status_text = f"2-FINGER LOCK ROTATE HOLO-0{two_finger_active_id} [{two_finger_speed_mult:.1f}x SPEED]"
                    else:
                        st.session_state.lock_hue = (st.session_state.lock_hue + 4.0) % 360.0
                        hud_color = hsv_to_bgr(st.session_state.lock_hue)
                        status_text = "2-FINGER LOCKED (DRAW AN OBJECT FIRST)"

                # --- GESTURE 3: INDEX UP ONLY -> DRAW NEW 3D HOLOGRAM ---
                elif fingers[1] and not fingers[2] and not fingers[3] and not fingers[4]:
                    status_text = "DRAWING 3D HOLOGRAM..."
                    st.session_state.current_stroke.append(index_pt)
                    cv2.circle(glow_layer, index_pt, 10, CYAN_GLOW, 2, cv2.LINE_AA)

                # --- GESTURE 4: 3 FINGERS UP -> DELETE TARGETED OBJECT ALONE ---
                elif fingers[1] and fingers[2] and fingers[3] and not fingers[4]:
                    finalize_3d_object()
                    hud_color = RED_GLOW
                    if hovered_obj_id is not None and (t - st.session_state.delete_cooldown) > 0.8:
                        st.session_state.holo_objects = [o for o in st.session_state.holo_objects if o["id"] != hovered_obj_id]
                        if st.session_state.selected_obj_id == hovered_obj_id:
                            st.session_state.selected_obj_id = st.session_state.holo_objects[-1]["id"] if st.session_state.holo_objects else None
                        st.session_state.delete_cooldown = t
                        status_text = f"DELETED 3D HOLO-0{hovered_obj_id}"
                    else:
                        status_text = "DELETE MODE: POINT AT OBJECT"

                # --- SAFE HOVER (2 FINGERS SPREAD OR OPEN PALM) ---
                else:
                    finalize_3d_object()
                    status_text = "3D HOVER / NAVIGATION"

        for hand_lms in result.hand_landmarks:
            draw_iron_man_hand_hud(glow_layer, core_layer, hand_lms, w, h, t, hud_color)

    else:
        finalize_3d_object()
        st.session_state.grabbed_obj_id = None
        st.session_state.last_pinch = None
        st.session_state.two_hand_state = None
        st.session_state.two_hand_obj_id = None
        st.session_state.two_finger_obj_id = None
        st.session_state.last_two_finger_lock = None

    # --- Render All 3D Wireframe Holograms ---
    for obj in st.session_state.holo_objects:
        proj_pts, bbox = get_cached_proj(obj, proj_cache)

        is_grabbed = (obj["id"] == st.session_state.grabbed_obj_id)
        is_two_hand = (obj["id"] == two_hand_active_id)
        is_two_finger = (obj["id"] == two_finger_active_id)
        is_hovered = (obj["id"] == hovered_obj_id)
        is_link = (obj["id"] == link_target_id)

        if is_link:
            obj_color = GREEN_GLOW
        elif is_two_finger:
            obj_color = two_finger_color
        elif is_grabbed:
            obj_color = GOLD_GLOW
        elif is_two_hand:
            obj_color = PURPLE_GLOW
        elif is_hovered and hud_color == RED_GLOW:
            obj_color = RED_GLOW
        else:
            obj_color = CYAN_GLOW

        for u, v in obj["edges"]:
            cv2.line(glow_layer, proj_pts[u], proj_pts[v], obj_color, 4, cv2.LINE_AA)
            cv2.line(core_layer, proj_pts[u], proj_pts[v], CYAN_CORE, 1, cv2.LINE_AA)

        if is_grabbed or is_hovered or is_link or is_two_hand or is_two_finger:
            pct = int(obj.get("scale", 1.0) * 100)
            if is_two_finger:
                tag = f"3D-HOLO-0{obj['id']} [LOCK SPIN {two_finger_speed_mult:.1f}x]"
            elif is_grabbed:
                tag = f"3D-HOLO-0{obj['id']} [MOVE {pct}%]"
            elif is_two_hand:
                tag = f"3D-HOLO-0{obj['id']} [SCALE {pct}%]"
            elif is_link:
                tag = f"3D-HOLO-0{obj['id']} [LINK]"
            else:
                tag = f"3D-HOLO-0{obj['id']} [{pct}%]"
            draw_holo_brackets(glow_layer, core_layer, bbox, obj_color, label=tag)

    # --- Render Active Stroke ---
    if len(st.session_state.current_stroke) >= 2:
        pts = np.array(st.session_state.current_stroke, dtype=np.int32)
        cv2.polylines(glow_layer, [pts], isClosed=False, color=CYAN_GLOW, thickness=5, lineType=cv2.LINE_AA)
        cv2.polylines(core_layer, [pts], isClosed=False, color=CYAN_CORE, thickness=2, lineType=cv2.LINE_AA)

    st.session_state.hud_status = status_text

    bloom = cv2.GaussianBlur(glow_layer, (19, 19), 0)
    output = cv2.add(frame, bloom)
    output = cv2.add(output, glow_layer)
    output = cv2.add(output, core_layer)
    return output, len(st.session_state.holo_objects)

# --- Main UI Layout ---
col1, col2 = st.columns([4, 1])
with col2:
    run_cam = st.toggle("Activate 3D Holo-HUD", value=False)
    status_box = st.empty()
    count_box = st.empty()
    status_box.info(st.session_state.hud_status)
    count_box.metric("3D Holograms", len(st.session_state.holo_objects))

with col1:
    frame_placeholder = st.empty()

if run_cam:
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        st.error("Could not access webcam. Close any other app using the camera and try again.")
    else:
        with create_landmarker() as detector:
            while run_cam:
                ret, frame = cap.read()
                if not ret:
                    st.warning("Unable to read frame from webcam.")
                    break

                hud_frame, obj_count = process_frame(frame, detector)
                hud_rgb = cv2.cvtColor(hud_frame, cv2.COLOR_BGR2RGB)
                frame_placeholder.image(hud_rgb, channels="RGB", use_container_width=True)
                status_box.info(st.session_state.hud_status)
                count_box.metric("3D Holograms", obj_count)

        cap.release()
else:
    st.info("Switch on **Activate 3D Holo-HUD** on the right, draw a 3D shape with 1 finger, and lock your Index + Middle fingers together to fast-rotate it in 3D!")