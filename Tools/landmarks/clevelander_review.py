"""Assemble the local Blender review and attributed photo comparison.

Uses already-downloaded references only; never fetches anything.
Run with Tools/roads/.venv/bin/python -I Tools/landmarks/clevelander_review.py.
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import clevelander as C

FONT=Path('/System/Library/Fonts/Supplemental/Arial.ttf')
def font(size):return ImageFont.truetype(str(FONT),size)

def comparison():
    w=2400;cell=1200;h=1060
    out=Image.new('RGB',(w,h),'#111921');d=ImageDraw.Draw(out)
    d.text((34,22),'CLEVELANDER  /  PHOTO COMPARISON',font=font(32),fill='white')
    d.text((34,72),'Architecture reference · 24 November 2021',font=font(24),fill='#d0d7dc')
    d.text((cell+34,72),'Blender review · contemporary finish / estimated camera',font=font(24),fill='#d0d7dc')
    for x,path in [(0,C.REFERENCE_DIR/'Miami_Beach_-_Clevelander_Hotel.jpg'),(cell,C.OUTPUT_DIR/'match.png')]:
        im=Image.open(path).convert('RGB');im=ImageOps.contain(im,(cell,836),Image.Resampling.LANCZOS)
        out.paste(im,(x+(cell-im.width)//2,116+(836-im.height)//2))
    d.text((34,966),'Reference: P. Hughes · CC BY-SA 4.0 · resized. Comparison image: CC BY-SA 4.0.',font=font(22),fill='#d0d7dc')
    d.text((34,998),'commons.wikimedia.org/wiki/File:Miami_Beach_-_Clevelander_Hotel.jpg   |   creativecommons.org/licenses/by-sa/4.0/',font=font(20),fill='#aebdc8')
    d.text((34,1029),'Approximate geometric match; furniture, entrance, palms and lighting differ. Dimensions are not surveyed.',font=font(20),fill='#aebdc8')
    out.save(C.OUTPUT_DIR/'photo_match_comparison.png')

def grid():
    cw,ch=1200,800;header=64;foot=78
    out=Image.new('RGB',(2*cw,2*(ch+header)+foot),'#111921');d=ImageDraw.Draw(out)
    for i,(name,title) in enumerate([('day','DAY'),('night','NIGHT'),('night_street','ALONG OCEAN DRIVE'),('match','PHOTO-MATCH CAMERA · APPROXIMATE')]):
        x=(i%2)*cw;y=(i//2)*(ch+header)
        d.text((x+25,y+20),title,font=font(25),fill='white')
        im=Image.open(C.OUTPUT_DIR/(name+'.png')).convert('RGB')
        im=ImageOps.contain(im,(cw,ch),Image.Resampling.LANCZOS)
        out.paste(im,(x+(cw-im.width)//2,y+header+(ch-im.height)//2))
    d.text((25,2*(ch+header)+20),'CLEVELANDER · BLENDER REVIEW  |  Estimated dimensions documented  |  Unreal import awaits approval',font=font(25),fill='#d0d7dc')
    out.save(C.OUTPUT_DIR/'review_grid.png')

if __name__=='__main__':
    comparison();grid()
    print(C.OUTPUT_DIR/'photo_match_comparison.png')
    print(C.OUTPUT_DIR/'review_grid.png')
