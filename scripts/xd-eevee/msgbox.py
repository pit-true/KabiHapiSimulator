import cv2, numpy as np
def has_message(f):
    """XD field message box (1280x720): a grey frame band (x~150-172) beside a near-black panel (x~186-206)
    all the way down y~480-610. Compare the two bands row by row."""
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.int16)
    band = g[480:610, 150:172].mean(1)
    inner = g[480:610, 186:206].mean(1)
    rows = ((band - inner) > 20) & (inner < 40)
    return rows.mean() > 0.85
