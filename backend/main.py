from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import StreamingResponse
import threading
import time
import cv2
import traceback
import uuid
from fastapi.responses import JSONResponse, StreamingResponse
print("[main.py] Starting imports...")

# Import router
try:
    from .api.api_door import router as door_router
    print("[main.py] ✓ api_door imported successfully")
except Exception as e:
    print(f"[main.py] ✗ FAILED to import api_door: {e}")
    traceback.print_exc()
    door_router = None

# Import daemon and related components
try:
    from .function.camera_daemon import (
        FaceRecognitionWorker, 
        global_processed_frame,
        registration_active,
        daemon_stop_signal
    )
    print("[main.py] ✓ camera_daemon imported successfully")
except Exception as e:
    print(f"[main.py] ✗ FAILED to import camera_daemon: {e}")
    traceback.print_exc()

app = FastAPI()     

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
if door_router:
    app.include_router(door_router)
    print("[main.py] ✓ door_router included")
else:
    print("[main.py] ✗ door_router is None, skipping include")

# Debug: Print all registered routes
print("\n[main.py] Registered routes:")
for route in app.routes:
    if hasattr(route, 'path') and hasattr(route, 'methods'):
        print(f"  {route.methods} {route.path}")
print()

# ===== DAEMON WORKER STATE =====
daemon_thread = None
daemon_worker = None
daemon_lock = threading.Lock()
daemon_active = False



registration_jobs = {}  # Track registration jobs: {job_id: {"status": "running/done/error", "username": "...", "error": "..."}}
registration_job_lock = threading.Lock()


def run_registration_background(job_id: str, username: str):
    """Run face registration in background thread."""
    print(f"[add_face_background] Starting job {job_id} for user {username}")
    
    global registration_jobs
    
    try:
        # Call add_face function
        from .function.add_face import add_face
        
        result = add_face(
            name=username,
            camera_index=0,
            num_images=100,
            frame_interval=10
        )
        
        print(f"[add_face_background] Job {job_id} completed successfully")
        
        # Update job status
        with registration_job_lock:
            if job_id in registration_jobs:
                registration_jobs[job_id]['status'] = 'done'
                registration_jobs[job_id]['message'] = 'Face registration completed successfully'
                registration_jobs[job_id]['result'] = result
    
    except Exception as e:
        print(f"[add_face_background] Job {job_id} failed: {e}")
        
        # Update job status with error
        with registration_job_lock:
            if job_id in registration_jobs:
                registration_jobs[job_id]['status'] = 'error'
                registration_jobs[job_id]['message'] = str(e)



def start_daemon_worker(video_source=0):
    """Start the face recognition worker in a background thread."""
    global daemon_thread, daemon_worker, daemon_active
    
    with daemon_lock:
        if daemon_active:
            print("[main.py] ⚠ Daemon is already running")
            return False
        
        try:
            daemon_stop_signal.clear()  # Clear the stop signal before starting

            daemon_worker = FaceRecognitionWorker(video_source=video_source)
            daemon_thread = threading.Thread(target=daemon_worker.run_stream, daemon=True)
            daemon_thread.start()
            daemon_active = True
            print("[main.py] ✓ Daemon worker started on port 8000")
            return True
        except Exception as e:
            print(f"[main.py] ✗ Failed to start daemon worker: {e}")
            traceback.print_exc()
            daemon_active = False
            return False

def stop_daemon_worker():
    """Stop the daemon worker thread."""
    global daemon_thread, daemon_worker, daemon_active
    
    with daemon_lock:
        if not daemon_active:
            print("[main.py] ⚠ Daemon is not running")
            return False
        
        try:
            daemon_stop_signal.set()  # Signal the worker to stop
            daemon_active = False
            
            # Wait for thread to finish (max 5 seconds)
            if daemon_thread and daemon_thread.is_alive():
                daemon_thread.join(timeout=5)
                if daemon_thread.is_alive():
                    print("[main.py] ⚠ Daemon thread did not stop cleanly")
                else:
                    print("[main.py] ✓ Daemon thread stopped cleanly")
            
            print("[main.py] ✓ Daemon worker stopped")
            return True
        except Exception as e:
            print(f"[main.py] ✗ Failed to stop daemon worker: {e}")
            return False


# Start the daemon on app startup
start_daemon_worker(video_source=0)

# ===== ADD FACE VIDEO STREAMING =====
def generate_add_face_mjpeg_stream():
    """Generate MJPEG stream from add_face_frame_buffer."""
    from .function.add_face import add_face_frame_buffer
    
    frame_skip = 0
    while True:
        frame = add_face_frame_buffer.get()
        
        if frame is None:
            time.sleep(0.05)
            continue
        
        # Skip frames to reduce load
        frame_skip += 1
        if frame_skip < 2:
            continue
        frame_skip = 0
        
        try:
            ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            if not ret:
                time.sleep(0.033)
                continue
            
            frame_bytes = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n'
                   b'Content-Length: ' + str(len(frame_bytes)).encode() + b'\r\n'
                   b'\r\n' + frame_bytes + b'\r\n')
        except Exception as e:
            print(f"[add_face_video] Error encoding frame: {e}")
            time.sleep(0.033)
            continue
        
        time.sleep(1/30)  # 30 FPS



def generate_mjpeg_stream():
    """Generate MJPEG stream from global_processed_frame."""
    from .function import camera_daemon
    
    frame_count = 0
    skip_frames = 0
    while True:
        frame = camera_daemon.global_processed_frame
        
        if frame is None:
            time.sleep(0.1)
            frame_count += 1
            if frame_count > 300:
                print("[video_feed] WARNING: No frames received from daemon for 30 seconds!")
                frame_count = 0
            continue
        
        # Skip some frames to reduce load
        skip_frames += 1
        if skip_frames < 2:
            continue
        skip_frames = 0
        
        try:
            ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            if not ret:
                time.sleep(0.05)
                continue
            
            frame_bytes = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n'
                   b'Content-Length: ' + str(len(frame_bytes)).encode() + b'\r\n'
                   b'\r\n' + frame_bytes + b'\r\n')
        except Exception as e:
            print(f"[video_feed] Error encoding frame: {e}")
            time.sleep(0.05)
            continue
        
        time.sleep(1/30)


@app.get('/video_feed')
def video_feed():
    """Stream processed video feed (for face recognition page)."""
    print("[video_feed] Client connected")
    return StreamingResponse(
        generate_mjpeg_stream(), 
        media_type='multipart/x-mixed-replace; boundary=frame'
    )


# ===== HEALTH CHECK =====
@app.get('/health')
def health():
    return {'status': 'ok', 'daemon': 'running' if daemon_active else 'stopped'}

# ===== DAEMON CONTROL ENDPOINTS =====
@app.post('/daemon/activate')
async def activate_daemon():
    """Activate (start) the face recognition daemon."""
    result = start_daemon_worker(video_source=0)
    if result:
        return {"status": "success", "message": "Daemon activated"}
    else:
        return {"status": "error", "message": "Daemon is already running or failed to start"}

@app.post('/daemon/deactivate')
async def deactivate_daemon():
    """Deactivate (stop) the face recognition daemon."""
    result = stop_daemon_worker()
    if result:
        return {"status": "success", "message": "Daemon deactivated"}
    else:
        return {"status": "error", "message": "Daemon is not running or failed to stop"}

@app.get('/daemon/status')
async def daemon_status():
    """Get the current status of the daemon."""
    return {"daemon_active": daemon_active, "status": "running" if daemon_active else "stopped"}

@app.get('/api/add_face/video')
def add_face_video_feed():
    """Stream video during face registration."""
    print("[api/add_face/video] Client connected")
    return StreamingResponse(
        generate_add_face_mjpeg_stream(), 
        media_type='multipart/x-mixed-replace; boundary=frame'
    )
@app.get('/api/add_face/status/{job_id}')
async def add_face_status(job_id: str):
    """Get status of face registration job."""
    with registration_job_lock:
        if job_id not in registration_jobs:
            return {
                "job_id": job_id,
                "status": "not_found",
                "message": "Job not found"
            }
        
        job = registration_jobs[job_id]
        
        if job["status"] == "running":
            return {
                "job_id": job_id,
                "status": "running",
                "username": job["username"],
                "message": "Face registration in progress..."
            }
        elif job["status"] == "done":
            return {
                "job_id": job_id,
                "status": "done",
                "username": job["username"],
                "message": f"Face registration completed for {job['username']}",
                "result": job.get("result")
            }
        else:  # error
            return {
                "job_id": job_id,
                "status": "error",
                "username": job["username"],
                "message": f"Registration failed: {job['error']}"
            }


@app.post('/api/add_face/start')
async def start_add_face(username: str):
    """Start face registration job in background."""
    global registration_jobs, registration_active
    
    print(f"[add_face/start] Received request for username: {username}")
    
    if not username or not username.strip():
        return JSONResponse(
            status_code=400,
            content={"status": "error", "message": "Username required"}
        )
    
    if registration_active.is_set():
        return JSONResponse(
            status_code=400,
            content={"status": "error", "message": "Registration already in progress"}
        )
    
    job_id = str(uuid.uuid4())
    username = username.strip()
    
    # Store job info
    with registration_job_lock:
        registration_jobs[job_id] = {
            "status": "running",
            "username": username,
            "progress": 0,
            "message": "Starting registration..."
        }
    
    # Start background thread
    thread = threading.Thread(
        target=run_registration_background,
        args=(job_id, username),
        daemon=True
    )
    thread.start()
    
    print(f"[add_face/start] Job {job_id} started")
    
    return JSONResponse(
        status_code=200,
        content={
            "status": "accepted",
            "job_id": job_id,
            "message": "Registration started"
        }
    )