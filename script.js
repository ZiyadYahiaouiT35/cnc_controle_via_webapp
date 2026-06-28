// State
let selectedImage = null;

// DOM Elements
const galleryContainer = document.getElementById('image-gallery');
const imgOriginal = document.getElementById('img-original');
const phOriginal = document.getElementById('ph-original');

// On Page Load
document.addEventListener('DOMContentLoaded', () => {
    // Only fetch images if we are on the dashboard page
    if (galleryContainer) {
        fetchImages();
    }
});

// Fetch image list from backend
async function fetchImages() {
    try {
        const response = await fetch('/api/images');
        const images = await response.json();
        
        galleryContainer.innerHTML = ''; // Clear loading text
        
        if (images.length === 0) {
            galleryContainer.innerHTML = '<p class="loading-text">No images found in "picturs_of_the_map" folder.</p>';
            return;
        }

        images.forEach(filename => {
            const item = document.createElement('div');
            item.className = 'gallery-item';
            item.onclick = () => selectImage(item, filename);
            
            // Determine correct URL path
            const imgPath = filename === 'final_map.jpg' ? '/final_map.jpg' : `/picturs_of_the_map/${filename}`;
            
            // Make the stitched map stand out visually
            if (filename === 'final_map.jpg') {
                item.style.borderColor = 'var(--secondary)';
                item.style.background = 'rgba(255,0,85,0.1)';
            }
            
            // Thumbnail
            const thumb = document.createElement('img');
            thumb.src = imgPath;
            thumb.alt = filename;
            
            // Label
            const label = document.createElement('p');
            label.textContent = filename;
            
            item.appendChild(thumb);
            item.appendChild(label);
            galleryContainer.appendChild(item);
        });
    } catch (error) {
        console.error("Failed to load images:", error);
        galleryContainer.innerHTML = '<p class="loading-text" style="color:red;">Error connecting to backend.</p>';
    }
}

// Handle Image Selection
function selectImage(element, filename) {
    // Update selection styling
    document.querySelectorAll('.gallery-item').forEach(el => el.classList.remove('selected'));
    element.classList.add('selected');
    
    // Update State
    selectedImage = filename;
    
    // Determine correct URL path
    const imgPath = filename === 'final_map.jpg' ? '/final_map.jpg' : `/picturs_of_the_map/${filename}`;
    
    // Show Original Image in Main View
    imgOriginal.src = imgPath;
    imgOriginal.style.display = 'block';
    phOriginal.style.display = 'none';
}



// Hardware Control logic
async function move(direction) {
    const response = await fetch('/api/move', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ direction: direction, step_size: 1.0 })
    });
    const data = await response.json();
    if (data.status === 'success') {
        const posX = document.getElementById('pos-x');
        const posY = document.getElementById('pos-y');
        if (posX && posY) {
            posX.textContent = data.x.toFixed(1);
            posY.textContent = data.y.toFixed(1);
        }
    }
}

// Automated Scan logic
async function startAutoScan() {
    const btnScan = document.getElementById('btn-scan');
    const btnStop = document.getElementById('btn-stop');
    
    btnScan.disabled = true;
    btnScan.innerHTML = "Scanning...";
    btnStop.disabled = false;
    
    try {
        await fetch('/api/start_scan', { method: 'POST' });
    } catch (e) {
        console.error("Failed to start scan:", e);
    }
}

async function stopAutoScan() {
    const btnScan = document.getElementById('btn-scan');
    const btnStop = document.getElementById('btn-stop');
    
    try {
        await fetch('/api/stop_scan', { method: 'POST' });
        btnStop.innerHTML = "Stopping...";
        setTimeout(() => {
            btnScan.disabled = false;
            btnScan.innerHTML = "▶ Start Auto Scan";
            btnStop.disabled = true;
            btnStop.innerHTML = "■ Stop";
        }, 2000);
    } catch (e) {
        console.error("Failed to stop scan:", e);
    }
}
