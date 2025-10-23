/**
 * Show a specific section and save it to localStorage
 * @param {string} sectionId - The ID of the section to show
 */
function showSection(sectionId) {
    console.log(`[app.js] showSection() called with: ${sectionId}`);
    console.trace('[app.js] showSection call stack');  // Debug: see where it's called from
    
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
        console.log(`[app.js] Section ${sectionId} is now visible`);
    } else {
        console.error(`[app.js] Section ${sectionId} not found!`);
        return;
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

    // ===== SAVE SECTION STATE TO LOCALSTORAGE =====
    localStorage.setItem('currentSection', sectionId);
    console.log(`[app.js] Saved section to localStorage: ${sectionId}`);

    // ===== VIDEO FEED MANAGEMENT =====
    if (sectionId === 'face-recognition') {
        console.log('[app.js] Recognition section - starting main feed');
        
        // Stop registration stream if running
        const regFeed = document.getElementById('processed-video-feed-registration');
        if (regFeed) {
            regFeed.src = '';
            regFeed.removeAttribute('src');
        }
        
        // Start main recognition stream
        if (window.startProcessedStream) {
            window.startProcessedStream();
        }
    } 
    else if (sectionId === 'face-registration') {
        console.log('[app.js] Registration section - stopping main feed');
        
        // Stop main recognition stream
        if (window.stopProcessedStream) {
            window.stopProcessedStream();
        }
    }
    else {
        // For other sections, stop all streams
        console.log(`[app.js] ${sectionId} section - stopping all feeds`);
        
        if (window.stopProcessedStream) {
            window.stopProcessedStream();
        }
        
        const regFeed = document.getElementById('processed-video-feed-registration');
        if (regFeed) {
            regFeed.src = '';
            regFeed.removeAttribute('src');
        }
    }
}

/**
 * Get the last viewed section from localStorage
 * @returns {string} The saved section ID or 'face-recognition' as default
 */
function getLastSection() {
    const saved = localStorage.getItem('currentSection');
    console.log(`[app.js] Retrieved saved section from localStorage: ${saved}`);
    return saved || 'face-recognition';
}

/**
 * Initialize the page on load
 */
function initializePage() {
    console.log('[app.js] Initializing page...');
    
    // Get the last viewed section
    const lastSection = getLastSection();
    
    // Show the last viewed section
    showSection(lastSection);
    
    console.log(`[app.js] Page initialized with section: ${lastSection}`);
}

/**
 * Setup sidebar event listeners (better than onclick)
 */
function setupSidebarListeners() {
    console.log('[app.js] Setting up sidebar listeners...');
    
    const sidebarItems = document.querySelectorAll('.sidebar-item');
    console.log(`[app.js] Found ${sidebarItems.length} sidebar items`);
    
    sidebarItems.forEach(item => {
        // Get the section from onclick attribute
        const onclickAttr = item.getAttribute('onclick');
        if (onclickAttr && onclickAttr.includes('showSection')) {
            // Extract section name from "showSection('face-recognition')"
            const match = onclickAttr.match(/showSection\('([^']+)'\)/);
            if (match) {
                const sectionId = match[1];
                console.log(`[app.js] Attaching click listener for section: ${sectionId}`);
                
                // Replace onclick with addEventListener
                item.onclick = null;  // Clear inline onclick
                item.addEventListener('click', (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    console.log(`[app.js] Sidebar item clicked for section: ${sectionId}`);
                    showSection(sectionId);
                });
            }
        }
    });
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    console.log('[app.js] DOMContentLoaded event fired');
    setupSidebarListeners();  // Setup event listeners first
    initializePage();
});

// Also initialize on window load as fallback
window.addEventListener('load', function() {
    console.log('[app.js] window.load event fired');
    // Make sure page is initialized
    const recognitionSection = document.getElementById('face-recognition');
    if (recognitionSection && recognitionSection.classList.contains('hidden')) {
        console.log('[app.js] Page not yet initialized, initializing now');
        initializePage();
    } else {
        console.log('[app.js] Page already initialized');
    }
});

console.log('[app.js] Script loaded and ready');