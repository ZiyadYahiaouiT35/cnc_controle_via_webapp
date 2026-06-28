import cv2
import os
import glob
import re
import numpy as np

# ======================================================================
# CONFIGURATION
# Run `python align_helper.py` to find your exact overlap values!
# Put the numbers it gives you down below:
# ======================================================================
OVERLAP_X = 1628  # Replace with the X overlap from align_helper
OVERLAP_Y = 1080  # Replace with the Y overlap from align_helper
# ======================================================================

def hconcat_blend(img_list, overlap):
    if not img_list: return None
    h, w = img_list[0].shape[:2]
    
    if overlap <= 0:
        return cv2.hconcat(img_list)
        
    final_w = w + (w - overlap) * (len(img_list) - 1)
    result = np.zeros((h, final_w, 3), dtype=np.uint8)
    
    result[:, :w] = img_list[0]
    current_x = w - overlap
    
    for i in range(1, len(img_list)):
        img = img_list[i]
        
        alpha = np.linspace(1, 0, overlap).reshape(1, overlap, 1)
        
        left_part = result[:, current_x : current_x + overlap]
        right_part = img[:, :overlap]
        
        blended = left_part * alpha + right_part * (1 - alpha)
        
        result[:, current_x : current_x + overlap] = blended.astype(np.uint8)
        result[:, current_x + overlap : current_x + w] = img[:, overlap:]
        
        current_x += (w - overlap)
        
    return result

def vconcat_blend(img_list, overlap):
    if not img_list: return None
    h, w = img_list[0].shape[:2]
    
    if overlap <= 0:
        return cv2.vconcat(img_list)
        
    final_h = h + (h - overlap) * (len(img_list) - 1)
    result = np.zeros((final_h, w, 3), dtype=np.uint8)
    
    result[:h, :] = img_list[0]
    current_y = h - overlap
    
    for i in range(1, len(img_list)):
        img = img_list[i]
        
        alpha = np.linspace(1, 0, overlap).reshape(overlap, 1, 1)
        
        top_part = result[current_y : current_y + overlap, :]
        bottom_part = img[:overlap, :]
        
        blended = top_part * alpha + bottom_part * (1 - alpha)
        
        result[current_y : current_y + overlap, :] = blended.astype(np.uint8)
        result[current_y + overlap : current_y + h, :] = img[overlap:, :]
        
        current_y += (h - overlap)
        
    return result


def stitch_images(image_directory, output_filename="final_map.jpg"):
    print(f"Loading images from '{image_directory}'...")
    
    all_files = glob.glob(os.path.join(image_directory, "*"))
    image_paths = [f for f in all_files if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
    
    if not image_paths:
        print("ERROR: No images found.")
        return

    # Parse coordinates from filename
    grid_dict = {}
    max_r, max_c = -1, -1
    for path in image_paths:
        basename = os.path.basename(path)
        match = re.match(r'sector_(\d+)_(\d+)', basename)
        if match:
            r, c = int(match.group(1)), int(match.group(2))
            grid_dict[(r, c)] = path
            max_r = max(max_r, r)
            max_c = max(max_c, c)
            
    if max_r == -1 or max_c == -1:
        print("ERROR: Images must be named like 'sector_0_0.jpg'. Could not find matching files.")
        return
        
    print(f"Detected a grid of {max_r+1} rows by {max_c+1} columns.")
    
    # Build the 2D grid matrix accounting for the snake pattern
    grid = []
    for r in range(max_r + 1):
        row_imgs = []
        for c in range(max_c + 1):
            if (r, c) in grid_dict:
                img = cv2.imread(grid_dict[(r, c)])
                row_imgs.append(img)
            else:
                row_imgs.append(None)
                
        # Snake pattern adjustment
        # Even rows move left (-X), so picture 0 is on the far right.
        if r % 2 == 0:
            row_imgs.reverse()
            
        grid.append(row_imgs)
        
    target_shape = None
    for r in grid:
        for img in r:
            if img is not None:
                target_shape = img.shape
                break
        if target_shape is not None:
            break
            
    if target_shape is None:
        print("ERROR: No valid images to stitch.")
        return
        
    print(f"Applying Gradual Gradient Blend using OVERLAP_X={OVERLAP_X} and OVERLAP_Y={OVERLAP_Y}...")
    print("This will create a smooth illusion across the seams.")
    
    final_rows = []
    
    for r in range(len(grid)):
        row_list = []
        for c in range(len(grid[r])):
            img = grid[r][c]
            if img is None:
                img = np.zeros(target_shape, dtype=np.uint8)
            row_list.append(img)
            
        row_stitched = hconcat_blend(row_list, OVERLAP_X)
        final_rows.append(row_stitched)
        
    final_image = vconcat_blend(final_rows, OVERLAP_Y)
    
    # Crop the outer extremities (300 pixels) from the final picture,
    # plus an extra 10 pixels from the top edge
    crop_pixels = 300
    top_extra = 10
    h_final, w_final = final_image.shape[:2]
    if h_final > crop_pixels * 2 + top_extra and w_final > crop_pixels * 2:
        final_image = final_image[crop_pixels + top_extra : h_final - crop_pixels, crop_pixels : w_final - crop_pixels]
        print(f"Cropped {crop_pixels} pixels from the extremities (plus {top_extra} extra from top). Final map size: {final_image.shape[1]}x{final_image.shape[0]}")
        
    cv2.imwrite(output_filename, final_image)
    print(f"\nSUCCESS! High-resolution continuous map saved as: {output_filename}")
    
    cv2.namedWindow("Final Stitched Map", cv2.WINDOW_NORMAL)
    cv2.imshow("Final Stitched Map", final_image)
    cv2.waitKey(0)
    cv2.destroyAllWindows()

if __name__ == "__main__":
    IMAGE_DIR = "picturs_of_the_map" 
    stitch_images(IMAGE_DIR)
