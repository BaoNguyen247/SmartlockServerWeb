import cv2
import os
import numpy as np
import pickle
import time
import dlib
import threading
from imutils import face_utils
from typing import Dict


# ===== GLOBAL FRAME BUFFER FOR STREAMING =====
class AddFaceFrameBuffer:
    """Manages frame streaming for registration process."""
    def __init__(self):
        self.frame = None
        self.lock = threading.Lock()
    
    def update(self, frame):
        """Update the current frame."""
        with self.lock:
            self.frame = frame
    
    def get(self):
        """Get the current frame."""
        with self.lock:
            return self.frame.copy() if self.frame is not None else None


# Global instance
add_face_frame_buffer = AddFaceFrameBuffer()


def add_face_from_frames(name: str,
                         num_images: int = 100,
                         frame_interval: int = 10,
                         output_dir: str = None,
                         camera_index: int = 0) -> Dict[int, str]:
    """Capture face images with dlib detector and train LBPH model.
    
    Opens its own camera connection (isolated from daemon).
    Streams video frames for frontend display.
    
    Args:
        name: Person name
        num_images: Number of face images to collect
        frame_interval: Save 1 image every N frames
        output_dir: Base data directory
        camera_index: Camera device index (default 0)
    """
    
    # Setup directories
    base_dir = output_dir or os.path.join(os.path.dirname(__file__), '..', 'data')
    base_dir = os.path.abspath(base_dir)
    faces_dir = os.path.join(base_dir, 'faces')
    os.makedirs(faces_dir, exist_ok=True)

    print(f"[add_face_from_frames] Base directory: {base_dir}")
    print(f"[add_face_from_frames] Loading dlib detector...")
    
    # Load dlib detector
    detector = dlib.get_frontal_face_detector()

    person_path = os.path.join(faces_dir, name)
    os.makedirs(person_path, exist_ok=True)
    print(f"[add_face_from_frames] Saving faces to: {person_path}")

    # Open camera independently (NOT from daemon)
    print(f"[add_face_from_frames] Opening camera {camera_index}...")
    video = cv2.VideoCapture(camera_index)
    
    if not video.isOpened():
        raise RuntimeError(f"Cannot open camera {camera_index}")
    
    # Set camera properties
    video.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    video.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    video.set(cv2.CAP_PROP_FPS, 30)
    
    print("[add_face_from_frames] Camera opened successfully")

    count = 0
    frame_count = 0
    timeout_count = 0
    max_timeout = 300  # 10 seconds timeout

    try:
        while count < num_images:
            # Read frame directly from camera
            ret, frame = video.read()
            
            if not ret:
                print("[add_face_from_frames] Failed to read frame, reconnecting...")
                video.release()
                time.sleep(1)
                video = cv2.VideoCapture(camera_index)
                if not video.isOpened():
                    raise RuntimeError(f"Cannot reconnect to camera {camera_index}")
                continue
            
            if frame is None:
                timeout_count += 1
                if timeout_count > max_timeout:
                    raise RuntimeError("No frames received for 10 seconds")
                time.sleep(0.033)  # ~30 FPS
                continue
            
            timeout_count = 0
            
            # Convert to grayscale for detection
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            # Detect faces using dlib
            rects = detector(gray, 0)
            
            # Draw detections on frame for streaming
            display_frame = frame.copy()
            
            # Process each detected face
            for rect in rects:
                # Convert dlib rect to (x, y, w, h)
                (x, y, w, h) = face_utils.rect_to_bb(rect)
                
                # Draw rectangle on display frame
                cv2.rectangle(display_frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                
                # Validate face region
                if w > 0 and h > 0:
                    # Save every Nth frame (frame_interval)
                    if frame_count % frame_interval == 0 and count < num_images:
                        # Safe cropping - ensure coordinates are within bounds
                        frame_h, frame_w = frame.shape[:2]
                        if (x >= 0 and y >= 0 and x + w <= frame_w and y + h <= frame_h):
                            # Crop face from grayscale image
                            face = gray[y:y+h, x:x+w]
                            
                            # Check if face is valid (not empty)
                            if face.size > 0:
                                # Resize to 200x200
                                face = cv2.resize(face, (200, 200))
                                save_path = os.path.join(person_path, f"{count}.jpg")
                                cv2.imwrite(save_path, face)
                                count += 1
                                print(f"[add_face_from_frames] Saved {count}/{num_images}: {save_path}")
                                
                                # Draw saved count on frame
                                cv2.putText(display_frame, f"Saved: {count}/{num_images}", 
                                          (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
            # Add frame count info
            cv2.putText(display_frame, f"Detected: {len(rects)} face(s)", 
                       (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            
            # Update global frame buffer for streaming
            add_face_frame_buffer.update(display_frame)
            
            frame_count += 1
            time.sleep(0.033)  # ~30 FPS

    except KeyboardInterrupt:
        print("[add_face_from_frames] Stopping (KeyboardInterrupt)")
    except Exception as e:
        print(f"[add_face_from_frames] Error: {e}")
        raise
    finally:
        # Always release camera resources
        if video:
            video.release()
            print("[add_face_from_frames] Camera released")

    if count == 0:
        raise RuntimeError("No face images were collected.")

    print(f"[add_face_from_frames] Collected {count} face images")

    # ===== TRAIN LBPH MODEL =====
    print("[add_face_from_frames] Starting model training...")
    faces_list = []
    labels_list = []
    label_map = {}
    label_id = 0

    # Scan all persons in faces directory
    for person in sorted(os.listdir(faces_dir)):
        person_folder = os.path.join(faces_dir, person)
        
        # Skip if not a directory
        if not os.path.isdir(person_folder):
            continue
        
        # Map label ID to person name
        label_map[label_id] = person
        print(f"[add_face_from_frames] Loading faces for: {person}")
        
        # Load all face images for this person
        for image_name in sorted(os.listdir(person_folder)):
            img_path = os.path.join(person_folder, image_name)
            img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
            
            if img is not None:
                faces_list.append(img)
                labels_list.append(label_id)
        
        loaded_count = len([l for l in labels_list if l == label_id])
        print(f"[add_face_from_frames] Loaded {loaded_count} images for {person}")
        label_id += 1

    # Train only if we have faces
    if len(faces_list) > 0:
        print(f"[add_face_from_frames] Training LBPH model with {len(faces_list)} images from {label_id} persons...")
        recognizer = cv2.face.LBPHFaceRecognizer_create()
        recognizer.train(faces_list, np.array(labels_list))

        # Save model
        model_path = os.path.join(base_dir, 'lbph_model.yml')
        recognizer.save(model_path)
        print(f"[add_face_from_frames] Model saved to: {model_path}")

        # Save label map
        label_map_path = os.path.join(base_dir, 'label_map.pkl')
        with open(label_map_path, 'wb') as f:
            pickle.dump(label_map, f)
        print(f"[add_face_from_frames] Label map saved to: {label_map_path}")
        print(f"[add_face_from_frames] Label map: {label_map}")
        
        return label_map
    else:
        raise RuntimeError("No face images available for training.")


def add_face(name: str,
             camera_index: int = 0,
             output_dir: str = None,
             num_images: int = 100,
             frame_interval: int = 10) -> Dict[int, str]:
    """Wrapper function for add_face_from_frames.
    
    Args:
        name: Person name
        camera_index: Camera device index (default 0)
        output_dir: Base data directory
        num_images: Number of face images to collect (default 100)
        frame_interval: Save 1 image every N frames (default 10)
    
    Returns:
        Dictionary mapping label_id to person name
    """
    print("[add_face] Starting face registration...")
    return add_face_from_frames(
        name=name,
        num_images=num_images,
        frame_interval=frame_interval,
        output_dir=output_dir,
        camera_index=camera_index
    )