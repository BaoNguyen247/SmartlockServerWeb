const streamUrl = 'http://localhost:8000/video_feed';

function startProcessedStream() {
    const streamElement = document.getElementById('processed-video-feed');
    if (!streamElement) {
        console.error('[faceRecognition] Element #processed-video-feed not found');
        return;
    }
    
    console.log('[faceRecognition] Starting main video feed:', streamUrl);
    streamElement.src = streamUrl;
}

function stopProcessedStream() {
    const streamElement = document.getElementById('processed-video-feed');
    if (!streamElement) {
        console.error('[faceRecognition] Element #processed-video-feed not found');
        return;
    }
    
    console.log('[faceRecognition] Stopping main video feed');
    streamElement.src = '';
    streamElement.removeAttribute('src');
}

// Export functions for use in other files
window.startProcessedStream = startProcessedStream;
window.stopProcessedStream = stopProcessedStream;

console.log('[faceRecognition.js] Loaded (manual control via showSection)');