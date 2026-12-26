"""Small animated engravings for the folder strips, in a 96 × 60 design space."""
from math import cos, sin, radians, tau
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QBrush, QColor, QPen
from dumbass import tile, RISING, DOTS, VERTICAL
from instruments import bg, dark, line, mint, leaf, cream, poly


class Engraving:
    def __init__(self,p,active,angle):
        self.p=p
        self.accent=leaf if active else mint
        self.light=cream if active else mint
        self.phase=angle/360
        self.wave=sin(radians(angle))
        self.angle=angle

    def pen(self,color,width=1):
        self.p.setPen(QPen(QColor(color),width,Qt.PenStyle.SolidLine,
                           Qt.PenCapStyle.FlatCap,Qt.PenJoinStyle.BevelJoin) if color else Qt.PenStyle.NoPen)

    def face(self,points,fill=bg,shade=0,edge=True,screen=RISING):
        shape=poly(points)
        self.pen(None)
        self.p.setBrush(QColor(fill))
        self.p.drawPolygon(shape)
        if shade:
            self.p.setBrush(QBrush(tile(screen,shade,self.accent)))
            self.p.drawPolygon(shape)
        if edge:
            self.pen(self.accent if edge is True else edge,1.15)
            self.p.setBrush(Qt.BrushStyle.NoBrush)
            self.p.drawPolygon(shape)

    def stroke(self,points,color=None,width=1):
        self.pen(color or self.accent,width)
        self.p.drawPolyline(poly(points))

    def rect(self,x,y,w,h,color=None):
        self.p.fillRect(QRectF(x,y,w,h),QColor(color or self.accent))

    def ring(self,x,y,rx,ry,fill=bg,color=None):
        self.pen(color or self.accent,1.1)
        self.p.setBrush(QColor(fill))
        self.p.drawEllipse(QRectF(x-rx,y-ry,2*rx,2*ry))

    def down(self):
        # A heavy feed tray. Its lip occludes the tip on the downstroke.
        self.face([(-42,5),(-23,-7),(42,-7),(25,6)],dark,2)
        self.face([(25,6),(42,-7),(42,11),(25,25)],bg,4)
        self.face([(-42,5),(-23,-7),(-23,9),(-42,23)],bg,3)
        for x in (-27,-21,23,29):
            y=(self.phase*36+x)%21-23
            self.rect(x,y,1,7)
        self.p.save()
        self.p.translate(0,4*self.wave)
        self.stroke([(-22,-7),(-12,-7),(-12,-25),(7,-25),(14,-27),(14,-12),(25,-12),(5,12)],bg,3)
        self.face([(-10,-23),(7,-23),(13,-26),(-4,-26)],self.light)
        self.face([(7,-23),(13,-26),(13,-10),(7,-5)],dark,4)
        self.face([(16,-5),(22,-9),(6,9),(0,14)],line,2)
        self.face([(-10,-23),(7,-23),(7,-5),(16,-5),(0,14),(-19,-5),(-10,-5)],self.accent,0,self.light)
        for y in range(-20,-8,3):self.rect(-8,y,6,1,bg)
        self.p.restore()
        self.face([(-42,5),(-27,5),(-21,13),(6,13),(12,5),(25,5),(25,25),(-42,25)])
        self.stroke([(-40,8),(-29,8),(-23,16),(8,16),(14,8),(23,8)],line,2)
        for i in range(10):
            self.rect(-37+4*i,20,2,2,self.light if i==int(10*self.phase) else line)
        self.rect(13,19,8,2,self.light)

    def doc(self):
        self.face([(-38,-18),(-17,-18),(-11,-24),(35,-24),(35,18),(-38,18)],line,2)
        for i in range(3):
            self.p.save()
            self.p.translate(-3+i*4,-2*i)
            self.p.rotate((i-1)*7+self.wave*(i+1))
            self.face([(-26,-20),(13,-20),(23,-10),(23,17),(-26,17)],self.light,0,bg)
            self.face([(13,-20),(13,-10),(23,-10)],dark,2,bg)
            self.rect(-21,-15,21,3,bg)
            for j in range(4):self.rect(-21,-9+3*j,26+(j%3)*5,1,line)
            self.p.restore()
        self.face([(-38,19),(-38,-5),(-18,-5),(-12,1),(32,1),(40,24),(-31,24)],dark,2)
        self.face([(-31,24),(-39,1),(26,1),(33,24)],bg,1)
        self.rect(-30,7,24,10)
        for x in (-27,-23,-21,-16,-13,-10):self.rect(x,9,1,6,bg)
        self.stroke([(-26,21),(29,21)],self.light)

    def image(self):
        for i in (-1,0,1):
            self.p.save()
            self.p.translate(7*i,0)
            self.p.rotate((10+self.wave*3)*i)
            self.face([(-28,-21),(28,-21),(28,22),(-28,22)],self.light,0,bg)
            self.rect(-25,-18,50,33,bg)
            self.ring(11,-9,5,5,self.accent)
            self.face([(-24,14),(-7,1),(2,8),(16,-4),(24,3),(24,14)],line,4,False,DOTS)
            self.face([(-24,6),(-12,-10),(9,14),(-24,14)],dark,3,self.accent)
            self.face([(-18,-2),(-12,-10),(-5,-2),(-11,-5),(-14,-3)],self.light,0,False)
            self.rect(-24,17,13,2,bg)
            self.p.restore()

    def audio(self):
        self.p.save()
        self.p.shear(0,-.08)
        self.face([(-36,-20),(34,-20),(39,-15),(39,23),(-31,23),(-36,18)],line,3)
        self.face([(-36,-20),(34,-20),(34,18),(-36,18)])
        self.face([(-32,-16),(30,-16),(30,6),(-32,6)],dark,3,True,VERTICAL)
        self.rect(-24,-12,46,15,bg)
        self.rect(-9,-7,16,5,line)
        self.rect(-9,-7,7+5*self.wave,5,self.light)
        for x in (-17,15):
            self.ring(x,-5,8,8)
            self.ring(x,-5,3,3,self.accent)
            for j in range(6):
                a=tau*(j/6+self.phase)
                self.stroke([(x+4*cos(a),-5+4*sin(a)),(x+6*cos(a),-5+6*sin(a))],self.light,2)
        self.face([(-24,18),(-19,9),(17,9),(22,18)],line)
        for x in (-14,-7,5,12):self.ring(x,14,1.4,1.4)
        self.p.restore()

    def movie(self):
        # Sprocket holes and leader continue through the bends of a film strip.
        for back in (True,False):
            self.p.save()
            self.p.translate(12 if back else -9,-7 if back else 5)
            self.p.rotate(12 if back else -10)
            self.face([(-32,-16),(32,-16),(32,16),(-32,16)],dark,1)
            for x in range(-30,30,6):
                for y in (-14,11):self.rect(x,y,3,3,self.light)
            for i in range(3):
                x=-29+20*i
                self.rect(x,-9,17,18,bg)
                self.face([(x,8),(x+7,-4+i*3),(x+17,4),(x+17,8)],line,3,False)
                self.ring(x+12,-5,2,2,self.light)
                if i==int(3*self.phase):self.rect(x,-9,17,1,self.light)
            self.p.restore()

    def home(self):
        self.face([(-37,12),(-5,25),(36,12),(36,-9),(-37,-9)],bg,3)
        self.face([(-37,12),(-37,-10),(-21,-23),(-5,-1),(-5,25)],dark,1)
        self.face([(-43,-9),(-21,-27),(0,-2),(-4,1),(-21,-20),(-39,-6)],bg,3)
        self.face([(-21,-27),(19,-27),(42,-9),(0,-2)],dark,4,True,VERTICAL)
        self.face([(-29,15),(-29,-2),(-18,2),(-18,19)],bg)
        for x in (2,18):
            y=6-x*.3
            self.face([(x,y),(x+10,y-3),(x+10,y+6),(x,y+9)],self.light if self.wave>0 else line)
            self.stroke([(x+5,y-1),(x+5,y+7)],bg,2)
        self.stroke([(-41,16),(-5,30),(40,16)],self.light)

    def git(self):
        self.face([(-43,0),(0,-24),(43,0),(43,6),(0,29),(-43,6)],bg,4)
        self.face([(-43,0),(0,-24),(43,0),(0,23)],dark,1,True,DOTS)
        for x in range(-35,-6,5):
            self.stroke([(x,-.55*x-19),(x+8,-.55*x-15)],line,1)
        wires=[((-24,0),(-8,9),(9,0),(25,-9)),((-8,9),(-8,-4),(4,-11))]
        for wire in wires:
            self.stroke(wire,bg,6)
            self.stroke(wire,self.accent,3)
        x,y=(-24,0)
        for i,(a,b) in enumerate(zip(wires[0],wires[0][1:])):
            t=self.phase*3-i
            if 0<=t<1:x,y=a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])
        self.ring(x,y,2,1.7,self.light)
        for x,y in [(-24,0),(-8,9),(9,0),(25,-9),(4,-11)]:
            self.face([(x-7,y-6),(x+7,y-6),(x+7,y),(x,y+4),(x-7,y)],bg,2)
            self.face([(x-7,y-6),(x,y-10),(x+7,y-6),(x,y-2)],self.light,0,bg)
            self.stroke([(x,y-2),(x,y+4)],self.accent)
            self.rect(x-2,y-7,4,2,bg)
        for i in range(6):
            self.rect(5+5*i,22-2.7*i,2,3,self.light if i==int(self.phase*6) else line)

    def computer(self,kind):
        self.p.save()
        self.p.shear(0,-.07)
        self.face([(-36,-20),(-26,-25),(38,-25),(38,10),(28,16),(-36,16)],bg,4)
        self.face([(-36,-20),(28,-20),(28,16),(-36,16)],dark,1)
        self.rect(-31,-16,54,28,bg)
        self.face([(-32,16),(24,16),(33,23),(-41,23)],dark,3)
        self.stroke([(-40,26),(33,26)],self.accent,2)
        if kind=='win':
            for x in (-16,-3):
                for y in (-13,-1):self.rect(x,y,11,10,self.light if x+y<-15 else self.accent)
        elif kind=='code':
            self.stroke([(-27,-11),(-21,-7),(-27,-3)],self.light,2)
            for i,w in enumerate((16,29,18,24)):self.rect(-17,-10+4*i,w,2,line if i%2 else self.accent)
            if self.phase<.65:self.rect(10,2,5,3,self.light)
        else:
            self.rect(-26,-13,28,21,line)
            self.rect(-26,-13,28,3,self.accent)
            self.rect(-12,-7,29,16,bg)
            self.rect(-12,-7,29,3,self.light)
            for y in (-1,3):self.rect(-9,y,18,1,self.accent)
        self.rect(-30,-15+26*self.phase,52,1,line)
        self.p.restore()

    def phone(self):
        self.p.save()
        self.p.rotate(27)
        self.p.shear(-.25,0)
        self.face([(-16,-23),(13,-23),(18,-19),(18,23),(-12,23),(-16,20)],bg,4)
        self.face([(-16,-23),(13,-23),(13,20),(-16,20)],dark,2)
        self.rect(-13,-18,23,31,bg)
        for i in range(4):
            for j in range(3):
                self.rect(-11+7*j,-15+7*i,5,5,self.light if int(self.phase*12)==i*3+j else line)
        self.rect(-6,16,9,1)
        self.p.restore()

    def settings(self):
        self.face([(-38,-19),(31,-19),(38,-13),(38,23),(-31,23),(-38,17)],bg,4)
        self.face([(-38,-19),(31,-19),(31,17),(-38,17)],dark,1)
        for i,x in enumerate(range(-30,28,11)):
            self.rect(x,-15,3,28,bg)
            y=8*sin(i*1.6+self.phase*tau)
            self.face([(x-3,y-5),(x+6,y-5),(x+6,y+3),(x-3,y+3)],line)
            self.rect(x-3,y-3,9,2,self.light)

    def trash(self):
        self.face([(-24,-13),(-17,21),(12,26),(23,-10)],dark,3,True,VERTICAL)
        self.face([(12,26),(22,19),(30,-14),(20,-10)],bg,4)
        for x in range(-14,14,6):self.stroke([(x,-6),(x*.71,18)],line,2)
        self.p.rotate(-4+4*self.wave)
        self.face([(-29,-16),(-17,-22),(31,-17),(20,-10)],dark,2)
        self.face([(-29,-16),(20,-10),(20,-5),(-29,-11)])
        self.stroke([(-7,-17),(-6,-23),(7,-22),(7,-16)],self.light,2)


def platter(p,active,angle,mark,height=68):
    p.save()
    p.translate(0,height/2-34)
    if height<64:p.scale(.92,.86)
    art=Engraving(p,active,angle)
    if mark in ('screen','code','win'):art.computer(mark)
    else:getattr(art,mark)()
    p.restore()
