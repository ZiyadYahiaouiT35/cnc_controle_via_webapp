import cv2
import numpy as np

def run_calibration(img1_path, img2_path, direction="horizontal"):
    print(f"\n--- {direction.upper()} CALIBRATION ---")
    print("Use ARROW KEYS (Up/Down/Left/Right) to align the images.")
    print("Hold SHIFT + Arrow Keys to move faster (10 pixels).")
    print("Press ENTER when they are perfectly aligned.")
    
    img1 = cv2.imread(img1_path)
    img2 = cv2.imread(img2_path)
    
    h, w = img1.shape[:2]
    
    # Initial guesses based on our earlier tests
    dx = w // 2 if direction == "horizontal" else 0
    dy = 0 if direction == "horizontal" else h // 2
    
    window_name = f"{direction.capitalize()} Alignment"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    
    while True:
        display = img1.copy()
        
        x1 = max(0, dx)
        y1 = max(0, dy)
        x2 = min(w, w + dx)
        y2 = min(h, h + dy)
        
        if x1 < x2 and y1 < y2:
            roi1 = display[y1:y2, x1:x2]
            
            src_x1 = max(0, -dx)
            src_y1 = max(0, -dy)
            src_x2 = src_x1 + (x2 - x1)
            src_y2 = src_y1 + (y2 - y1)
            
            roi2 = img2[src_y1:src_y2, src_x1:src_x2]
            
            blended = cv2.addWeighted(roi1, 0.5, roi2, 0.5, 0)
            display[y1:y2, x1:x2] = blended
            
        cv2.imshow(window_name, display)
        
        key = cv2.waitKeyEx(0)
        
        step = 10 if (key & 0x10000) else 1 # Shift key check is platform dependent, let's just use W/A/S/D for fast
        
        # Windows arrow keys
        if key in (2490368, ord('w')): dy -= 1      # Up
        elif key in (2621440, ord('s')): dy += 1    # Down
        elif key in (2424832, ord('a')): dx -= 1    # Left
        elif key in (2555904, ord('d')): dx += 1    # Right
        elif key == ord('W'): dy -= 10
        elif key == ord('S'): dy += 10
        elif key == ord('A'): dx -= 10
        elif key == ord('D'): dx += 10
        elif key == 13: # Enter
            break
            
    cv2.destroyWindow(window_name)
    
    overlap_x = w - dx
    overlap_y = h - dy
    
    return overlap_x, overlap_y

if __name__ == "__main__":
    print("Welcome to the Map Alignment Helper!")
    print("Align the images visually until the blurry/double-vision effect goes away.")
    
    ox, oy_horiz = run_calibration("picturs_of_the_map/sector_0_14.jpg", "picturs_of_the_map/sector_0_13.jpg", "horizontal")
    ox_vert, oy = run_calibration("picturs_of_the_map/sector_0_14.jpg", "picturs_of_the_map/sector_1_0.jpg", "vertical")
    
    print("\n==============================================")
    print("CALIBRATION COMPLETE!")
    print(f"Set OVERLAP_X = {ox} in stitcher.py")
    print(f"Set OVERLAP_Y = {oy} in stitcher.py")
    print("==============================================\n")
