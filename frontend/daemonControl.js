async function checkDaemonStatus() {
    try {
        const resp = await fetch('http://localhost:8000/daemon/status');
        if (!resp.ok) throw new Error('Failed to fetch daemon status');
        
        const data = await resp.json();
        const statusEl = document.getElementById('daemon-status');
        
        if (data.daemon_active) {
            statusEl.textContent = '🟢 Đang chạy';
            statusEl.className = 'text-lg font-bold text-green-600';
        } else {
            statusEl.textContent = '🔴 Dừng';
            statusEl.className = 'text-lg font-bold text-red-600';
        }
    } catch (err) {
        console.error('[daemonControl] checkDaemonStatus error:', err);
        const statusEl = document.getElementById('daemon-status');
        statusEl.textContent = '❓ Không xác định';
        statusEl.className = 'text-lg font-bold text-gray-600';
    }
}

async function activateDaemon() {
    const statusEl = document.getElementById('daemon-control-status');
    const btn = document.getElementById('daemon-activate-btn');
    
    btn.disabled = true;
    statusEl.textContent = 'Đang kích hoạt...';
    statusEl.className = 'text-sm text-center text-blue-700 p-3 bg-blue-50 rounded border border-blue-200';
    
    try {
        const resp = await fetch('http://localhost:8000/daemon/activate', { method: 'POST' });
        const data = await resp.json();
        
        if (resp.ok) {
            statusEl.textContent = '✓ Daemon đã kích hoạt';
            statusEl.className = 'text-sm text-center text-green-700 p-3 bg-green-50 rounded border border-green-200';
            console.log('[daemonControl] Daemon activated successfully');
            
            // Update status indicator
            setTimeout(checkDaemonStatus, 500);
            
            // Clear message after 3 seconds
            setTimeout(() => {
                statusEl.textContent = '';
            }, 3000);
        } else {
            statusEl.textContent = `❌ ${data.message || 'Lỗi kích hoạt'}`;
            statusEl.className = 'text-sm text-center text-red-700 p-3 bg-red-50 rounded border border-red-200';
        }
    } catch (err) {
        console.error('[daemonControl] activateDaemon error:', err);
        statusEl.textContent = `❌ Lỗi: ${err.message}`;
        statusEl.className = 'text-sm text-center text-red-700 p-3 bg-red-50 rounded border border-red-200';
    } finally {
        btn.disabled = false;
    }
}

async function deactivateDaemon() {
    const statusEl = document.getElementById('daemon-control-status');
    const btn = document.getElementById('daemon-deactivate-btn');
    
    btn.disabled = true;
    statusEl.textContent = 'Đang dừng...';
    statusEl.className = 'text-sm text-center text-blue-700 p-3 bg-blue-50 rounded border border-blue-200';
    
    try {
        const resp = await fetch('http://localhost:8000/daemon/deactivate', { method: 'POST' });
        const data = await resp.json();
        
        if (resp.ok) {
            statusEl.textContent = '✓ Daemon đã dừng';
            statusEl.className = 'text-sm text-center text-orange-700 p-3 bg-orange-50 rounded border border-orange-200';
            console.log('[daemonControl] Daemon deactivated successfully');
            
            // Update status indicator
            setTimeout(checkDaemonStatus, 500);
            
            // Clear message after 3 seconds
            setTimeout(() => {
                statusEl.textContent = '';
            }, 3000);
        } else {
            statusEl.textContent = `❌ ${data.message || 'Lỗi dừng'}`;
            statusEl.className = 'text-sm text-center text-red-700 p-3 bg-red-50 rounded border border-red-200';
        }
    } catch (err) {
        console.error('[daemonControl] deactivateDaemon error:', err);
        statusEl.textContent = `❌ Lỗi: ${err.message}`;
        statusEl.className = 'text-sm text-center text-red-700 p-3 bg-red-50 rounded border border-red-200';
    } finally {
        btn.disabled = false;
    }
}

document.addEventListener('DOMContentLoaded', () => {
    console.log('[daemonControl.js] Initializing...');
    
    // Check daemon status on load
    checkDaemonStatus();
    
    // Attach button handlers
    const activateBtn = document.getElementById('daemon-activate-btn');
    const deactivateBtn = document.getElementById('daemon-deactivate-btn');
    
    if (activateBtn) {
        activateBtn.addEventListener('click', activateDaemon);
        console.log('[daemonControl.js] Activate button attached');
    }
    
    if (deactivateBtn) {
        deactivateBtn.addEventListener('click', deactivateDaemon);
        console.log('[daemonControl.js] Deactivate button attached');
    }
    
    // Refresh status every 10 seconds
    setInterval(checkDaemonStatus, 10000);
});