import cv2
import pickle
import dlib
from scipy.spatial import distance as dist
from imutils import face_utils
import numpy as np
import threading
import time
import paho.mqtt.client as mqtt
import os

# ===== SHARED STATE =====
global_processed_frame = None
registration_active = threading.Event()
daemon_stop_signal = threading.Event()

# Configuration
DOOR_HOLD_TIME = 7
MQTT_BROKER = "localhost"
MQTT_PORT = 1883
MQTT_TOPIC_CONTROL = "door/control"

# Anti-spoofing constants
EYE_AR_THRESH = 0.23
EYE_AR_CONSEC_FRAMES = 3

# MQTT client
mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
try:
    mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)
    mqtt_client.loop_start()
    print("[camera_daemon] MQTT connected")
except Exception as e:
    print(f"[camera_daemon] MQTT connect failed: {e}")


def eye_aspect_ratio(eye):
    """Calculate eye aspect ratio for liveness detection."""
    A = dist.euclidean(eye[1], eye[5])
    B = dist.euclidean(eye[2], eye[4])
    C = dist.euclidean(eye[0], eye[3])
    ear = (A + B) / (2.0 * C)
    return ear


def box_center_distance(box1, box2):
    """Calculate distance between centers of two bounding boxes."""
    if box1 is None or box2 is None:
        return float('inf')
    x1, y1, w1, h1 = box1
    x2, y2, w2, h2 = box2
    center1 = (x1 + w1 // 2, y1 + h1 // 2)
    center2 = (x2 + w2 // 2, y2 + h2 // 2)
    return dist.euclidean(center1, center2)


class FaceRecognitionWorker:
    def __init__(self, video_source=0):
        """Initialize face recognition worker with anti-spoofing."""
        self.video_source = video_source
        self.client = mqtt_client
        
        # Get data directory
        base_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        base_dir = os.path.abspath(base_dir)
        
        # Load dlib detector
        print("[camera_daemon] Loading dlib detector...")
        self.detector = dlib.get_frontal_face_detector()
        
        # Load landmark predictor
        landmark_path = os.path.join(base_dir, 'shape_predictor_68_face_landmarks.dat')
        print(f"[camera_daemon] Loading facial landmark predictor from {landmark_path}...")
        try:
            self.predictor = dlib.shape_predictor(landmark_path)
        except Exception as e:
            print(f"[camera_daemon] WARNING: Landmark predictor not found: {e}")
            self.predictor = None
        
        if self.predictor:
            (self.lStart, self.lEnd) = face_utils.FACIAL_LANDMARKS_IDXS["left_eye"]
            (self.rStart, self.rEnd) = face_utils.FACIAL_LANDMARKS_IDXS["right_eye"]
        
        # Load LBPH recognizer
        print("[camera_daemon] Loading LBPH recognizer...")
        self.recognizer = cv2.face.LBPHFaceRecognizer_create()
        model_path = os.path.join(base_dir, 'lbph_model.yml')
        try:
            self.recognizer.read(model_path)
            print(f"[camera_daemon] LBPH model loaded from {model_path}")
        except Exception as e:
            print(f"[camera_daemon] LBPH model not found: {e}")
        
        # Load label map
        label_map_path = os.path.join(base_dir, 'label_map.pkl')
        try:
            with open(label_map_path, "rb") as f:
                self.label_map = pickle.load(f)
            print(f"[camera_daemon] Label map loaded: {self.label_map}")
        except Exception as e:
            print(f"[camera_daemon] Label map not found: {e}")
            self.label_map = {}
        
        # Liveness state
        self.counter = 0
        self.liveness_proven = False
        self.live_face_bbox = None
        self.door_open = False
        self.last_open_time = 0
        self.door_hold_time = DOOR_HOLD_TIME

    def process_frame(self, frame):
        """Process frame: detect faces, verify liveness, and recognize."""
        global global_processed_frame
        
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        rects = self.detector(gray, 0)
        
        # If face detected
        if rects:
            rect = rects[0]
            (x, y, w, h) = face_utils.rect_to_bb(rect)
            
            # PHASE 1: LIVENESS VERIFICATION (if predictor available)
            if self.predictor and not self.liveness_proven:
                try:
                    shape = self.predictor(gray, rect)
                    shape = face_utils.shape_to_np(shape)
                    leftEye = shape[self.lStart:self.lEnd]
                    rightEye = shape[self.rStart:self.rEnd]
                    ear = (eye_aspect_ratio(leftEye) + eye_aspect_ratio(rightEye)) / 2.0
                    
                    if ear < EYE_AR_THRESH:
                        self.counter += 1
                    else:
                        if self.counter >= EYE_AR_CONSEC_FRAMES:
                            self.liveness_proven = True
                            self.live_face_bbox = (x, y, w, h)
                            print("[camera_daemon] Liveness verified! Face position locked.")
                        self.counter = 0
                    
                    cv2.putText(frame, f"EAR: {ear:.2f} | Blinks: {self.counter}", (x, y - 10), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                    cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 255), 2)
                except Exception as e:
                    print(f"[camera_daemon] Liveness check error: {e}")
            
            # PHASE 2: RECOGNITION (after liveness verified or no predictor)
            else:
                # If we have predictor, check distance; otherwise skip this check
                if self.predictor and self.liveness_proven:
                    distance = box_center_distance(self.live_face_bbox, (x, y, w, h))
                    if distance >= 75:
                        cv2.putText(frame, "Khuon mat khong hop le!", (x, y - 10), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 0, 255), 2)
                        global_processed_frame = frame.copy()
                        return
                
                # Perform recognition
                frame_h, frame_w = frame.shape[:2]
                if (w > 0 and h > 0 and x >= 0 and y >= 0 and 
                    x + w <= frame_w and y + h <= frame_h):
                    face = gray[y:y+h, x:x+w]
                    
                    if face.size > 0:
                        face = cv2.resize(face, (200, 200))
                        
                        try:
                            label, confidence = self.recognizer.predict(face)
                            print(f"[camera_daemon] Label: {label}, Confidence: {confidence}")
                            
                            name = "UNKNOWN"
                            color = (0, 0, 255)  # Red for unknown
                            
                            if confidence < 80:  # Threshold for recognition
                                name = self.label_map.get(label, "UNKNOWN")
                                color = (0, 255, 0)  # Green for recognized
                                current_time = time.time()
                                
                                if not self.door_open and (current_time - self.last_open_time > self.door_hold_time):
                                    self.client.publish(MQTT_TOPIC_CONTROL, "unlock")
                                    print(f"[camera_daemon] Door unlocked for {name}")
                                    self.door_open = True
                                    self.last_open_time = current_time
                            
                            cv2.putText(frame, f"{name} ({confidence:.0f})", (x, y - 10), 
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
                            cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
                        except Exception as e:
                            print(f"[camera_daemon] Recognition error: {e}")
                            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 0, 255), 2)
        
        # No face detected
        else:
            if self.liveness_proven:
                print("[camera_daemon] Face disappeared. Resetting system.")
                self.liveness_proven = False
                self.live_face_bbox = None
                self.counter = 0
        
        # Check door hold time expiry
        if self.door_open and (time.time() - self.last_open_time > self.door_hold_time):
            self.door_open = False
            print("[camera_daemon] Door hold time expired, ready for next unlock")
        
        # Update global frame buffer
        global_processed_frame = frame.copy()

    def run_stream(self):
        """Main loop: capture and process video frames."""
        global daemon_stop_signal
        
        video = cv2.VideoCapture(self.video_source)
        if not video.isOpened():
            print(f"[camera_daemon] ERROR: cannot open video source {self.video_source}")
            return
        
        print(f"[camera_daemon] Video stream opened: {self.video_source}")
        
        try:
            frame_count = 0
            while not daemon_stop_signal.is_set():
                ret, frame = video.read()
                if not ret:
                    print("[camera_daemon] Failed to read frame, reconnecting...")
                    video.release()
                    time.sleep(1)
                    video = cv2.VideoCapture(self.video_source)
                    continue
                
                self.process_frame(frame)
                frame_count += 1
                
                if frame_count % 100 == 0:
                    print(f"[camera_daemon] Processed {frame_count} frames")
                
                time.sleep(1/30)  # 30 FPS
        
        except KeyboardInterrupt:
            print("[camera_daemon] Stopping worker (KeyboardInterrupt)")
        except Exception as e:
            print(f"[camera_daemon] Unexpected error in run_stream: {e}")
        finally:
            video.release()
            print("[camera_daemon] Video stream released")