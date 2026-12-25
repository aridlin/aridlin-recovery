"""Dumb-ass Dither, adapted from Aridlin's Dither Press dither-core.js.
The default broken-stripe atlas uses six screens and nine ink levels.
"""
from functools import lru_cache
import math
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPixmap

CHECKS, HORIZONTAL, VERTICAL, RISING, FALLING, DOTS = range(6)
BAYER = (
     0,32, 8,40, 2,34,10,42, 48,16,56,24,50,18,58,26,
    12,44, 4,36,14,46, 6,38, 60,28,52,20,62,30,54,22,
     3,35,11,43, 1,33, 9,41, 51,19,59,27,49,17,57,25,
    15,47, 7,39,13,45, 5,37, 63,31,55,23,61,29,53,21,
)
BAND = (0,4,2,6,1,5,3,7)
BARS = (4,6,8,1,2,5,7,3)


def score(family,index):
    x,y = index%8,index//8
    if family==CHECKS:
        return (x//2+y//2)%2
    if family==HORIZONTAL:
        return BARS[y]
    if family==VERTICAL:
        phase = (y+2*(x//2))%8
        return (BAND[x]+3*(phase>=5))*8+phase
    if family==RISING:
        return BAND[(x+y)%8]
    if family==FALLING:
        return BAND[(x-y)%8]
    if family==DOTS:
        return (x%4-1.5)**2+(y%4-1.5)**2
    raise ValueError('Unknown screen')


@lru_cache(maxsize=54)
def mask(family,density):
    if density not in range(9):
        raise ValueError('Density must be 0 to 8')
    order = sorted(range(64), key=lambda i:(score(family,i),i if family==VERTICAL else BAYER[i]))
    return tuple(order[:8*density])


@lru_cache(maxsize=384)
def tile(family,density,color):
    pic=QPixmap(8,8)
    pic.fill(Qt.GlobalColor.transparent)
    p=QPainter(pic)
    p.setPen(QColor(color))
    for index in mask(family,density):
        p.drawPoint(index%8,index//8)
    p.end()
    return pic


@lru_cache(maxsize=64)
def gradient(width,height,color,family=DOTS):
    pic=QPixmap(width,height)
    pic.fill(Qt.GlobalColor.transparent)
    p=QPainter(pic)
    for y in range(0,height,8):
        for x in range(0,width,8):
            level=min(7,round(5*(x+.42*y)/max(width,1)))
            if level:p.drawPixmap(x,y,tile(family,level,color))
    p.end()
    return pic


@lru_cache(maxsize=16)
def contours(width,height,color,phase=0):
    """Continuous isobands, sampled once in the coordinates of the entire panel."""
    pic=QPixmap(width,height)
    pic.fill(Qt.GlobalColor.transparent)
    p=QPainter(pic)
    for y in range(0,height,8):
        for x in range(0,width,8):
            u,v=x/width,y/height
            flow=.22*math.sin(5*v-3*u+phase)+.1*math.sin(10*v+u*5-phase)
            band=math.hypot(u-1.12+flow,v-.68)*8
            level=round(7*(.53+.47*math.cos(3.1*band))*u**.8)
            family=(RISING,DOTS,FALLING,CHECKS)[int(band/2)%4]
            if level:p.drawPixmap(x,y,tile(family,level,color))
    p.end()
    return pic
