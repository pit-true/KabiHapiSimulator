"""NX subprocess transport and offline frame inspection for the Japanese Wii setup."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import unicodedata
import cv2
import numpy as np

ROOT=Path(os.environ['LOCALAPPDATA'])/'XD-Eevee'
READER=ROOT/'reader'/'Reader.exe'
FRAME=ROOT/'frame.png'

def nx(op,**kw):
    print(json.dumps(dict(op=op,**kw)),flush=True)
    if sys.stdin.readline().strip()!='ok':raise RuntimeError('NXMCからの応答が途切れました')

def log(message):
    with (ROOT/'run.log').open('a',encoding='utf8') as f:
        print(time.strftime('%Y-%m-%d %H:%M:%S'),message,file=f)
    try:nx('log',message=time.strftime('%H:%M:%S ')+message)   # NXMC log tab has no clock of its own
    except (OSError,RuntimeError):pass  # NXMC gone: run.log already has the line

def press(key, wait=.65, duration=.10):
    nx('press',keys=key.split('+'),duration=duration,wait=wait)

def capture():
    nx('capture')
    return cv2.imdecode(np.fromfile(str(FRAME),np.uint8),cv2.IMREAD_COLOR)

def reader(mode,path=FRAME,lang=None):
    r=subprocess.run([str(READER),mode,str(path)]+([lang] if lang else []),capture_output=True,timeout=12,
                     creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode:raise ValueError('画像の読み取りに失敗しました: '+mode)
    return json.loads(r.stdout)

def normalized(text):
    return ''.join(unicodedata.normalize('NFKC',text).lower().split())

def ocr_lines(im,path=None):
    """OCR at 1x and 2x and merge. 2x reads small menu text (もういちど/やめる) that 1x misses,
    1x keeps short words (はい) that 2x sometimes drops. A 2x line is added only where no 1x
    line already sits, so yes/no arrow checks still see one line per word."""
    p1=path or FRAME
    if path is None:cv2.imencode('.png',im)[1].tofile(str(p1))
    lines=reader('text',p1)
    p2=ROOT/'frame2x.png'
    cv2.imencode('.png',cv2.resize(im,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC))[1].tofile(str(p2))
    try:extra=reader('text',p2)
    except (ValueError,subprocess.TimeoutExpired):extra=[]
    def overlap(a,b):
        w=min(a['right'],b['right'])-max(a['x'],b['x']);h=min(a['bottom'],b['bottom'])-max(a['y'],b['y'])
        return w>0 and h>0
    for l in extra:
        for k in ('x','y','right','bottom'):l[k]/=2
        if not any(overlap(l,o) for o in lines):lines.append(l)
    for l in lines:l['text']=normalized(l['text'])
    return lines

def state():
    im=capture()
    return im,ocr_lines(im,FRAME)

def hits(lines,*keywords):
    return [l for l in lines if any(normalized(k) in l['text'] for k in keywords)]

def record(im,name):
    dest=ROOT/'captures'
    dest.mkdir(exist_ok=True)
    p=dest/(time.strftime('%Y%m%d-%H%M%S')+'-'+name+'.png')
    cv2.imencode('.png',im)[1].tofile(str(p))
    return p

def arrow(im,line):
    h,w=im.shape[:2]
    height=max(15,line['bottom']-line['y'])
    x=int(line['x']); y=int((line['y']+line['bottom'])/2)
    roi=im[max(0,int(y-height*.64)):int(y+height*.64),max(0,int(x-height*2.1)):max(1,int(x+height*.96))]
    if not roi.size:return 0
    b,g,r=cv2.split(roi.astype(np.int16))
    return int(np.count_nonzero((r>115)&(r-g>50)&(r-b>40)))

def write_state(lines):
    return ' / '.join(l['text'] for l in lines)

def game_box(im):
    # Remove capture-card bars; each edge must have substantial signal on a full UI.
    m=(im.max(axis=2)>37)
    ys=np.flatnonzero(m.mean(axis=1)>.035)
    xs=np.flatnonzero(m.mean(axis=0)>.035)
    if len(xs)<300 or len(ys)<220:raise ValueError('ゲーム映像の範囲を特定できません')
    return im[ys[0]:ys[-1]+1,xs[0]:xs[-1]+1]

def glyph(mask):
    y,x=np.nonzero(mask)
    if len(y)<4:raise ValueError('数字が見つかりません')
    return cv2.resize(mask[y.min():y.max()+1,x.min():x.max()+1].astype('float32'),(22,32))

def name_colour(im):
    """Read the nickname after Lv10 on the black header of the status page."""
    box=cv2.resize(game_box(im),(660,447))
    b,g,r=cv2.split(box[66:108,135:230].astype('int16'))
    white=(np.minimum.reduce([b,g,r])>135)&(np.ptp(np.stack([b,g,r]),axis=0)<35)
    gold=(r>136)&(g>111)&(g>r*.64)&(g-b>20)&(b<g*.85)
    for name,mask in [('gold',gold),('white',white)]:
        # Text is broken into strokes. Frame borders are long unbroken stripes.
        rows=mask.sum(axis=1)
        rows[(rows>75)|(rows<3)]=0
        if rows.sum()>115 and np.count_nonzero(rows)>=7:
            return name
    raise ValueError('能力画面で、名前の文字色を判定できません')

def trainer_id(im):
    # Page 1 ID No. row. The template digits did not match the Wii capture; the en-US OCR
    # engine reads the padded crop reliably (the ja engine turns 2 into つ).
    box=game_box(im);h,w=box.shape[:2]
    roi=box[int(.43*h):int(.62*h),int(.60*w):int(.95*w)]
    big=cv2.copyMakeBorder(cv2.resize(roi,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC),
                           60,60,60,60,cv2.BORDER_CONSTANT)
    path=ROOT/'id-ocr.png'
    cv2.imencode('.png',big)[1].tofile(str(path))
    found=[]
    for l in reader('text',path,'en-US'):
        t=l['text'].replace(' ','').replace('O','0').replace('o','0')
        found+=re.findall(r'(?<!\d)\d{5}(?!\d)',t)
    if len(set(found))!=1 or int(found[0])>65535:
        raise ValueError('表IDを1つに読み取れません '+str(found))
    return int(found[0])
