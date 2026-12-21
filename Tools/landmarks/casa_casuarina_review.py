"""Make local review contact sheets from completed Blender renders (Pillow)."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Saved/Landmarks/casa_casuarina'
FONT='/System/Library/Fonts/Supplemental/Arial.ttf'
def font(n):return ImageFont.truetype(FONT,n)
def fit(path,size):return ImageOps.contain(Image.open(path).convert('RGB'),size,Image.Resampling.LANCZOS)

def comparison():
    im=Image.new('RGB',(3200,1325),(24,29,34));d=ImageDraw.Draw(im)
    for x,path,label in [(0,OUT/'references/published_2025_12_03.jpg','REFERENCE  |  article published 3 Dec 2025'),(1600,OUT/'match.png','BLENDER  |  approximate photo-match')]:
        pic=fit(path,(1600,1200));im.paste(pic,(x+(1600-pic.width)//2,64+(1200-pic.height)//2))
        d.text((x+28,18),label,font=font(25),fill=(240,239,227))
    d.text((28,1284),'Reference: L\'Est Republicain; capture date unverified. Local comparison only. Model details and fit limits: REVIEW.md.',font=font(22),fill=(186,193,194))
    im.save(OUT/'match_comparison.jpg',quality=95)

def sheet():
    im=Image.new('RGB',(2600,1980),(24,29,34));d=ImageDraw.Draw(im)
    d.text((38,27),'CASA CASUARINA  /  BLENDER REVIEW',font=font(38),fill=(242,238,222))
    d.text((38,83),'1116 Ocean Drive   |   day, night, street and photo-match   |   estimated detail documented in REVIEW.md',font=font(24),fill=(182,194,196))
    panels=[('day.png','DAY'),('night.png','NIGHT — 2023 PHOTO LIGHTING RECONSTRUCTION'),('street.png','ALONG OCEAN DRIVE'),('match.png','PHOTO-MATCH — APPROXIMATE CAMERA FIT')]
    for i,(name,label) in enumerate(panels):
        x=(i%2)*1300;y=140+(i//2)*895
        d.text((x+25,y+15),label,font=font(22),fill=(239,236,218))
        pic=fit(OUT/name,(1300,830));im.paste(pic,(x+(1300-pic.width)//2,y+55+(830-pic.height)//2))
    d.text((38,1940),'Editable .blend with packed surface maps. Unreal import awaits approval. Reference photographs are not model textures.',font=font(22),fill=(182,194,196))
    im.save(OUT/'review_sheet.jpg',quality=95)

if __name__=='__main__':
    comparison();sheet()
    stats={}
    for name in ['day.png','night.png','street.png','street_night.png','match.png','detail.png','match_comparison.jpg','review_sheet.jpg']:
        p=OUT/name
        with Image.open(p) as im:im.verify()
        with Image.open(p) as im:stats[name]={'size':list(im.size),'bytes':p.stat().st_size}
    (OUT/'render_validation.json').write_text(json.dumps(stats,indent=2));print(json.dumps(stats,indent=2))
