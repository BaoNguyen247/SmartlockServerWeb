let registrationProgress = 0;
let progressInterval;
let streamCanvas = null;
let streamCtx = null;
let isStreamingRegistration = false;

// ===== CAMERA STREAMING =====
function startRegistrationStream() {
    if (isStreamingRegistration) return;
    
    isStreamingRegistration = true;
    streamCanvas = document.getElementById('registration-video-canvas');
    
    if (!streamCanvas) {
        console.warn('[faceRegistrationControl] Canvas not found');
        return;
    }
    
    streamCtx = streamCanvas.getContext('2d');
    streamCanvas.width = streamCanvas.offsetWidth;
    streamCanvas.height = streamCanvas.offsetHeight;
    
    console.log('[faceRegistrationControl] Stream started - using daemon video feed');
    streamImage();
}

function streamImage() {
    if (!isStreamingRegistration) return;
    
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
        if (streamCtx && streamCanvas) {
            streamCtx.drawImage(img, 0, 0, streamCanvas.width, streamCanvas.height);
        }
        setTimeout(streamImage, 100);
    };
    img.onerror = () => {
        console.warn('[faceRegistrationControl] Stream image load failed, retrying...');
        setTimeout(streamImage, 500);
    };
    
    // Use daemon's video feed endpoint (NOT browser camera)
    img.src = `http://localhost:8000/api/add_face/video?t=${Date.now()}`;
}

function stopRegistrationStream() {
    isStreamingRegistration = false;
    if (streamCanvas && streamCtx) {
        streamCtx.fillStyle = '#000';
        streamCtx.fillRect(0, 0, streamCanvas.width, streamCanvas.height);
    }
}

// ===== PROGRESS TRACKING =====
function startProgressAnimation() {
    registrationProgress = 0;
    progressInterval = setInterval(() => {
        registrationProgress = Math.min(98, registrationProgress + 1);
        const progressText = document.getElementById('registration-progress-text');
        if (progressText) {
            progressText.textContent = registrationProgress + '%';
        }
    }, 500);
}

function completeProgress() {
    if (progressInterval) clearInterval(progressInterval);
    registrationProgress = 100;
    const progressText = document.getElementById('registration-progress-text');
    if (progressText) {
        progressText.textContent = '100%';
    }
}

// ===== JOB STATUS POLLING =====
function pollRegistrationStatus(jobId, statusEl, btn, progressOverlay) {
    console.log('[faceRegistrationControl] Polling job:', jobId);
    
    let pollCount = 0;
    const pollInterval = setInterval(async () => {
        pollCount++;
        console.log(`[faceRegistrationControl] Poll #${pollCount} for job ${jobId}`);
        
        try {
            const resp = await fetch(`http://localhost:8000/api/add_face/status/${jobId}`);
            
            if (!resp.ok) {
                console.error(`[faceRegistrationControl] Poll response not OK: ${resp.status}`);
                return;  // Keep polling, don't stop
            }
            
            const status = await resp.json();
            console.log('[faceRegistrationControl] Status response:', status);
            
            if (status.status === 'done') {
                clearInterval(pollInterval);
                completeProgress();
                
                if (statusEl) {
                    statusEl.textContent = '✓ Đăng ký khuôn mặt thành công!';
                    statusEl.className = 'text-sm text-green-600 font-semibold';
                }
                
                setTimeout(() => {
                    resetRegistrationForm();
                    if (statusEl) statusEl.textContent = '';
                    if (progressOverlay) progressOverlay.classList.add('hidden');
                    if (btn) btn.disabled = false;
                }, 2000);
                
            } else if (status.status === 'error') {
                clearInterval(pollInterval);
                completeProgress();
                
                if (statusEl) {
                    statusEl.textContent = '❌ ' + (status.message || 'Lỗi không xác định');
                    statusEl.className = 'text-sm text-red-600 font-semibold';
                }
                if (progressOverlay) progressOverlay.classList.add('hidden');
                if (btn) btn.disabled = false;
                
            } else if (status.status === 'running') {
                console.log('[faceRegistrationControl] Job still running...');
                // Keep polling
            }
        } catch (err) {
            console.error('[faceRegistrationControl] Poll error:', err);
            // Don't stop polling on network error, keep retrying
        }
    }, 2000);  // Poll every 2 seconds
}

// ===== MAIN REGISTRATION FUNCTION =====
async function startRegistration(e) {   
    // Prevent default form submission
    if (e && e.preventDefault) {
        e.preventDefault();
        e.stopPropagation();
    }
    
    console.log('[faceRegistrationControl] startRegistration called');
    
    const username = document.getElementById('username');
    const statusEl = document.getElementById('registration-status');
    const btn = document.getElementById('start-registration-btn');
    const progressOverlay = document.getElementById('registration-progress-overlay');
    
    // Debug: check if elements exist
    console.log('[faceRegistrationControl] Elements found:', {
        username: !!username,
        statusEl: !!statusEl,
        btn: !!btn,
        progressOverlay: !!progressOverlay
    });
    
    if (!username || !username.value) {
        console.log('[faceRegistrationControl] Username is empty');
        if (statusEl) {
            statusEl.textContent = '❌ Vui lòng nhập tên người dùng';
            statusEl.className = 'text-sm text-red-600';
        }
        return;
    }
    
    const usernameValue = username.value.trim();
    console.log('[faceRegistrationControl] Username:', usernameValue);
    
    if (btn) btn.disabled = true;
    if (statusEl) {
        statusEl.textContent = 'Đang bắt đầu...';
        statusEl.className = 'text-sm text-blue-600';
    }
    if (progressOverlay) progressOverlay.classList.remove('hidden');
    
    // Start video streaming to canvas (from daemon, NOT browser camera)
    startRegistrationStream();
    
    try {
        const url = `http://localhost:8000/api/add_face/start?username=${encodeURIComponent(usernameValue)}`;
        console.log('[faceRegistrationControl] Sending request to:', url);
        
        const resp = await fetch(url, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        const data = await resp.json();
        console.log('[faceRegistrationControl] Response status:', resp.status);
        console.log('[faceRegistrationControl] Response data:', data);
        
        if (resp.ok && data.status === 'accepted') {
            console.log('[faceRegistrationControl] Registration accepted with job ID:', data.job_id);
            
            // Start progress animation
            startProgressAnimation();
            
            // Start polling
            pollRegistrationStatus(data.job_id, statusEl, btn, progressOverlay);
        } else {
            console.log('[faceRegistrationControl] Registration failed');
            if (statusEl) {
                statusEl.textContent = '❌ ' + (data.message || 'Lỗi đăng ký');
                statusEl.className = 'text-sm text-red-600';
            }
            if (progressOverlay) progressOverlay.classList.add('hidden');
            stopRegistrationStream();
            if (btn) btn.disabled = false;
        }
    } catch (err) {
        console.error('[faceRegistrationControl] Catch error:', err);
        if (statusEl) {
            statusEl.textContent = '❌ Lỗi kết nối: ' + err.message;
            statusEl.className = 'text-sm text-red-600';
        }
        if (progressOverlay) progressOverlay.classList.add('hidden');
        stopRegistrationStream();
        if (btn) btn.disabled = false;
    }
}

// ===== FORM MANAGEMENT =====
function resetRegistrationForm() {
    const form = document.getElementById('registration-form');
    if (form) form.reset();
    
    const username = document.getElementById('username');
    if (username) username.value = '';
    
    registrationProgress = 0;
    
    const progressText = document.getElementById('registration-progress-text');
    if (progressText) progressText.textContent = '0%';
}

// ===== SECTION MANAGEMENT =====
function showSection(sectionId) {
    // Hide all sections
    const sections = ['face-recognition', 'face-registration', 'door-control', 'history'];
    
    sections.forEach(id => {
        const sectionElement = document.getElementById(id);
        if (sectionElement) {
            sectionElement.classList.add('hidden');
        }
    });

    // Remove active class from all sidebar items
    document.querySelectorAll('.sidebar-item').forEach(item => {
        item.classList.remove('active');
        item.classList.remove('bg-blue-50');
        const svg = item.querySelector('svg');
        if (svg) svg.classList.remove('text-blue-700');
        const span = item.querySelector('span');
        if (span) span.classList.remove('font-bold');
    });

    // Show requested section
    const requestedSection = document.getElementById(sectionId);
    if (requestedSection) {
        requestedSection.classList.remove('hidden');
    }
    
    // Mark sidebar item as active
    const sidebarItem = document.querySelector(`.sidebar-item[onclick*="${sectionId}"]`);
    if (sidebarItem) {
        sidebarItem.classList.add('active');
        sidebarItem.classList.add('bg-blue-50');
        const svg = sidebarItem.querySelector('svg');
        if (svg) svg.classList.add('text-blue-700');
        const span = sidebarItem.querySelector('span');
        if (span) span.classList.add('font-bold');
    }

    // Handle registration-specific logic
    if (sectionId === 'face-registration') {
        console.log('[faceRegistrationControl] Registration section activated');
    } else {
        stopRegistrationStream();
    }
}

// ===== INITIALIZATION =====
function initializeRegistrationButton() {
    console.log('[faceRegistrationControl] Initializing button');
    const btn = document.getElementById('start-registration-btn');
    
    if (!btn) {
        console.error('[faceRegistrationControl] ERROR: Button #start-registration-btn not found!');
        return;
    }
    
    console.log('[faceRegistrationControl] Button found, attaching listener');
    
    // Remove any existing listeners
    btn.onclick = null;
    
    // Add click listener
    btn.addEventListener('click', startRegistration, false);
    console.log('[faceRegistrationControl] Click listener attached');
}

// Wait for DOM to be ready
if (document.readyState === 'loading') {
    console.log('[faceRegistrationControl] DOM still loading, waiting...');
    document.addEventListener('DOMContentLoaded', initializeRegistrationButton);
} else {
    console.log('[faceRegistrationControl] DOM already loaded, initializing now');
    initializeRegistrationButton();
}

// Also try on window load
window.addEventListener('load', initializeRegistrationButton);

// Log when script loads
console.log('[faceRegistrationControl.js] Script loaded and ready');