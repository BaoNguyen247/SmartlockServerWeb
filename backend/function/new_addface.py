import cv2
import os
import numpy as np
import pickle
import dlib  # Thêm thư viện dlib
from imutils import face_utils  # Thêm imutils để xử lý tọa độ

# Tạo thư mục lưu dữ liệu nếu chưa có
os.makedirs("data/faces", exist_ok=True)
video = cv2.VideoCapture(0)

# THAY ĐỔI: Khởi tạo bộ nhận diện khuôn mặt của Dlib
detector = dlib.get_frontal_face_detector()

name = input("Nhập tên người cần thêm: ")
path = f"data/faces/{name}"
os.makedirs(path, exist_ok=True)

count = 0  # Biến đếm số ảnh đã lưu
frame_count = 0  # Biến đếm số frame để lọc ảnh

print("Hãy nhìn thẳng vào camera...")

while True:
    ret, frame = video.read()  # Đọc frame từ video
    if not ret:  # Nếu không đọc được frame
        print("Không thể kết nối đến camera.")
        video.release()  # Giải phóng tài nguyên
        cv2.waitKey(1000)  # Đợi 1 giây
        print("Thử kết nối lại...")
        video = cv2.VideoCapture(0)
        continue

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)  # Chuyển ảnh sang thang độ xám
    
    # Sử dụng detector của Dlib để phát hiện khuôn mặt
    rects = detector(gray, 0)  # reacts là danh sách các hộp chữ nhật chứa khuôn mặt
    
    # Lặp qua các đối tượng 'rect' mà Dlib trả về
    for rect in rects:
        # Chuyển đổi đối tượng rect của dlib sang dạng (x, y, w, h)
        (x, y, w, h) = face_utils.rect_to_bb(rect)

        # Thêm một lớp kiểm tra để đảm bảo vùng khuôn mặt hợp lệ
        if w > 0 and h > 0:
            if frame_count % 10 == 0 and count < 100:  # Mỗi 10 frame mới lưu 1 ảnh
                face = gray[y:y+h, x:x+w]  # Cắt khuôn mặt
                
                # === SỬA LỖI (Thêm dòng kiểm tra bên dưới) ===
                # Chỉ thực hiện resize nếu 'face' không phải là một mảng rỗng
                if face.size > 0:
                    face = cv2.resize(face, (200, 200))  # Resize về 200x200
                    cv2.imwrite(f"{path}/{count}.jpg", face)  # Lưu ảnh
                    count += 1  # Tăng biến đếm ảnh đã lưu
                    print(f"Đã lưu ảnh thứ {count}")
                # === KẾT THÚC SỬA LỖI ===
    
            frame_count += 1  # đủ 10 frame mới lưu ảnh
            cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
            cv2.putText(frame, f"Saved: {count}/100", (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

    cv2.imshow("Thu Thap Khuon Mat", frame)
    if cv2.waitKey(1) == ord('q') or count >= 100:
        break

print(f"Hoàn tất thu thập {count} ảnh.")
video.release()
cv2.destroyAllWindows()

# =============================================================================
# PHẦN HUẤN LUYỆN MÔ HÌNH - KHÔNG CÓ GÌ THAY ĐỔI
# =============================================================================
print("Bắt đầu huấn luyện mô hình...")
faces, labels = [], []  # Danh sách khuôn mặt và nhãn tương ứng
label_map = {}  # Bản đồ nhãn
label_id = 0  # ID nhãn bắt đầu từ 0

for person in os.listdir("data/faces"):  # Duyệt qua từng người trong thư mục faces
    person_path = f"data/faces/{person}"
    if not os.path.isdir(person_path):
        continue
        
    label_map[label_id] = person  # Lưu nhãn vào bản đồ
    for image in os.listdir(person_path):  # Duyệt qua từng ảnh của người đó
        img_path = os.path.join(person_path, image)
        img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)  # Đọc ảnh thang độ xám
        if img is not None:
            faces.append(img)  # Thêm khuôn mặt vào danh sách
            labels.append(label_id)  # Thêm nhãn tương ứng
    label_id += 1  # Tăng ID nhãn cho người tiếp theo

if len(faces) > 0:
    recognizer = cv2.face.LBPHFaceRecognizer_create()  # Tạo bộ nhận diện LBPH
    recognizer.train(faces, np.array(labels))  # Huấn luyện mô hình, np.array chuyển labels thành mảng numpy
    recognizer.save("data/lbph_model.yml")  # Lưu mô hình vào file .yml

    # Lưu nhãn vào file .pkl
    with open("data/label_map.pkl", "wb") as f:  # Mở file để ghi nhãn
        pickle.dump(label_map, f)  # Lưu bản đồ nhãn vào file
    print("Huấn luyện thành công và đã lưu mô hình!")
else:
    print("Không có dữ liệu để huấn luyện.")