import base64
import json
import pathlib
import time

import cv2

PREFIX = "PQSB1"


def decode_frame(text):
    parts = text.strip().split("|")
    if len(parts) != 4 or parts[0] != PREFIX:
        return None
    try:
        total = int(parts[1])
        index = int(parts[2])
        if not (0 <= index < total):
            return None
        return index, total, base64.b64decode(parts[3])
    except Exception:
        return None


def main():
    out_dir = pathlib.Path.home() / "Downloads"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "pqsb-qr-payload.json"

    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if not cap.isOpened():
        print("ERRO: nao consegui abrir a camera do Windows.")
        return 1
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 3840)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 2160)
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)
    cap.set(cv2.CAP_PROP_FOCUS, 0)

    detector = cv2.QRCodeDetector()
    cv2.namedWindow("PQSB QR Camera", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("PQSB QR Camera", 640, 360)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"Camera: {width}x{height}")
    frames = {}
    print("Mostre os QR codes da wallet para a camera.")
    while True:
        ok, frame = cap.read()
        if not ok:
            continue
        data = try_decode(detector, frame)
        if data:
            decoded = decode_frame(data)
            if decoded:
                index, total, chunk = decoded
                frames[index] = chunk
                print(f"Frame {len(frames)}/{total}")
                if len(frames) == total:
                    payload = b"".join(frames[i] for i in range(total)).decode("utf-8")
                    out.write_text(payload, encoding="utf-8")
                    print(f"OK: {out}")
                    cap.release()
                    return 0
        cv2.imshow("PQSB QR Camera", frame)
        if cv2.waitKey(1) & 0xFF == 27:
            break

    cap.release()
    cv2.destroyAllWindows()
    print("Cancelado.")
    return 1


def try_decode(detector, frame):
    data, points, _ = detector.detectAndDecode(frame)
    if data:
        return data
    if points is None:
        return ""

    pts = points.reshape(-1, 2)
    x, y, w, h = cv2.boundingRect(pts)
    pad_x = int(w * 0.25)
    pad_y = int(h * 0.25)
    x0 = max(0, x - pad_x)
    y0 = max(0, y - pad_y)
    x1 = min(frame.shape[1], x + w + pad_x)
    y1 = min(frame.shape[0], y + h + pad_y)
    crop = frame[y0:y1, x0:x1]
    if crop.size == 0:
        return ""
    crop = cv2.resize(crop, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
    data2, _, _ = detector.detectAndDecode(crop)
    if data2:
        return data2

    try:
        from pyzbar.pyzbar import decode
        from PIL import Image
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        results = decode(Image.fromarray(gray))
        if results:
            return results[0].data.decode("utf-8")
    except Exception:
        pass

    return ""


if __name__ == "__main__":
    raise SystemExit(main())
