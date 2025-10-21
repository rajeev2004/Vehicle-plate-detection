
import argparse, os, cv2, datetime
from plate_detection import detect_plate_contour, crop_plate
try:
    from yolo_detector import YOLODetector
    _HAS_YOLO = True
except Exception:
    _HAS_YOLO = False

from ocr_recognition import OCRReader
from database import init_db, insert_plate

def run_single_image(image_path, ocr_backend='easyocr', detector='contour', weights=None):
    image = cv2.imread(image_path)
    if image is None:
        print('Failed to read', image_path)
        return
    box = None
    if detector == 'yolo':
        if not _HAS_YOLO:
            print('YOLO detector not available (install ultralytics and ensure src/yolo_detector.py is present). Falling back to contour.')
            box = detect_plate_contour(image)
        else:
            if weights is None:
                print('YOLO weights not provided. Falling back to contour detector.')
                box = detect_plate_contour(image)
            else:
                yd = YOLODetector(weights_path=weights)
                dets = yd.detect(image)
                if dets:
                    # choose highest confidence box
                    best = max(dets, key=lambda d: d['conf'])
                    x1,y1,x2,y2 = best['xyxy']
                    box = (x1, y1, x2-x1, y2-y1)
                else:
                    box = None
    else:
        box = detect_plate_contour(image)

    if box is None:
        print('No plate found for', image_path)
        return
    plate_img = crop_plate(image, box)
    # Initialize OCR reader
    if ocr_backend == 'cnn':
        reader = OCRReader(backend='cnn', cnn_model_path=cnn_model)
        # attempt segmentation and cnn-based recognition
        try:
            from character_segmentation import segment_characters
            segments = segment_characters(plate_img)
        except Exception:
            segments = None
        text = reader.read_plate(plate_img, segments=segments)
    else:
        reader = OCRReader(backend=ocr_backend)
        text = reader.read_plate(plate_img)
    print('Detected:', text)
    # Save result image
    os.makedirs('results/detected_images', exist_ok=True)
    out_path = os.path.join('results/detected_images', os.path.basename(image_path))
    cv2.imwrite(out_path, plate_img)
    # Save to DB
    init_db()
    insert_plate(text, datetime.datetime.now().isoformat(), speed=None, image_path=out_path)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True, help='Path to input image')
    parser.add_argument('--ocr', default='easyocr', help='OCR backend: easyocr or tesseract')
    parser.add_argument('--detector', default='contour', help='Detection method: contour or yolo')
    parser.add_argument('--weights', default=None, help='Path to YOLO weights file')
    parser.add_argument('--cnn-model', default=None, help='Path to CNN model for character recognition')
    args = parser.parse_args()
    
    # Set global cnn_model variable for the cnn ocr option
    global cnn_model
    cnn_model = args.cnn_model
    
    run_single_image(args.input, args.ocr, args.detector, args.weights)
