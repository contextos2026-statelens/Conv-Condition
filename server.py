from flask import Flask, request, jsonify, send_from_directory
import os
import socket
from datetime import datetime

# 自身のIPアドレスを取得する関数
def get_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # 実際にネットワークに接続せず、最適なインターフェースのIPを取得
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, 'public')

app = Flask(__name__, static_folder=PUBLIC_DIR)

current_state = {
    "heart": {"stress": 0.0, "arousal": 0.0, "calm": 0.0, "focus": 0.0, "heartRate": None, "timestamp": None},
    "gaze": {"strength": 0.0, "headYaw": 0.0, "headPitch": 0.0, "headRoll": 0.0, "tiltX": 0.0, "tiltY": 0.0, "timestamp": None},
    "heart_raw": None,
    "gaze_raw": None,
    "last_updated": None
}


def _to_float(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clamp01(value):
    return max(0.0, min(1.0, value))


def _find_first_numeric(obj, keys):
    """ネストが深いJSONでも、候補キーの最初の数値を探す。"""
    if isinstance(obj, dict):
        for k in keys:
            if k in obj:
                v = _to_float(obj.get(k))
                if v is not None:
                    return v
        for v in obj.values():
            found = _find_first_numeric(v, keys)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_first_numeric(item, keys)
            if found is not None:
                return found
    return None

@app.route('/')
def index():
    return send_from_directory(PUBLIC_DIR, 'index.html')

@app.route('/api/heart', methods=['POST'])
def receive_heart():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"status": "error"}), 400

    payload = data.get("currentData", data) if isinstance(data, dict) else {}
    heart_rate = _find_first_numeric(
        payload, ("heart_rate", "heartRate", "heart_rate_bpm", "bpm", "heartRateBpm")
    )

    stress = _find_first_numeric(payload, ("stress", "tension"))
    if stress is None and heart_rate is not None:
        # 心拍だけ来るケース向けの簡易正規化 (55-125bpm -> 0.0-1.0)
        stress = _clamp01((heart_rate - 55.0) / 70.0)
    if stress is None:
        stress = 0.0

    arousal = _find_first_numeric(payload, ("arousal", "activation"))
    signal_conf = _find_first_numeric(payload, ("signal_confidence", "signalConfidence"))
    if arousal is None:
        arousal = signal_conf if signal_conf is not None else stress

    calm = _find_first_numeric(payload, ("calm", "relax"))
    if calm is None:
        calm = 1.0 - stress
    calm = _clamp01(calm)

    focus = _find_first_numeric(payload, ("focus", "concentration"))
    if focus is None:
        focus = signal_conf if signal_conf is not None else 0.0
    focus = _clamp01(focus)

    current_state["heart"].update({
        "stress": _clamp01(stress),
        "arousal": _clamp01(arousal),
        "calm": calm,
        "focus": focus,
        "heartRate": heart_rate,
        "timestamp": datetime.now().isoformat()
    })
    current_state["heart_raw"] = payload
    current_state["last_updated"] = datetime.now().isoformat()
    return jsonify({"status": "ok"})


@app.route('/api/gaze', methods=['POST'])
def receive_gaze():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"status": "error"}), 400

    payload = data.get("currentData", data) if isinstance(data, dict) else {}

    strength = _find_first_numeric(payload, ("strength", "eyeMoveStrength", "eog_power", "powerLeft", "blinkStrength"))
    head_yaw = _find_first_numeric(payload, ("yaw", "headAngleYaw", "tiltX", "accX"))
    head_pitch = _find_first_numeric(payload, ("pitch", "headAnglePitch", "tiltY", "accY"))
    head_roll = _find_first_numeric(payload, ("roll", "headAngleRoll"))
    tilt_x = _find_first_numeric(payload, ("tiltX", "accX"))
    tilt_y = _find_first_numeric(payload, ("tiltY", "accY"))

    if strength is None:
        eye_up = abs(_find_first_numeric(payload, ("eyeMoveUp",)) or 0.0)
        eye_down = abs(_find_first_numeric(payload, ("eyeMoveDown",)) or 0.0)
        eye_left = abs(_find_first_numeric(payload, ("eyeMoveLeft",)) or 0.0)
        eye_right = abs(_find_first_numeric(payload, ("eyeMoveRight",)) or 0.0)
        strength = max(eye_up, eye_down, eye_left, eye_right)

    current_state["gaze"].update({
        "strength": strength if strength is not None else 0.0,
        "headYaw": head_yaw if head_yaw is not None else 0.0,
        "headPitch": head_pitch if head_pitch is not None else 0.0,
        "headRoll": head_roll if head_roll is not None else 0.0,
        "tiltX": tilt_x if tilt_x is not None else 0.0,
        "tiltY": tilt_y if tilt_y is not None else 0.0,
        "timestamp": datetime.now().isoformat()
    })
    current_state["gaze_raw"] = payload
    current_state["last_updated"] = datetime.now().isoformat()
    return jsonify({"status": "ok"})

@app.route('/api/state', methods=['GET'])
def get_state():
    return jsonify(current_state)

@app.route('/<path:path>')
def static_proxy(path):
    return send_from_directory(PUBLIC_DIR, path)

if __name__ == '__main__':
    my_ip = get_ip()
    print("\n" + "="*50)
    print("Conversation Condition Monitor - Server Started")
    print(f"Server is running on: http://{my_ip}:5080")
    print(f"Local access: http://localhost:5080")
    print("="*50 + "\n")
    
    app.run(host='0.0.0.0', port=5080, debug=False)
