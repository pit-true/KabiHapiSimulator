"""Read trainer ID, with an image-checked fallback for the all-zero XD ID."""
import cv2

from eevee_io import ROOT, game_box, trainer_id as ocr_trainer_id


def trainer_id(image):
    try:
        return ocr_trainer_id(image)
    except ValueError as original:
        template = cv2.imread(str(ROOT / 'refs' / 'grass-id-00000.png'), cv2.IMREAD_GRAYSCALE)
        if template is None or template.shape != (45, 200):
            raise original
        normalized = cv2.resize(game_box(image), (1280, 720))
        roi = cv2.cvtColor(normalized[340:385, 860:1060], cv2.COLOR_BGR2GRAY)
        score = float(cv2.matchTemplate(roi, template, cv2.TM_CCOEFF_NORMED)[0, 0])
        if score < 0.995:
            raise ValueError(f'表IDを読み取れず、00000画像の一致度も不足: {score:.5f}') from original
        return 0
