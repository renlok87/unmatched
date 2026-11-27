"""Paint the two authored Concept Paste surrounds at the ENV-MAPS rect-B proportions.

The plate excludes the board, the Tripo props, and their lights. Those are live UE objects.
"""
from math import exp
from random import Random

from PIL import Image, ImageDraw, ImageFilter

# Output is twice the size of the protected 1920x1080 frame plus its 20% bleed.
SIZE = (5376, 3024)


def manor(draw, rng, w, h):
    wall, wainscot = int(h*.278), int(h*.215)
    colors = ("#292536", "#382939", "#392838", "#2F2938", "#352D40")
    draw.rectangle((0, 0, w, wall), fill="#322632")
    for i, x in enumerate(range(-120, w, 200)):
        draw.rectangle((x+8, 10, x+184, wainscot), fill=colors[i % len(colors)], outline="#221C28", width=5)
        draw.rectangle((x+17, 12, x+175, wainscot-8), outline="#564052", width=2)
        draw.line((x+195, 0, x+195, wall), fill="#211B26", width=9)
        draw.line((x+190, 0, x+190, wall), fill="#694950", width=3)
        for y in range(18, wainscot-6, 24):
            for z in range(x+23 + (y//24 % 2)*9, x+170, 18):
                draw.polygon([(z,y-3),(z+3,y),(z,y+4),(z-3,y)], fill="#58404E")
    for x in (328, 674, 1020):
        high, low, width = 27, wainscot-12, 45
        frame = [(x-width-4,low),(x-width-4,high+42),(x,high),
                 (x+width+4,high+42),(x+width+4,low)]
        draw.polygon(frame, fill="#211B24", outline="#786071", width=5)
        for n in range(4):
            lift = 48 + 7*n
            x0 = x-width+4+20*n
            draw.polygon([(x0,low-7),(x0,high+43),(x,high+10),(x0+15,high+47),(x0+15,low-7)],
                         fill=(lift-12,lift,lift+28))
        draw.line((x-width, low-52, x+width,low-52), fill="#232331", width=5)
    draw.rectangle((0, wainscot, w, wall), fill="#362A31")
    for x in range(0, w, 110):
        draw.rectangle((x+6,wainscot+12,x+103,wall-12), fill="#34252B", outline="#644449", width=2)
        draw.rectangle((x+13,wainscot+17,x+96,wall-17), outline="#4F3740", width=2)
    for y, col in [(wainscot,"#7D5758"),(wainscot+5,"#241C24"),(wall-3,"#201A21"),(wall,"#675256")]:
        draw.line((0,y,w,y), fill=col, width=4)
    draw.rectangle((0, wall+4, w, h), fill="#382D33")
    for x in range(-w, 2*w, 68):
        draw.line((w/2+(x-w/2)*.29,wall+4,x,h), fill="#242026", width=2)
    for y in range(wall+10, h, 14):
        end = y + int((y-wall)*.08)
        n = rng.randrange(5, 15)
        draw.line((0,end,w,end), fill=(54+n,40+n,42+n), width=1)
    line = [(220,h-12),(w//2-335,wall+58),(w//2+335,wall+58),(w-220,h-12)]
    draw.polygon(line, fill="#412A3A", outline="#684554", width=4)
    draw.polygon([(x+(22 if x < w//2 else -22), y-9 if y > h*.8 else y+10) for x,y in line],
                 outline="#85575F", width=2)


def woodland(draw, rng, w, h):
    for y in range(h):
        t=y/h
        mist=exp(-((t-.18)/.15)**2)
        clearing=exp(-((t-.42)/.28)**2)
        draw.line((0,y,w,y), fill=(int(34+24*mist+28*clearing), int(47+30*mist+27*clearing),
                                   int(36+14*mist+14*clearing)))
    for depth in range(4):
        col = [(65,81,60),(49,68,49),(35,53,39),(30,48,35)][depth]
        for i in range(21 - depth*3):
            x = rng.randrange(-70, w+70)
            y = int(h*(.205 + .038*depth + rng.uniform(-.04,.045)))
            width = rng.randrange(5, 9+depth*4)
            lean = rng.randrange(-26,27)
            draw.polygon([(x-width,y+6),(x+width,y),(x+lean+width//2,-4),(x+lean-width//2,-4)],
                         fill=col)
            for sign in (-1,1):
                m = max(18, y - rng.randrange(50,95))
                draw.polygon([(x+lean//2,m+4),(x+sign*(30+depth*8),m-42),
                              (x+sign*(40+depth*8),m-49),(x+lean//2,m-6)],fill=col)
        for i in range(62):
            x, y = rng.randrange(-40,w+40), rng.randrange(-30, 64+22*depth)
            r = rng.randrange(14,49)+4*depth
            n = rng.randrange(-7,7)
            draw.ellipse((x-r,y-r*.55,x+r,y+r*.55),fill=tuple(c+n for c in col))
    for _ in range(820):
        x, y = rng.randrange(w), rng.randrange(int(h*.28), h)
        r, n = rng.randrange(2, 30), rng.randrange(-3,11)
        draw.ellipse((x-r,y-r*.20,x+r,y+r*.20),fill=(48+n,64+n,42+n))
    for _ in range(270):
        x, y = rng.randrange(w), rng.randrange(int(h*.25),h)
        d = min(abs(w//2-x)/(w*.5),1)
        if rng.random() > .28+d*.62:
            continue
        height = rng.randrange(2, 16)
        col = (55,71,42) if rng.random() < .72 else (91,85,51)
        draw.line((x-4,y-height,x,y,x+5,y-height-1),fill=col,width=2)


def paint(key, destination):
    # Broad shapes take a soft edge. Sparse grain is added only after softening.
    w, h = 1344, 756
    plate = Image.new("RGB",(w,h))
    rng = Random(27 if key == "baskerville-manor" else 43)
    (manor if key == "baskerville-manor" else woodland)(ImageDraw.Draw(plate),rng,w,h)
    plate = plate.filter(ImageFilter.GaussianBlur(.85))
    draw = ImageDraw.Draw(plate)
    for _ in range(18000):
        x,y = rng.randrange(w),rng.randrange(h)
        n = rng.randrange(-5, 6)
        draw.point((x,y),fill=tuple(c+n for c in plate.getpixel((x,y))))
    plate.resize(SIZE, Image.Resampling.LANCZOS).save(destination)
