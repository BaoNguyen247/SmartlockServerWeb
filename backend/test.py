import cv2
import pickle
import dlib
from scipy.spatial import distance as dist
from imutils import face_utils
import numpy as np

# --- CÁC THÀNH PHẦN CHO ANTI-SPOOFING ---
# (Các hàm eye_aspect_ratio và box_center_distance giữ nguyên)
def eye_aspect_ratio(eye):
    A = dist.euclidean(eye[1], eye[5])
    B = dist.euclidean(eye[2], eye[4])
    C = dist.euclidean(eye[0], eye[3])
    ear = (A + B) / (2.0 * C)
    return ear

def box_center_distance(box1, box2):
    if box1 is None or box2 is None:
        return float('inf')
    x1, y1, w1, h1 = box1
    x2, y2, w2, h2 = box2
    center1 = (x1 + w1 // 2, y1 + h1 // 2)
    center2 = (x2 + w2 // 2, y2 + h2 // 2)
    return dist.euclidean(center1, center2)

# Các hằng số
EYE_AR_THRESH = 0.23
EYE_AR_CONSEC_FRAMES = 3

# Các biến trạng thái
COUNTER = 0
TOTAL = 0
LIVENESS_PROVEN = False
LIVE_FACE_BBOX = None

# --- Tải các mô hình ---
print("Đang tải facial landmark predictor...")
detector = dlib.get_frontal_face_detector()
predictor = dlib.shape_predictor("data/shape_predictor_68_face_landmarks.dat")
(lStart, lEnd) = face_utils.FACIAL_LANDMARKS_IDXS["left_eye"]
(rStart, rEnd) = face_utils.FACIAL_LANDMARKS_IDXS["right_eye"]

recognizer = cv2.face.LBPHFaceRecognizer_create()
recognizer.read("data/lbph_model.yml")
with open("data/label_map.pkl", "rb") as f:
    label_map = pickle.load(f)

# --- Khởi động camera ---
video = cv2.VideoCapture(0)

while True:
    ret, frame = video.read()
    if not ret:
        print("Không thể kết nối đến camera.")
        break

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    rects = detector(gray, 0)
    
    # Nếu có khuôn mặt trong khung hình
    if rects:
        rect = rects[0] 

        (x, y, w, h) = face_utils.rect_to_bb(rect)

        # --- GIAI ĐOẠN 1: YÊU CẦU XÁC THỰC SỰ SỐNG ---
        if not LIVENESS_PROVEN:
            shape = predictor(gray, rect)
            shape = face_utils.shape_to_np(shape)
            leftEye, rightEye = shape[lStart:lEnd], shape[rStart:rEnd]
            ear = (eye_aspect_ratio(leftEye) + eye_aspect_ratio(rightEye)) / 2.0

            if ear < EYE_AR_THRESH:
                COUNTER += 1
            else:
                if COUNTER >= EYE_AR_CONSEC_FRAMES:
                    LIVENESS_PROVEN = True
                    LIVE_FACE_BBOX = (x, y, w, h)
                    print("Da xac thuc su song! Vi tri da duoc khoa.")
                COUNTER = 0
            
            cv2.putText(frame, "Vui long chop mat", (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 255), 2)

        # --- GIAI ĐOẠN 2: ĐÃ XÁC THỰC, TIẾN HÀNH NHẬN DẠNG ---
        else:
            distance = box_center_distance(LIVE_FACE_BBOX, (x, y, w, h))
            
            if distance < 75:
                # Thêm kiểm tra an toàn cho việc cắt ảnh
                frame_h, frame_w = frame.shape[:2]
                if w > 0 and h > 0 and x >= 0 and y >= 0 and x + w <= frame_w and y + h <= frame_h:
                    face = gray[y:y+h, x:x+w]
                    face = cv2.resize(face, (200, 200))
                    label, confidence = recognizer.predict(face)
                    print(f"Label: {label}, Confidence: {confidence}")
                    name = "UNKNOWN"
                    if confidence < 50:
                        name = label_map.get(label, "UNKNOWN")
                    
                    cv2.putText(frame, name, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                    cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
            else:
                cv2.putText(frame, "Khuon mat khong hop le!", (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 0, 255), 2)

    # === BẮT ĐẦU THAY ĐỔI QUAN TRỌNG ===
    # Nếu không có khuôn mặt nào trong khung hình
    else:
        # Và nếu trước đó đã từng xác thực, thì bây giờ ta reset lại trạng tháiqq
        if LIVENESS_PROVEN:
            print("Khuon mat da bien mat. Reset lai he thong.")
            LIVENESS_PROVEN = False
            LIVE_FACE_BBOX = None
            COUNTER = 0
    # === KẾT THÚC THAY ĐỔI ===

    cv2.imshow("Nhan dien khuon mat - He thong Reset", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

video.release()
cv2.destroyAllWindows()