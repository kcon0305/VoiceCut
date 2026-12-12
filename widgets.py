import math
from PySide6.QtCore import Qt, QRectF, QPointF, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QLinearGradient, QPixmap, QIcon
from PySide6.QtWidgets import QWidget

ACCENT = '#6ce5c2'
COLORS = [ACCENT,'#a7a3ff','#ffb478','#76caff','#ec89bf','#d2de79']
MIDDLE = Qt.AlignCenter
LEFT = Qt.AlignVCenter|Qt.AlignLeft


def stamp(t):
    t = int(max(0,t))
    m,s = divmod(t,60)
    return (f'{m//60:02}:' if m>=60 else '') + f'{m%60:02}:{s:02}'


def font(size, bold=False):
    f = QFont('Microsoft YaHei UI')
    f.setPixelSize(size)
    f.setBold(bold)
    return f


def logo(n=128):
    pix = QPixmap(n,n)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(n/64,n/64)
    p.setPen(Qt.NoPen)
    grad = QLinearGradient(0,0,52,62)
    grad.setColorAt(0,QColor('#a5ffe4'))
    grad.setColorAt(1,QColor('#43d4b0'))
    p.setBrush(grad)
    p.drawRoundedRect(0,0,64,64,17,17)
    p.setPen(QPen(QColor('#092b2a'),5,Qt.SolidLine,Qt.RoundCap))
    for i,h in enumerate([5,12,19,9,4]):
        p.drawLine(14+9*i,32-h,14+9*i,32+h)
    p.end()
    return pix


class Welcome(QWidget):
    clicked = Signal()
    def __init__(self):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(390,240)

    def mousePressEvent(self,e):
        self.clicked.emit()

    def paintEvent(self,e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w,h = self.width(),self.height()
        top = h/2-40
        grad = QLinearGradient(0,0,w,h)
        grad.setColorAt(0,QColor('#14282d'))
        grad.setColorAt(.75,QColor('#11191f'))
        grad.setColorAt(1,QColor('#1b1e31'))
        p.setBrush(grad)
        p.setPen(QPen(QColor('#2e4149'),1))
        p.drawRoundedRect(QRectF(1,1,w-2,h-2),16,16)
        for i in range(-int(w/12)+4,int(w/12)-3):
            u = i/max(1,w/12)
            height = 2+47*math.exp(-6*u*u)*(.53+.47*math.sin(i*.72+.5))*(.66+.34*math.cos(i*1.8))
            p.setPen(QPen(QColor.fromRgbF(.41+.24*max(u,0),.9-.45*max(u,0),.8+.16*max(u,0),.22+.77*math.exp(-7*u*u)),3,Qt.SolidLine,Qt.RoundCap))
            p.drawLine(QPointF(w/2+6*i,top-height),QPointF(w/2+6*i,top+height))
        p.setFont(font(21,True))
        p.setPen(QColor('#f1f6fa'))
        p.drawText(QRectF(0,top+55,w,34),MIDDLE,'点击或拖入视频')
        p.setFont(font(13))
        p.setPen(QColor('#99aab9'))
        p.drawText(QRectF(0,top+94,w,22),MIDDLE,'MP4   /   MOV   /   MKV   /   AVI   /   WebM')


class Lane(QWidget):
    mute = Signal(int)
    hear = Signal(int)
    seek = Signal(float)
    lead = 224
    def __init__(self, who, mix, host):
        super().__init__()
        self.who,self.host = who,host
        self.duration = mix.info['duration']
        self.secs = sum(b-a for a,b,k in mix.info['segments'] if k==who)
        self.clips = [(a/mix.rate,b/mix.rate,len(ids)>1) for a,b,ids,_ in mix.regions if who in ids]
        self.peaks = mix.info['peaks']
        self.scale = mix.rate/mix.info['step']
        self.setFixedHeight(34 if who<0 else 72)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip('点击时间轴定位' if who<0 else '点击姓名或去除按钮切换声线，点击三角试听此人，点击波形定位。金色线段表示重叠。')

    def mousePressEvent(self,e):
        x = e.position().x()
        if x >= self.lead:
            self.seek.emit(min(1,(x-self.lead)/(self.width()-self.lead-14))*self.duration)
        elif self.who>=0:
            (self.hear if 100<=x<149 else self.mute).emit(self.who)

    def paintEvent(self,e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        idx = self.who
        w,h = self.width(),self.height()
        length = w-self.lead-14
        factor = length/self.duration
        p.fillRect(self.rect(), QColor('#151e27' if idx%2==0 else '#131b24'))
        ticks = max(2, length//100)
        p.setFont(font(11))
        for k in range(ticks+1):
            x = self.lead + length*k/ticks
            p.setPen(QColor('#25323c'))
            p.drawLine(int(x),0,int(x),h)
            if idx<0:
                p.setPen(QColor('#93a6b8'))
                p.drawText(QRectF(x-(55 if k==ticks else 0),0,60,h),LEFT,stamp(self.duration*k/ticks))
        if idx<0:
            p.setPen(QColor('#8c9ead'))
            p.drawText(QRectF(17,0,180,h),LEFT,'说话人           试听        操作')
        else:
            muted = idx in self.host.muted
            color = QColor(COLORS[idx%len(COLORS)])
            p.setPen(Qt.NoPen)
            p.setBrush(color)
            p.drawRoundedRect(15,18,4,36,2,2)
            p.setPen(QColor('#ebf1f6'))
            p.setFont(font(14,True))
            p.drawText(QRectF(29,12,77,25),LEFT,f'声线 {idx+1:02}')
            p.setPen(QColor('#91a1b3'))
            p.setFont(font(12))
            p.drawText(QRectF(29,37,80,21),LEFT,f'{self.secs:.1f} 秒')
            live = self.host.solo==idx
            p.setBrush(color if live else QColor('#273644'))
            p.setPen(Qt.NoPen)
            p.drawEllipse(107,21,30,30)
            p.setBrush(QColor('#132129') if live else color)
            if live:
                p.drawRect(117,31,10,10)
            else:
                p.drawPolygon([QPointF(119,30),QPointF(119,42),QPointF(128,36)])
            p.setBrush(QColor('#512f38' if muted else '#26343f'))
            p.drawRoundedRect(149,20,58,32,7,7)
            p.setPen(QColor('#ffadba' if muted else '#e2ebf2'))
            p.drawText(QRectF(149,20,58,32),MIDDLE,'恢复' if muted else '去除')
            if muted:
                color=QColor('#596573')
            for a,b,overlap in self.clips:
                start,end = self.lead+a*factor,self.lead+b*factor
                shade = QColor(color)
                shade.setAlpha(27)
                p.setPen(Qt.NoPen)
                p.setBrush(shade)
                p.drawRoundedRect(QRectF(start,10,max(1,end-start),52),5,5)
                if overlap:
                    p.fillRect(QRectF(start,9,max(2,end-start),3),QColor('#ffbe70'))
                p.setPen(QPen(color,1.7,Qt.SolidLine,Qt.RoundCap))
                for x in range(round(start)+1,round(end)+1,3):
                    j = max(0,int((x-self.lead-1)/factor*self.scale))
                    n = max(1,int(3/factor*self.scale))
                    peak = max(self.peaks[j:j+n],default=0)
                    amp = 1+21*math.sqrt(peak)
                    p.drawLine(QPointF(x,36-amp),QPointF(x,36+amp))
        cursor = int(self.lead + self.host.position*factor)
        p.setPen(QColor('#f6fafc'))
        p.drawLine(cursor,0,cursor,h)
        if idx<0:
            p.setBrush(QColor('#f6fafc'))
            p.drawPolygon([QPointF(cursor-4,26),QPointF(cursor+4,26),QPointF(cursor,33)])
