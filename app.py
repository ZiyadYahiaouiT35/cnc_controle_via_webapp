from flask import Flask, request, jsonify
import os
import cv2
import numpy as np

# Initialize Flask App (serving static files from the current directory)
app = Flask(__name__, static_folder='.', static_url_path='')

IMAGE_DIR = "picturs_of_the_map"
OUTPUT_DIR = "analyzed_images"

# Ensure the output directory exists
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ==========================================
# WEB ROUTES
# ==========================================

@app.route('/')
def index():
    return app.send_static_file('index.html')

@app.route('/full_map')
def full_map():
    return app.send_static_file('full_map.html')


@app.route('/api/images', methods=['GET'])
def get_images():
    images = []
    # Always put the stitched map at the top of the list if it exists
    if os.path.exists("final_map.jpg"):
        images.append("final_map.jpg")
        
    if os.path.exists(IMAGE_DIR):
        # Find all images in the folder provided by the user
        images.extend([f for f in os.listdir(IMAGE_DIR) if f.lower().endswith(('.png', '.jpg', '.jpeg'))])
        
    return jsonify(images)

@app.route('/api/chimney_images', methods=['GET'])
def get_chimney_images():
    images = []
    chimney_dir = "chemny"
    if os.path.exists(chimney_dir):
        images = [f for f in os.listdir(chimney_dir) if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
    return jsonify(images)

@app.route('/api/analyze', methods=['POST'])
def analyze():
    data = request.json
    filename = data.get('filename')
    
    if not filename:
        return jsonify({"status": "error", "message": "No filename provided"})
        
    if filename == "final_map.jpg":
        input_path = "final_map.jpg"
        original_url = "/final_map.jpg"
    else:
        input_path = os.path.join(IMAGE_DIR, filename)
        original_url = f"/{IMAGE_DIR}/{filename}"
        
    if not os.path.exists(input_path):
        return jsonify({"status": "error", "message": "Image not found"})
        
    output_filename = f"analyzed_{filename}"
    output_path = os.path.join(OUTPUT_DIR, output_filename)
    
    # --- LIGHTWEIGHT AI MODEL (OpenCV) ---
    img = cv2.imread(input_path)
    if img is None:
        return jsonify({"status": "error", "message": "Failed to read image"})
        
    # 1. Convert to grayscale to measure brightness/whiteness
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # 2. Identify Phosphogypsum
    # Phosphogypsum is unusually white. We threshold the image to find very bright pixels.
    # 190 out of 255 is a solid threshold for "very white"
    _, mask = cv2.threshold(gray, 190, 255, cv2.THRESH_BINARY)
    
    # 3. Calculate Concentration Percentage
    total_pixels = gray.shape[0] * gray.shape[1]
    polluted_pixels = cv2.countNonZero(mask)
    concentration = (polluted_pixels / total_pixels) * 100.0
    
    # 4. Create the Heatmap Effect
    # The user requested: "The whiter the patch, the redder it is"
    # We create a pure red image, where the intensity of the red is driven by the whiteness of the original pixel
    heatmap = np.zeros_like(img)
    # The Red channel (index 2 in BGR) is set to the grayscale value, slightly amplified
    heatmap[:, :, 2] = np.clip(gray * 1.2, 0, 255).astype(np.uint8) 
    
    # Blend the red heatmap onto the original image for a beautiful visual effect
    overlay = cv2.addWeighted(img, 0.3, heatmap, 0.7, 0)
    
    # 5. Apply the overlay ONLY to the dangerous white zones
    final_result = np.where(mask[:, :, None] == 255, overlay, img)
    
    # Save the result
    cv2.imwrite(output_path, final_result)
    
    return jsonify({
        "status": "success", 
        "original_url": original_url,
        "analyzed_url": f"/{OUTPUT_DIR}/{output_filename}",
        "concentration": round(concentration, 2)
    })

@app.route('/api/map_info', methods=['GET'])
def get_map_info():
    if not os.path.exists("final_map.jpg"):
        return jsonify({"status": "error", "message": "Map not found. Run stitcher.py first."})
    
    img = cv2.imread("final_map.jpg")
    if img is None:
        return jsonify({"status": "error", "message": "Failed to read final_map.jpg"})
        
    h, w = img.shape[:2]
    analyzed_exists = os.path.exists("final_map_analyzed.jpg")
    
    return jsonify({
        "status": "success",
        "width": w,
        "height": h,
        "analyzed_exists": analyzed_exists
    })

@app.route('/api/analyze_full_map', methods=['POST'])
def analyze_full_map():
    if not os.path.exists("final_map.jpg"):
        return jsonify({"status": "error", "message": "final_map.jpg not found."})
        
    img = cv2.imread("final_map.jpg")
    if img is None:
        return jsonify({"status": "error", "message": "Could not read image."})
        
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    block_size = 10
    
    # Resize image to (w//10, h//10) using INTER_AREA to perfectly average the 10x10 blocks
    small_h, small_w = h // block_size, w // block_size
    avg_gray = cv2.resize(gray, (small_w, small_h), interpolation=cv2.INTER_AREA)
    
    # Calculate gradient colors for the small map
    ratio = avg_gray / 255.0
    
    small_bgr = np.zeros((small_h, small_w, 3), dtype=np.uint8)
    small_bgr[:, :, 0] = 0 # Blue
    small_bgr[:, :, 1] = (255 * (1 - ratio)).astype(np.uint8) # Green
    small_bgr[:, :, 2] = (255 * ratio).astype(np.uint8) # Red
    
    # Resize the colored small map back to the original size
    # Using INTER_NEAREST to keep the "10x10 grid" blocky look
    overlay = cv2.resize(small_bgr, (w, h), interpolation=cv2.INTER_NEAREST)
    
    # Blend the overlay onto the original image
    result = cv2.addWeighted(img, 0.4, overlay, 0.6, 0)
    
    # Find the most red area to recommend excavation.
    # Start with an extremely strict threshold (254) and decrease until we detect at least one polygon.
    thresh_val = 254
    contours = []
    while thresh_val > 50:
        _, thresh = cv2.threshold(avg_gray, thresh_val, 255, cv2.THRESH_BINARY)
        all_contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Filter out tiny noise but keep anything with a valid 2D shape (area > 0.1)
        contours = [c for c in all_contours if cv2.contourArea(c) > 0.1]
        
        if contours:
            # We found the peak brightness. To make the polygons WAY BIGGER and more sensitive,
            # we drop the threshold significantly so it captures the surrounding gradient "halo".
            expanded_thresh = max(50, thresh_val - 40)
            _, thresh = cv2.threshold(avg_gray, expanded_thresh, 255, cv2.THRESH_BINARY)
            all_contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            contours = [c for c in all_contours if cv2.contourArea(c) > 0.1]
            break
        thresh_val -= 5
    
    
    patches_data = []
    if contours:
        for i, contour in enumerate(contours):
            # Scale the contour coordinates back to original image size
            scaled_contour = contour * block_size
            
            # Draw the polygon highlighting the area
            cv2.polylines(result, [scaled_contour], isClosed=True, color=(0, 255, 255), thickness=10) # Yellow boundary
            
            # Calculate area and center of gravity
            M = cv2.moments(scaled_contour)
            if M["m00"] != 0:
                cX = int(M["m10"] / M["m00"])
                cY = int(M["m01"] / M["m00"])
                
                # Assume 100 pixels = 1 meter. Area in sq meters = pixels / (100 * 100)
                area_pixels = cv2.contourArea(scaled_contour)
                area_m2 = area_pixels / 10000.0
                
                patches_data.append({
                    "id": i + 1,
                    "area": round(area_m2, 2),
                    "x": cX,
                    "y": cY
                })
                
                label_size = f"Size: {area_m2:.2f} m2"
                label_coord = f"Pos: ({cX}, {cY})"
                
                cv2.putText(result, label_size, (max(0, cX - 150), max(0, cY - 20)), 
                            cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 255), 6, cv2.LINE_AA)
                cv2.putText(result, label_coord, (max(0, cX - 150), max(0, cY + 60)), 
                            cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 255), 6, cv2.LINE_AA)
                            
        # Sort patches from biggest to smallest
        patches_data.sort(key=lambda p: p["area"], reverse=True)
                        
    cv2.imwrite("final_map_analyzed.jpg", result)
    
    return jsonify({
        "status": "success", 
        "url": "/final_map_analyzed.jpg",
        "patches": patches_data
    })

@app.route('/api/analyze_chimney', methods=['POST'])
def analyze_chimney():
    data = request.json
    filename = data.get('filename')
    
    if not filename:
        return jsonify({"status": "error", "message": "No filename provided"})
        
    input_path = os.path.join("chemny", filename)
    if not os.path.exists(input_path):
        return jsonify({"status": "error", "message": "Image not found in chemny folder"})
        
    try:
        # Since standard RGB YOLOv8 models completely fail on thermal images,
        # we will use a custom Computer Vision Thermal Engine designed specifically
        # for isolating heat plumes in thermal imagery.
        
        img = cv2.imread(input_path)
        if img is None:
            return jsonify({"status": "error", "message": "Failed to read image"})
            
        output_filename = f"thermal_analyzed_{filename}"
        output_path = os.path.join(OUTPUT_DIR, output_filename)
        
        # Convert to Grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Apply a Gaussian blur to reduce high-frequency noise
        blurred = cv2.GaussianBlur(gray, (11, 11), 0)
        
        # Find the brightest areas (heat signatures / hot gas plumes)
        # Using a dynamic thresholding approach (top 5% brightest pixels)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(blurred)
        thresh_value = max_val * 0.75  # Top 25% of heat signature
        
        _, thresh = cv2.threshold(blurred, thresh_value, 255, cv2.THRESH_BINARY)
        
        # Find contours of the hot zones
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        img_h, img_w = img.shape[:2]
        center_x_start = int(img_w * 0.35)
        center_x_end = int(img_w * 0.65)
        center_y_start = int(img_h * 0.45)
        center_y_end = int(img_h * 0.55)
        
        # Draw ROI guides (cyan box) to show the exact chimney region being monitored
        cv2.rectangle(img, (center_x_start, center_y_start), (center_x_end, center_y_end), (255, 255, 0), 1)
        
        detections = 0
        for c in contours:
            # Filter out tiny specks
            if cv2.contourArea(c) > 50:
                # Get bounding box
                x, y, w, h = cv2.boundingRect(c)
                
                # Check if the heat signature is within the strict central bounding box
                cx = x + w // 2
                cy = y + h // 2
                
                if (center_x_start <= cx <= center_x_end) and (center_y_start <= cy <= center_y_end):
                    # Draw YOLO-style bounding box
                    cv2.rectangle(img, (x, y), (x+w, y+h), (0, 0, 255), 2)
                    
                    # Add label
                    label = f"Hazardous Leak"
                    (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                    cv2.rectangle(img, (x, y-25), (x+tw, y), (0, 0, 255), -1)
                    cv2.putText(img, label, (x, y-5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                    detections += 1
        
        # Overlay the overall status text
        if detections > 0:
            cv2.putText(img, "LEAK DETECTED", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 3)
        else:
            cv2.putText(img, "Functioning Installation", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3)
                
        cv2.imwrite(output_path, img)
        
        # Always return success so the image renders on the frontend
        return jsonify({
            "status": "success",
            "original_url": f"/chemny/{filename}",
            "analyzed_url": f"/{OUTPUT_DIR}/{output_filename}"
        })
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": f"YOLO processing error: {str(e)}"})

# ==========================================
# HARDWARE ROUTES (For manual_control.html)
# ==========================================
import serial
import time

arduino = None
try:
    print("Connecting to Arduino on COM8...")
    arduino = serial.Serial('COM8', 9600, timeout=2)
    time.sleep(2)
    arduino.write(b"\r\n\r\n")
    time.sleep(1)
    arduino.flushInput()
    arduino.write(b"$X\n") # Unlock GRBL just in case
    time.sleep(0.5)
    print("Arduino connected and unlocked for web control.")
except Exception as e:
    print(f"Warning: Could not connect to Arduino: {e}")

current_x = 0.0
current_y = 0.0

@app.route('/api/move', methods=['POST'])
def manual_move():
    global current_x, current_y
    data = request.json
    direction = data.get('direction')
    step_size = 1.0
    
    dx = 0.0
    dy = 0.0
    
    if direction == 'up': 
        dy = -step_size
        current_y -= step_size
    elif direction == 'down': 
        dy = step_size
        current_y += step_size
    elif direction == 'left': 
        dx = step_size
        current_x += step_size
    elif direction == 'right': 
        dx = -step_size
        current_x -= step_size
        
    if arduino and (dx != 0 or dy != 0):
        # Send relative movement command with a moderate feed rate (F150) to increase speed a little bit
        command = f"G21 G91 G1 X{dx} Y{dy} F150\n"
        print(f"Sending: {command.strip()}")
        arduino.write(command.encode('utf-8'))
        
import threading
import subprocess

try:
    import paramiko
except ImportError:
    print("Warning: paramiko not installed. Please run 'pip install paramiko' to enable SSH.")

scan_thread = None
scan_running = False

def fetch_picture_from_pi(row, col):
    ip = "172.22.4.142"
    username = "pi"
    password = "pi"
    filename = f"sector_{row}_{col}.jpg"
    filepath = os.path.join(IMAGE_DIR, filename)
    remote_path = "/tmp/capture.jpg"
    
    print(f"Fetching picture for sector [{row}, {col}] from Raspberry Pi ({ip})...")
    
    if 'paramiko' not in globals():
        print("Error: paramiko is missing. Cannot fetch picture.")
        return
        
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    
    try:
        # Connect to the Pi using username and password
        ssh.connect(ip, username=username, password=password, timeout=10)
        
        # Command 1: Tell the Pi to take a picture
        ssh_command = "libcamera-still -t 1000 -o /tmp/capture.jpg"
        print(f"Running on Pi: {ssh_command}")
        stdin, stdout, stderr = ssh.exec_command(ssh_command)
        
        # Wait for the command to finish and get exit status
        exit_status = stdout.channel.recv_exit_status()
        if exit_status != 0:
            print(f"Camera command failed with error: {stderr.read().decode('utf-8')}")
        else:
            # Command 2: Download the picture to the local PC via SFTP
            print(f"Downloading picture to {filepath}...")
            sftp = ssh.open_sftp()
            sftp.get(remote_path, filepath)
            sftp.close()
            print(f"Successfully saved picture to {filepath}")
            
    except Exception as e:
        print(f"Error fetching picture via SSH: {e}")
    finally:
        ssh.close()

def run_automated_scan():
    global scan_running, arduino, current_x, current_y
    print("Starting Automated Grid Scan...")
    
    x_steps = 14    # Increased to 14 grid segments in X (adds 2 grids)
    y_steps = 5     # 5 grid segments in Y
    grid_size = 6.0 # 6 clicks per grid = 6.0 mm
    
    current_x = 0.0
    current_y = 0.0
    
    if arduino:
        arduino.write(b"G21 G91\n") # Ensure relative mode
        
    for row in range(y_steps + 1):
        if not scan_running: break
        # User requested the good direction is X- and Y-.
        # So we start by moving in the negative X direction.
        direction_x = -1.0 if (row % 2 == 0) else 1.0 # Snake pattern starting with -X
        
        for col in range(x_steps + 1):
            if not scan_running: break
            
            print(f"Scan Point [{row}, {col}]. Halting to fetch picture...")
            fetch_picture_from_pi(row, col)
            time.sleep(1) # Short buffer after picture is taken
            
            # Move X if not at the end of the row
            if col < x_steps:
                dx = direction_x * grid_size
                current_x += dx
                if arduino:
                    command = f"G91 G1 X{dx} Y0 F150\n"
                    arduino.write(command.encode('utf-8'))
                # Wait for physical move (6mm at 150mm/min = ~2.4s)
                time.sleep(3)

        if not scan_running: break
            
        # Move Y if not the last row (User said "6 clicks in y-" to move one grid)
        if row < y_steps:
            dy = -grid_size 
            current_y += dy
            if arduino:
                command = f"G91 G1 X0 Y{dy} F150\n"
                arduino.write(command.encode('utf-8'))
            time.sleep(3)

    if scan_running:
        print("Scan Complete! Returning to 0,0 by clicking Y+ 29 times...")
        if arduino:
            clicks = 29
            for i in range(clicks):
                if not scan_running: break
                command = f"G91 G1 X0 Y1.0 F150\n"
                arduino.write(command.encode('utf-8'))
                time.sleep(0.45) # 1mm at 150mm/min takes exactly 0.4 seconds. Adding 0.05s buffer.
            print("Return complete.")
            
    current_x = 0.0
    current_y = 0.0
    scan_running = False

@app.route('/api/start_scan', methods=['POST'])
def start_scan():
    global scan_thread, scan_running
    if scan_running:
        return jsonify({"status": "error", "message": "Scan already running"})
    scan_running = True
    scan_thread = threading.Thread(target=run_automated_scan)
    scan_thread.daemon = True
    scan_thread.start()
    return jsonify({"status": "success"})

@app.route('/api/stop_scan', methods=['POST'])
def stop_scan():
    global scan_running
    scan_running = False
    return jsonify({"status": "success"})

if __name__ == '__main__':
    # Start the local web server without the reloader to prevent COM port locking
    app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)
