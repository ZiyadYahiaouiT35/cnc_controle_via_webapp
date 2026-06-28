document.addEventListener('DOMContentLoaded', () => {
    initMap();
});

let map = null;
let imageOverlay = null;
let isShowingAnalyzed = false;

async function initMap() {
    try {
        const response = await fetch('/api/map_info');
        const data = await response.json();
        
        if (data.status === 'error') {
            document.getElementById('leaflet-map').innerHTML = `<div style="color: white; text-align: center; padding-top: 20%; font-size: 1.2rem;">${data.message}</div>`;
            return;
        }
        
        const w = data.width;
        const h = data.height;
        
        // Initialize Leaflet Map
        map = L.map('leaflet-map', {
            crs: L.CRS.Simple,
            minZoom: -3,
            maxZoom: 2,
            zoomControl: true
        });
        
        // Coordinate system in Leaflet Simple is [y, x].
        const bounds = [[0, 0], [h, w]];
        
        // Use analyzed map if it exists, otherwise use original
        const cacheBuster = '?t=' + new Date().getTime();
        let imageUrl = '/final_map.jpg' + cacheBuster;
        if (data.analyzed_exists) {
            imageUrl = '/final_map_analyzed.jpg' + cacheBuster;
            isShowingAnalyzed = true;
            document.getElementById('btn-analyze-map').innerHTML = '<span class="icon">🔄</span> Analysis';
            document.getElementById('btn-toggle-map').style.display = 'inline-block';
            updateToggleBtnText();
            document.getElementById('analysis-results').style.display = 'block';
            document.getElementById('report-text').innerText = "Analysis Complete: 10x10 pixel grid mapping generated. The whiter the average pixel concentration, the deeper red the classification. The largest contiguous red zone has been automatically highlighted as the recommended excavation site.";
        }
        
        imageOverlay = L.imageOverlay(imageUrl, bounds).addTo(map);
        map.fitBounds(bounds);
        
    } catch (error) {
        console.error("Error loading map info:", error);
    }
}

async function runFullAnalysis() {
    const btn = document.getElementById('btn-analyze-map');
    const loader = document.getElementById('map-loader');
    
    btn.disabled = true;
    loader.style.display = 'block';
    
    try {
        const response = await fetch('/api/analyze_full_map', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        const data = await response.json();
        
        if (data.status === 'success') {
            // Update the image overlay URL (append timestamp to bust cache)
            const newUrl = data.url + '?t=' + new Date().getTime();
            imageOverlay.setUrl(newUrl);
            
            // Change button text to indicate re-analysis
            btn.innerHTML = '<span class="icon">🔄</span> Analysis';
            
            // Show toggle button
            document.getElementById('btn-toggle-map').style.display = 'inline-block';
            isShowingAnalyzed = true;
            updateToggleBtnText();
            
            // Show report section
            document.getElementById('analysis-results').style.display = 'block';
            document.getElementById('report-text').innerText = "Analysis Complete: 10x10 pixel grid mapping generated. The whiter the average pixel concentration, the deeper red the classification. The largest contiguous red zone has been automatically highlighted as the recommended excavation site.";
            
            // Populate patches list if available
            const patchesContainer = document.getElementById('patches-list-container');
            const patchesList = document.getElementById('patches-list');
            if (data.patches && data.patches.length > 0) {
                patchesList.innerHTML = '';
                data.patches.forEach(patch => {
                    const li = document.createElement('li');
                    li.style.marginBottom = '0.5rem';
                    li.innerHTML = `<strong style="color: #f87171;">Zone #${patch.id}:</strong> ${patch.area} m² at coordinates (X: ${patch.x}, Y: ${patch.y})`;
                    patchesList.appendChild(li);
                });
                patchesContainer.style.display = 'block';
            } else {
                patchesContainer.style.display = 'none';
            }
        } else {
            alert('Error: ' + data.message);
            btn.disabled = false;
        }
    } catch (error) {
        console.error("Analysis failed:", error);
        alert('Failed to execute analysis. See console for details.');
        btn.disabled = false;
    } finally {
        loader.style.display = 'none';
        btn.disabled = false;
    }
}

function toggleMapMode() {
    isShowingAnalyzed = !isShowingAnalyzed;
    const cacheBuster = '?t=' + new Date().getTime();
    const newUrl = isShowingAnalyzed ? '/final_map_analyzed.jpg' + cacheBuster : '/final_map.jpg' + cacheBuster;
    imageOverlay.setUrl(newUrl);
    updateToggleBtnText();
}

function updateToggleBtnText() {
    const textSpan = document.getElementById('toggle-text');
    if (textSpan) {
        textSpan.innerText = isShowingAnalyzed ? 'View Normal Map' : 'View Analyzed Map';
    }
}

// ==========================================
// CHIMNEY SURVEILLANCE LOGIC
// ==========================================
let selectedChimneyFile = null;

document.addEventListener('DOMContentLoaded', () => {
    loadChimneyImages();
});

async function loadChimneyImages() {
    try {
        const response = await fetch('/api/chimney_images');
        const images = await response.json();
        
        const gallery = document.getElementById('chimney-gallery');
        if (!gallery) return;
        
        gallery.innerHTML = '';
        
        if (images.length === 0) {
            gallery.innerHTML = '<p style="color: #94a3b8; text-align: center;">No images found in chemny folder</p>';
            return;
        }
        
        images.forEach(img => {
            const div = document.createElement('div');
            div.className = 'gallery-item';
            div.onclick = () => selectChimneyImage(img, div);
            
            div.innerHTML = `
                <img src="/chemny/${img}" alt="Thumbnail">
                <p>${img}</p>
            `;
            gallery.appendChild(div);
        });
        
    } catch (error) {
        console.error("Failed to load chimney images:", error);
    }
}

function selectChimneyImage(filename, element) {
    // Update selection styling
    document.querySelectorAll('#chimney-gallery .gallery-item').forEach(el => el.classList.remove('selected'));
    element.classList.add('selected');
    
    selectedChimneyFile = filename;
    
    // Update preview
    const previewContainer = document.getElementById('chimney-preview-container');
    const previewImg = document.getElementById('chimney-preview');
    const placeholder = previewContainer.querySelector('.placeholder');
    
    if (placeholder) placeholder.style.display = 'none';
    previewImg.src = `/chemny/${filename}`;
    previewImg.style.display = 'block';
    
    // Enable analyze button
    document.getElementById('btn-analyze-chimney').disabled = false;
}

async function runChimneyAnalysis() {
    if (!selectedChimneyFile) return;
    
    const btn = document.getElementById('btn-analyze-chimney');
    const loader = document.getElementById('chimney-loader');
    
    btn.disabled = true;
    loader.style.display = 'block';
    
    try {
        const response = await fetch('/api/analyze_chimney', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ filename: selectedChimneyFile })
        });
        
        const data = await response.json();
        
        if (data.status === 'success') {
            const previewImg = document.getElementById('chimney-preview');
            // Bust cache to show new image
            previewImg.src = data.analyzed_url + '?t=' + new Date().getTime();
        } else {
            alert('Analysis Error: ' + data.message);
        }
    } catch (error) {
        console.error("YOLO Analysis failed:", error);
        alert('Failed to execute YOLO analysis. Check console.');
    } finally {
        loader.style.display = 'none';
        btn.disabled = false;
    }
}
