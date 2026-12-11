import math
import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GLU import *

W = 107.5      
D = 89.0     
H = 107.0        
LX = 88.5        
JZ = D - 16.5    
HW = 54.6        
LEDGE = 8.5     
WIN_L = 77.5     
DOOR_W = 38.0   
DOOR_H = 79.0    
DOOR_X0 = LX - DOOR_W

# สี
TILE = (0.74, 0.70, 0.64)
OUTER = (0.85, 0.84, 0.80)
FLOOR = (0.17, 0.17, 0.18)
SKIRT = (0.04, 0.04, 0.04)
CEIL = (0.93, 0.93, 0.92)
WHITE = (0.96, 0.96, 0.96)
STEEL = (0.78, 0.78, 0.81)
WOOD = (0.80, 0.55, 0.25)
DARK = (0.12, 0.12, 0.14)
LINE = (0.55, 0.52, 0.48)

STATE = {"solid": False, "fp": False}
Q = None
ROOM_LIST = None


# =====================================================================
#  ฟังก์ชันช่วยวาด
# =====================================================================
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def quad(vs, n, color):
    """วาดสี่เหลี่ยมให้หน้า (front face) หันไปทางเวกเตอร์ n เสมอ"""
    c = _cross(_sub(vs[1], vs[0]), _sub(vs[2], vs[0]))
    if _dot(c, n) < 0:
        vs = vs[::-1]
    glColor3f(*color)
    glNormal3f(*n)
    glBegin(GL_QUADS)
    for v in vs:
        glVertex3f(*v)
    glEnd()


def _wall(vs, n, color):
    quad(vs, n, color)
    if STATE["solid"]:                       # ด้านนอกของผนัง (โหมดทึบ)
        quad(vs, (-n[0], -n[1], -n[2]), OUTER)


def wall_z(z, x0, x1, y0, y1, s, color=TILE):
    _wall([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], (0, 0, s), color)


def wall_x(x, z0, z1, y0, y1, s, color=TILE):
    _wall([(x, y0, z0), (x, y0, z1), (x, y1, z1), (x, y1, z0)], (s, 0, 0), color)


def horiz(y, x0, x1, z0, z1, s, color):
    _wall([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], (0, s, 0), color)


def sstar(c, p):
    return math.copysign(abs(c) ** p, c)


def ring_super(y, a, b, xc, zc, pb=4.0, pf=2.3, n=48):
    """วงรีแบบ super-ellipse ที่ระดับความสูง y (ด้านหลังเหลี่ยม ด้านหน้ามน)"""
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        c, sn = math.cos(t), math.sin(t)
        pw = pf if sn > 0 else pb
        pts.append((xc + a * sstar(c, 2.0 / pw), y, zc + b * sstar(sn, 2.0 / pw)))
    return pts


def loft(rings, color, inward=False, cfn=None, skip=None, axis=None):
    """ขึ้นผิวโค้งจากวงแหวนหลายชั้น (ใช้ทำตัวโถ)
    cfn(qx,qy,qz) -> สีเฉพาะจุด, skip(i) -> ข้ามหน้าที่ i, axis=(cx,cz) จุดอ้างอิงทิศ 'ด้านนอก'"""
    for r0, r1 in zip(rings[:-1], rings[1:]):
        n = len(r0)
        if axis:
            cx, cz = axis
        else:
            cx = sum(q[0] for q in r0) / n
            cz = sum(q[2] for q in r0) / n
        for i in range(n):
            if skip and skip(i):
                continue
            j = (i + 1) % n
            vs = [r0[i], r0[j], r1[j], r1[i]]
            qx = sum(v[0] for v in vs) / 4.0
            qy = sum(v[1] for v in vs) / 4.0
            qz = sum(v[2] for v in vs) / 4.0
            nrm = _cross(_sub(vs[1], vs[0]), _sub(vs[2], vs[0]))
            d = _dot(nrm, (qx - cx, 0, qz - cz))
            if inward:
                d = -d
            if d < 0:
                nrm = (-nrm[0], -nrm[1], -nrm[2])
            quad(vs, nrm, cfn(qx, qy, qz) if cfn else color)


def front_notch(n=48, c0=0.62):
    """ดัชนีด้านหน้า (ทิศ +z) ที่เว้นว่างไว้ ทำฝารองนั่งรูปตัวยู"""
    out = set()
    for i in range(n):
        t = 2 * math.pi * (i + 0.5) / n
        if math.sin(t) > 0 and abs(math.cos(t)) < c0:
            out.add(i)
    return out


def annulus(outer, inner, n, color, skip=None):
    for i in range(len(outer)):
        if skip and skip(i):
            continue
        j = (i + 1) % len(outer)
        quad([outer[i], outer[j], inner[j], inner[i]], n, color)


def cap(ring, n, color):
    cx = sum(q[0] for q in ring) / len(ring)
    cy = sum(q[1] for q in ring) / len(ring)
    cz = sum(q[2] for q in ring) / len(ring)
    c = (cx, cy, cz)
    for i in range(len(ring)):
        j = (i + 1) % len(ring)
        quad([c, ring[i], ring[j], ring[j]], n, color)


def flange(x, y, z, r=2.0):
    """แผ่นยึดราวกับผนังตะวันตก (x=0)"""
    box(0, y - r, z - r, 0.7, y + r, z + r, STEEL)


def box(x0, y0, z0, x1, y1, z1, color):
    quad([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, -1), color)
    quad([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1), color)
    quad([(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], (-1, 0, 0), color)
    quad([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0), color)
    quad([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0), color)
    quad([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], (0, 1, 0), color)


def sphere(p, r, color, sl=14):
    glColor3f(*color)
    glPushMatrix()
    glTranslatef(*p)
    gluSphere(Q, r, sl, sl)
    glPopMatrix()


def bar(p0, p1, r, color, sl=14):
    """ท่อทรงกระบอกจากจุด p0 ไป p1 (ใช้ทำราวจับ)"""
    d = _sub(p1, p0)
    L = math.sqrt(_dot(d, d))
    if L < 1e-6:
        return
    glColor3f(*color)
    glPushMatrix()
    glTranslatef(*p0)
    axis = _cross((0, 0, 1), d)
    al = math.sqrt(_dot(axis, axis))
    if al > 1e-6:
        glRotatef(math.degrees(math.acos(d[2] / L)), *axis)
    elif d[2] < 0:
        glRotatef(180, 1, 0, 0)
    gluCylinder(Q, r, r, L, sl, 1)
    glPopMatrix()
    sphere(p0, r, color, 10)
    sphere(p1, r, color, 10)


def lines(segs, color=LINE):
    glDisable(GL_LIGHTING)
    glColor3f(*color)
    glBegin(GL_LINES)
    for a, b in segs:
        glVertex3f(*a)
        glVertex3f(*b)
    glEnd()
    glEnable(GL_LIGHTING)


def wall_grid(axis, c, a0, a1, y0, y1, s, step=24.0):
    """เส้นร่องกระเบื้องบนผนัง"""
    o = 0.06 * s
    segs = []
    a = a0
    while a <= a1 + 1e-6:
        if axis == "z":
            segs.append(((a, y0, c + o), (a, y1, c + o)))
        else:
            segs.append(((c + o, y0, a), (c + o, y1, a)))
        a += step
    y = y0
    while y <= y1 + 1e-6:
        if axis == "z":
            segs.append(((a0, y, c + o), (a1, y, c + o)))
        else:
            segs.append(((c + o, y, a0), (c + o, y, a1)))
        y += step
    lines(segs)


# =====================================================================
#  ตัวห้อง
# =====================================================================
def draw_room():
    # ---- พื้น / เพดาน ----
    horiz(0, 0, W, 0, JZ, +1, FLOOR)
    horiz(0, 0, LX, JZ, D, +1, FLOOR)
    horiz(H, 0, W, 0, JZ, -1, CEIL)
    horiz(H, 0, LX, JZ, D, -1, CEIL)
    horiz(H, -LEDGE, 0, 0, WIN_L, -1, CEIL)

    # เส้นกระเบื้องพื้น 24x24 และแผ่นฝ้า 24x24
    segs, cs = [], []
    x = 0.0
    while x <= W:
        zmax = D if x <= LX else JZ
        segs.append(((x, 0.05, 0), (x, 0.05, zmax)))
        cs.append(((x, H - 0.05, 0), (x, H - 0.05, zmax)))
        x += 24
    z = 0.0
    while z <= D:
        xmax = W if z <= JZ else LX
        segs.append(((0, 0.05, z), (xmax, 0.05, z)))
        cs.append(((0, H - 0.05, z), (xmax, H - 0.05, z)))
        z += 24
    lines(segs, (0.30, 0.30, 0.32))
    lines(cs, (0.55, 0.55, 0.55))

    # ---- ผนัง ----
    wall_z(0, 0, W, 0, H, +1)                      # ผนังเหนือ
    wall_z(0, -LEDGE, 0, HW, H, +1)
    wall_x(W, 0, JZ, 0, H, -1)                     # ผนังตะวันออก
    wall_z(JZ, LX, W, 0, H, -1)                    # ผนังหักเข้า
    wall_x(LX, JZ, D, 0, H, -1)                    # ผนังตะวันออกช่วงหน้าประตู
    wall_z(D, 0, DOOR_X0, 0, H, -1)                # ผนังใต้ (ซ้ายของช่องประตู)
    wall_z(D, DOOR_X0, LX, DOOR_H, H, -1)          # เหนือวงกบประตู
    wall_x(0, 0, D, 0, HW, +1)                     # ผนังตะวันตกล่าง (ครึ่งผนัง)
    wall_x(0, WIN_L, D, HW, H, +1)                 # ผนังตะวันตกช่วงท้าย
    horiz(HW, -LEDGE, 0, 0, WIN_L, +1, TILE)       # ชานหน้าต่าง (ledge)
    wall_z(WIN_L, -LEDGE, 0, HW, H, -1)            # ปิดปลายชาน
    # ผนังหน้าต่างด้านบน (x = -LEDGE) เว้นช่องกระจก
    wall_x(-LEDGE, 0, WIN_L, HW, 82, +1)
    wall_x(-LEDGE, 0, WIN_L, 105, H, +1)
    wall_x(-LEDGE, 0, 2, 82, 105, +1)
    wall_x(-LEDGE, WIN_L - 2, WIN_L, 82, 105, +1)

    # ร่องกระเบื้องผนัง
    wall_grid("z", 0, 0, W, 0, H, +1)
    wall_grid("x", W, 0, JZ, 0, H, -1)
    wall_grid("z", D, 0, DOOR_X0, 0, H, -1)
    wall_grid("x", LX, JZ, D, 0, H, -1)
    wall_grid("x", 0, 0, D, 0, HW, +1)

    # ---- บัวพื้นสีดำ สูง 4 นิ้ว ----
    box(0, 0, 0, W, 4, 0.4, SKIRT)
    box(W - 0.4, 0, 0, W, 4, JZ, SKIRT)
    box(LX, 0, JZ - 0.4, W, 4, JZ, SKIRT)
    box(LX - 0.4, 0, JZ, LX, 4, D, SKIRT)
    box(0, 0, D - 0.4, DOOR_X0, 4, D, SKIRT)
    box(0, 0, 0, 0.4, 4, D, SKIRT)

    # ---- กรอบหน้าต่างอลูมิเนียม (3 บาน) ----
    pane = (WIN_L - 4) / 3.0
    for k in range(4):
        zz = 2 + pane * k
        box(-LEDGE - 0.6, 82, zz - 0.6, -LEDGE + 0.8, 105, zz + 0.6, STEEL)
    box(-LEDGE - 0.6, 81.4, 2, -LEDGE + 0.8, 82.6, WIN_L - 2, STEEL)
    box(-LEDGE - 0.6, 104.4, 2, -LEDGE + 0.8, 105.6, WIN_L - 2, STEEL)

    # ---- รางประตูบานเลื่อน (ตัวบานอยู่ใน draw_door เพราะต้องขยับได้) ----
    box(DOOR_X0 - 42, 80.5, D - 4.2, LX + 1, 85, D - 1.8, (0.85, 0.85, 0.83))
    box(DOOR_X0 - 0.8, 0, D - 2, DOOR_X0, DOOR_H, D, STEEL)                    # วงกบ
    box(LX, 0, D - 2, LX + 0.8, DOOR_H, D, STEEL)

    # ---- สวิตช์ไฟ (ผนังช่วงหน้าประตู) ----
    # แก้แล้ว: เดิมใช้ z 70-73.5 ซึ่งเริ่มก่อนผนัง (JZ = 72.5) ทำให้ส่วนหนึ่งลอยอยู่กลางอากาศ
    # ตอนนี้คำนวณจาก JZ ให้อยู่บนผนังเสมอ (ห่างจากมุมผนัง 3 นิ้ว กว้าง 3.5 นิ้ว)
    SZ = JZ + 3.0
    box(LX - 0.6, 46, SZ, LX, 51, SZ + 3.5, (0.92, 0.92, 0.92))

    # ---- โคมไฟดาวน์ไลท์ + พัดลมดูดอากาศ ----
    glDisable(GL_LIGHTING)
    glColor3f(1.0, 0.98, 0.85)
    for (lx, lz) in [(47, 30), (88, 30), (30, 60), (65, 74)]:
        glPushMatrix()
        glTranslatef(lx, H - 0.1, lz)
        glRotatef(90, 1, 0, 0)
        gluDisk(Q, 0, 2.2, 20, 1)
        glPopMatrix()
    glEnable(GL_LIGHTING)
    box(41, H - 1.2, 9, 53, H, 21, WHITE)
    box(43, H - 1.4, 11, 51, H - 1.2, 19, (0.35, 0.35, 0.38))


# =====================================================================
#  เฟอร์นิเจอร์
# =====================================================================
def toilet():
    TX = 18.0
    # ตัวโถ (ทรงโค้งแบบ skirted ด้านหลังชิดผนัง)
    prof = [(0.0, 5.5, 10.0), (3.0, 6.6, 12.4), (8.0, 7.3, 13.6),
            (13.0, 7.5, 14.0), (16.0, 7.4, 14.0)]
    body = [ring_super(y, a, b, TX, b) for (y, a, b) in prof]
    loft(body, WHITE)
    # ปากโถด้านใน + น้ำ
    hole16 = ring_super(16.0, 5.0, 7.3, TX, 17.8, 2.6, 2.2)
    annulus(body[-1], hole16, (0, 1, 0), WHITE)
    inner = [hole16,
             ring_super(13.0, 4.7, 7.0, TX, 17.8, 2.6, 2.2),
             ring_super(10.0, 4.0, 6.0, TX, 17.8, 2.6, 2.2),
             ring_super(8.0, 3.2, 4.8, TX, 17.8, 2.6, 2.2)]
    loft(inner, (0.90, 0.92, 0.95), inward=True)
    glPushMatrix()
    glTranslatef(TX, 8.05, 17.8)
    glScalef(3.1, 1, 4.6)
    glRotatef(-90, 1, 0, 0)
    glColor3f(0.35, 0.52, 0.62)
    gluDisk(Q, 0, 1, 24, 1)
    glPopMatrix()
    # ฝารองนั่งรูปตัวยู (ด้านหน้าเปิด) หนา 1.2 นิ้ว
    notch = front_notch(48, 0.62)
    skip = lambda i: i in notch
    sc = (0.98, 0.98, 0.98)
    s_out16 = ring_super(16.0, 8.0, 10.4, TX, 18.4, 3.0, 2.3)
    s_out17 = ring_super(17.2, 8.0, 10.4, TX, 18.4, 3.0, 2.3)
    s_in17 = ring_super(17.2, 5.0, 7.3, TX, 17.8, 2.6, 2.2)
    loft([s_out16, s_out17], sc, skip=skip)
    annulus(s_out17, s_in17, (0, 1, 0), sc, skip=skip)
    loft([s_in17, hole16], (0.95, 0.95, 0.95), inward=True, skip=skip)
    k0, k1 = min(notch), (max(notch) + 1) % 48          # ปิดปลายแขนของตัวยู
    for k, sg in ((k0, 1), (k1, -1)):
        nrm = _sub(s_out17[(k + sg) % 48], s_out17[k])
        quad([s_out16[k], s_out17[k], s_in17[k], hole16[k]], nrm, sc)
    # บานพับฝา
    box(TX - 6, 16, 8.0, TX - 4, 17.6, 9.5, STEEL)
    box(TX + 4, 16, 8.0, TX + 6, 17.6, 9.5, STEEL)
    # ถังพักน้ำ + ฝาถัง + ปุ่มกด
    box(TX - 9.5, 16, 0, TX + 9.5, 33, 8.2, WHITE)
    box(TX - 9.8, 33, 0, TX + 9.8, 33.8, 8.5, (0.98, 0.98, 0.98))
    box(TX - 9.2, 33.8, 0, TX + 9.2, 34.2, 7.9, (0.98, 0.98, 0.98))
    glPushMatrix()
    glTranslatef(TX, 34.2, 4.2)
    glRotatef(-90, 1, 0, 0)
    glColor3f(*STEEL)
    gluCylinder(Q, 1.6, 1.6, 0.5, 20, 1)
    glTranslatef(0, 0, 0.5)
    gluDisk(Q, 0, 1.6, 20, 1)
    glPopMatrix()
    bar((TX - 9.8, 29, 4), (TX - 12.5, 29, 4), 0.5, STEEL)          # ก้านกดข้างถัง
    # สายฉีดชำระ + ที่แขวน + วาล์วน้ำ
    box(TX - 12.2, 24, 0, TX - 10.2, 28, 1.6, STEEL)
    bar((TX - 11.2, 24, 1.8), (TX - 12.5, 12, 3.0), 0.35, (0.9, 0.9, 0.9))
    box(TX - 8.5, 5, 0, TX - 6.5, 9, 1.8, STEEL)


def sink():
    x0, x1 = 75.0, 100.0
    box(x0, 25, 0, x1, 28.5, 24, (0.88, 0.90, 0.93))                # พื้นอ่าง
    box(x0, 28.5, 0, x1, 31.5, 4, WHITE)                            # ขอบหลัง
    box(x0, 28.5, 0, x0 + 2.5, 31.5, 24, WHITE)
    box(x1 - 2.5, 28.5, 0, x1, 31.5, 24, WHITE)
    box(x0, 28.5, 21.5, x1, 31.5, 24, WHITE)
    box(x0 + 2, 20, 1, x1 - 2, 25, 3, STEEL)                        # โครงยึดอ่าง
    bar((87.5, 25, 10), (87.5, 19, 10), 1.0, STEEL)                 # ท่อน้ำทิ้ง
    glPushMatrix()                                                  # รูระบายน้ำ
    glTranslatef(87.5, 28.6, 12)
    glRotatef(-90, 1, 0, 0)
    glColor3f(0.4, 0.4, 0.42)
    gluDisk(Q, 0, 1.2, 16, 1)
    glPopMatrix()
    bar((87.5, 31.5, 3), (87.5, 36, 3), 0.8, STEEL)                 # ก๊อกน้ำ
    bar((87.5, 36, 3), (87.5, 36, 8), 0.7, STEEL)


def swing_bar(x, ybot, ytop, u_shape):
    """ราวจับพับได้ ด้ามไม้ + โครงสแตนเลส ติดผนังเหนือ"""
    box(x - 1.8, ybot, 0, x + 1.8, ybot + 7, 3.6, STEEL)           # ฐานล่างยึดผนัง
    bar((x, ybot + 7, 4.5), (x, ytop, 4.5), 1.0, WOOD)
    if u_shape:
        yb = ytop - 16
        bar((x, ytop, 4.5), (x, ytop, 12), 0.7, STEEL)
        bar((x, ytop, 12), (x, yb, 12), 0.7, STEEL)
        bar((x, yb, 12), (x, yb, 4.5), 0.7, STEEL)
    else:
        box(x - 1.5, ytop - 1.5, 0, x + 1.5, ytop + 1.5, 3.6, STEEL)  # ฐานบนยึดผนัง


def rail(pts, r, corner=3.5, color=STEEL, steps=6):
    """ท่อสแตนเลสต่อเนื่องตามจุด pts โดยมุมหักโค้งมน"""
    def sub3(a, b):
        return (a[0] - b[0], a[1] - b[1], a[2] - b[2])

    def ln(v):
        return math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)

    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        va, vc = sub3(a, b), sub3(c, b)
        la, lc = ln(va), ln(vc)
        k = min(corner, la / 2.0, lc / 2.0)
        p0 = tuple(b[m] + va[m] / la * k for m in range(3))
        p2 = tuple(b[m] + vc[m] / lc * k for m in range(3))
        for t in [q / float(steps) for q in range(steps + 1)]:
            out.append(tuple((1 - t) ** 2 * p0[m] + 2 * t * (1 - t) * b[m] + t * t * p2[m]
                             for m in range(3)))
    out.append(pts[-1])
    for q0, q1 in zip(out[:-1], out[1:]):
        bar(q0, q1, r, color, 12)


def urinal_rails(UZ):
    """ราวรอบโถปัสสาวะตามรูปจริง
    - ราวหน้าโถ (แนวนอน) หักโค้งลงเป็นเสาตั้งที่ปลายทั้งสองข้าง
    - แต่ละข้างมีกรอบสี่เหลี่ยมยื่นออกจากผนัง: แขนบน + แขนล่างขนานกัน
      ปลายเชื่อมด้วยท่อตั้ง ปลายอีกด้านยึดผนังด้วยแผ่น flange (ไม่ลงพื้น)"""
    R = 1.05
    FX = 17.0            # ระยะราวหน้าโถจากผนัง
    YF = 36.0            # ความสูงราวหน้าโถ
    YU, YL = 26.0, 15.0  # แขนบน / แขนล่าง
    XL = 31.0            # ความยาวแขนที่ยื่นออกจากผนัง
    zn, zs = UZ - 13.0, UZ + 13.0
    # ราวหน้าโถ + เสาตั้งลงมาเชื่อมแขนบน
    rail([(FX, YU, zn), (FX, YF, zn), (FX, YF, zs), (FX, YU, zs)], R, 3.5)
    # กรอบยึดผนังทั้งสองข้าง
    for z in (zn, zs):
        flange(0, YU, z)
        flange(0, YL, z)
        rail([(0.7, YU, z), (XL, YU, z), (XL, YL, z), (0.7, YL, z)], R, 3.0)


def urinal():
    UZ = 52.0
    # (ความสูง, ความลึก, ครึ่งกว้าง, ความเว้าของอ่าง)
    prof = [(1.0, 6.5, 5.5, 0.0), (4.0, 10.0, 7.0, 0.6), (10.0, 12.5, 7.8, 5.5),
            (20.0, 13.5, 8.2, 8.0), (30.0, 13.0, 8.2, 7.5), (35.0, 12.5, 8.3, 3.0),
            (37.5, 13.6, 8.6, 0.0), (40.5, 12.8, 8.2, 0.0), (42.5, 8.5, 6.2, 0.0)]
    rings = []
    m = 20
    for (y, d, hw, dish) in prof:
        pts = []
        for k in range(m + 1):
            phi = -math.pi / 2 + math.pi * k / m
            wgt = max(0.0, 1.0 - (phi / 0.6) ** 2)
            x = d * (max(math.cos(phi), 0.0) ** (2.0 / 2.6)) - dish * wgt
            pts.append((max(x, 0.0), y, UZ + hw * sstar(math.sin(phi), 2.0 / 2.6)))
        rings.append(pts)

    def basin_color(qx, qy, qz):                    # ผิวอ่างด้านในเทาอ่อนกว่าตัวโถ
        if abs(qz - UZ) < 5.0 and 7 < qy < 35 and qx < 11:
            return (0.84, 0.86, 0.91)
        return WHITE

    loft(rings, WHITE, cfn=basin_color, axis=(-50.0, UZ))
    cap(rings[-1], (0, 1, 0), WHITE)
    cap(rings[0], (0, -1, 0), WHITE)
    # รูระบายน้ำท้ายอ่าง + ช่องเซ็นเซอร์บนฝาครอบ
    glPushMatrix()
    glTranslatef(8.0, 7.5, UZ)
    glScalef(1.0, 1.5, 2.5)
    glColor3f(0.35, 0.37, 0.40)
    gluSphere(Q, 1, 14, 10)
    glPopMatrix()
    glPushMatrix()
    glTranslatef(13.0, 38.9, UZ)
    glScalef(0.9, 1.8, 2.6)
    glColor3f(*DARK)
    gluSphere(Q, 1, 14, 10)
    glPopMatrix()
    urinal_rails(UZ)


def west_wall_items():
    # ม้วนทิชชูขนาดใหญ่
    glPushMatrix()
    glTranslatef(0, 42, 20)
    glRotatef(90, 0, 1, 0)
    glColor3f(0.28, 0.30, 0.31)
    gluCylinder(Q, 5.5, 5.5, 5.5, 24, 1)
    glTranslatef(0, 0, 5.5)
    gluDisk(Q, 0, 5.5, 24, 1)
    glPopMatrix()
    # ราวจับรูปตัว L ยึดผนังทั้งสองปลาย
    flange(0, 52, 30)
    flange(0, 26, 10)
    bar((0.7, 52, 30), (3, 52, 30), 0.9, STEEL)
    bar((3, 52, 30), (3, 26, 30), 1.0, STEEL)
    bar((3, 26, 30), (3, 26, 10), 1.0, STEEL)
    bar((3, 26, 10), (0.7, 26, 10), 0.9, STEEL)


def trash_bin():
    box(31, 0, 6, 40, 17, 16, (0.82, 0.82, 0.80))
    box(30.7, 17, 5.7, 40.3, 18.5, 16.3, (0.60, 0.60, 0.60))        # ฝา
    box(34, 0, 16, 37, 1.2, 19, (0.3, 0.3, 0.3))                    # คันเหยียบ


def soap_dispenser():
    box(W - 3, 37, 26, W, 47, 30.5, WHITE)
    box(W - 3.1, 39, 27, W - 2.9, 45, 29.5, DARK)


def draw_furniture():
    toilet()
    swing_bar(32, 13, 43, False)          # ราวข้างโถ
    trash_bin()
    sink()
    swing_bar(72, 18, 47.5, True)         # ราวข้างอ่างล้างหน้า (ซ้าย)
    swing_bar(103, 18, 47.5, True)        # ราวข้างอ่างล้างหน้า (ขวา)
    soap_dispenser()
    urinal()
    west_wall_items()


def draw_glass():
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glDepthMask(GL_FALSE)
    glDisable(GL_CULL_FACE)
    glColor4f(0.70, 0.85, 0.95, 0.35)
    glNormal3f(1, 0, 0)
    glBegin(GL_QUADS)
    glVertex3f(-LEDGE, 82, 2)
    glVertex3f(-LEDGE, 82, WIN_L - 2)
    glVertex3f(-LEDGE, 105, WIN_L - 2)
    glVertex3f(-LEDGE, 105, 2)
    glEnd()
    glEnable(GL_CULL_FACE)
    glDepthMask(GL_TRUE)
    glDisable(GL_BLEND)


PANEL_W = 40.0


def _door_window():
    """ขอบเขตช่องกระจกบนบานประตู (ตำแหน่งปิด)"""
    x1 = DOOR_X0 - 1.0 + PANEL_W
    return x1 - 28.4, x1 - 23.2, 38.0, 72.0        # xa, xb, ya, yb


def draw_door():
    """บานประตูในตำแหน่ง 'ปิด' (ตอนเปิดจะเลื่อนไปทางตะวันตก PANEL_W นิ้ว)
    มีช่องกระจกเจาะทะลุบาน + ที่จับทั้งด้านในและด้านนอก"""
    x0 = DOOR_X0 - 1.0
    x1 = x0 + PANEL_W
    zi, zo = D - 3.5, D - 2.0                       # ผิวบานด้านใน / ด้านนอก
    xa, xb, ya, yb = _door_window()
    pc = (0.80, 0.80, 0.78)
    box(x0, 0.5, zi, xa, 80, zo, pc)                # ซ้ายของช่องกระจก
    box(xb, 0.5, zi, x1, 80, zo, pc)                # ขวาของช่องกระจก
    box(xa, 0.5, zi, xb, ya, zo, pc)                # ใต้ช่องกระจก
    box(xa, yb, zi, xb, 80, zo, pc)                 # เหนือช่องกระจก
    fr = (0.55, 0.57, 0.58)                         # กรอบช่องกระจก
    box(xa - 0.6, ya - 0.6, zi - 0.2, xb + 0.6, ya, zo + 0.2, fr)
    box(xa - 0.6, yb, zi - 0.2, xb + 0.6, yb + 0.6, zo + 0.2, fr)
    box(xa - 0.6, ya, zi - 0.2, xa, yb, zo + 0.2, fr)
    box(xb, ya, zi - 0.2, xb + 0.6, yb, zo + 0.2, fr)
    hx = x1 - 3.5                                   # ตำแหน่งที่จับ (ติดกับบาน)
    # ที่จับด้านใน (ฝั่งห้องน้ำ)
    bar((hx, 33, zi), (hx, 33, zi - 1.8), 0.5, STEEL)
    bar((hx, 56, zi), (hx, 56, zi - 1.8), 0.5, STEEL)
    bar((hx, 28, zi - 1.8), (hx, 61, zi - 1.8), 0.8, STEEL)
    # ที่จับด้านนอก (ฝั่งทางเดิน)
    bar((hx, 33, zo), (hx, 33, zo + 1.8), 0.5, STEEL)
    bar((hx, 56, zo), (hx, 56, zo + 1.8), 0.5, STEEL)
    bar((hx, 28, zo + 1.8), (hx, 61, zo + 1.8), 0.8, STEEL)


def draw_door_glass():
    """กระจกโปร่งแสงของบานประตู (วาดในรอบโปร่งใส เลื่อนไปพร้อมบาน)"""
    xa, xb, ya, yb = _door_window()
    zm = D - 2.75
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glDepthMask(GL_FALSE)
    glDisable(GL_CULL_FACE)
    glColor4f(0.60, 0.74, 0.80, 0.30)
    glNormal3f(0, 0, 1)
    glBegin(GL_QUADS)
    glVertex3f(xa, ya, zm)
    glVertex3f(xb, ya, zm)
    glVertex3f(xb, yb, zm)
    glVertex3f(xa, yb, zm)
    glEnd()
    glEnable(GL_CULL_FACE)
    glDepthMask(GL_TRUE)
    glDisable(GL_BLEND)


def build_lists():
    global ROOM_LIST
    if ROOM_LIST is not None:
        glDeleteLists(ROOM_LIST, 4)
    ROOM_LIST = glGenLists(4)
    glNewList(ROOM_LIST, GL_COMPILE)
    draw_room()
    draw_furniture()
    glEndList()
    glNewList(ROOM_LIST + 1, GL_COMPILE)
    draw_glass()
    glEndList()
    glNewList(ROOM_LIST + 2, GL_COMPILE)
    draw_door()
    glEndList()
    glNewList(ROOM_LIST + 3, GL_COMPILE)
    draw_door_glass()
    glEndList()


# =====================================================================
#  กล้อง
# =====================================================================
cam = {}


def reset_view(mode="out"):
    cam["target"] = (W / 2, 45.0, D / 2)
    cam["yaw"], cam["pitch"], cam["dist"] = 35.0, 30.0, 330.0
    if mode == "in":
        cam["yaw"], cam["pitch"], cam["dist"] = 200.0, 15.0, 55.0
    elif mode == "top":
        cam["yaw"], cam["pitch"], cam["dist"] = 0.0, 89.0, 280.0
    # โหมดเดิน
    cam["pos"] = [LX - 20.0, 62.0, D - 14.0]
    cam["fyaw"], cam["fpitch"] = 0.0, 0.0


def apply_camera():
    if STATE["fp"]:
        y, p = math.radians(cam["fyaw"]), math.radians(cam["fpitch"])
        fx, fy, fz = math.sin(y) * math.cos(p), math.sin(p), -math.cos(y) * math.cos(p)
        px, py, pz = cam["pos"]
        gluLookAt(px, py, pz, px + fx, py + fy, pz + fz, 0, 1, 0)
    else:
        y, p = math.radians(cam["yaw"]), math.radians(cam["pitch"])
        tx, ty, tz = cam["target"]
        d = cam["dist"]
        ex = tx + d * math.cos(p) * math.sin(y)
        ey = ty + d * math.sin(p)
        ez = tz + d * math.cos(p) * math.cos(y)
        up = (0, 1, 0) if cam["pitch"] < 88 else (0, 0, -1)
        gluLookAt(ex, ey, ez, tx, ty, tz, *up)


# =====================================================================
#  main
# =====================================================================
def main():
    global Q
    pygame.init()
    w, h = 1100, 720
    pygame.display.set_mode((w, h), DOUBLEBUF | OPENGL)
    pygame.display.set_caption("6th floor restroom | drag=rotate  wheel=zoom  F=walk  O=door  X=solid/cutaway  1/2/3=views  R=reset")

    glClearColor(0.60, 0.70, 0.82, 1)
    glEnable(GL_DEPTH_TEST)
    glEnable(GL_CULL_FACE)
    glCullFace(GL_BACK)
    glEnable(GL_NORMALIZE)
    glEnable(GL_LIGHTING)
    glEnable(GL_LIGHT0)
    glEnable(GL_LIGHT1)
    glEnable(GL_COLOR_MATERIAL)
    glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (0.25, 0.25, 0.25, 1))
    glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, 40)
    glLightModelfv(GL_LIGHT_MODEL_AMBIENT, (0.50, 0.50, 0.50, 1))
    glLightfv(GL_LIGHT0, GL_DIFFUSE, (0.65, 0.65, 0.65, 1))
    glLightfv(GL_LIGHT1, GL_DIFFUSE, (0.35, 0.35, 0.35, 1))
    glShadeModel(GL_SMOOTH)

    Q = gluNewQuadric()
    gluQuadricNormals(Q, GLU_SMOOTH)

    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(55, w / float(h), 1.0, 3000.0)
    glMatrixMode(GL_MODELVIEW)

    reset_view("out")
    build_lists()

    clock = pygame.time.Clock()
    dragging = False
    door_target = 1.0      # 1 = เปิด, 0 = ปิด
    door_amt = 1.0
    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        for e in pygame.event.get():
            if e.type == QUIT:
                running = False
            elif e.type == KEYDOWN:
                if e.key == K_ESCAPE:
                    running = False
                elif e.key == K_f:
                    STATE["fp"] = not STATE["fp"]
                elif e.key == K_x:
                    STATE["solid"] = not STATE["solid"]
                    build_lists()
                elif e.key in (K_o, K_SPACE):
                    door_target = 1.0 - door_target
                elif e.key == K_r or e.key == K_1:
                    STATE["fp"] = False
                    reset_view("out")
                elif e.key == K_2:
                    STATE["fp"] = False
                    reset_view("in")
                elif e.key == K_3:
                    STATE["fp"] = False
                    reset_view("top")
            elif e.type == MOUSEBUTTONDOWN and e.button == 1:
                dragging = True
            elif e.type == MOUSEBUTTONUP and e.button == 1:
                dragging = False
            elif e.type == MOUSEMOTION and dragging:
                dx, dy = e.rel
                if STATE["fp"]:
                    cam["fyaw"] += dx * 0.3
                    cam["fpitch"] = max(-85, min(85, cam["fpitch"] - dy * 0.3))
                else:
                    cam["yaw"] -= dx * 0.4
                    cam["pitch"] = max(-85, min(89, cam["pitch"] + dy * 0.4))
            elif e.type == MOUSEWHEEL and not STATE["fp"]:
                cam["dist"] = max(15.0, min(900.0, cam["dist"] * (0.9 ** e.y)))

        keys = pygame.key.get_pressed()
        if STATE["fp"]:
            sp = 60.0 * dt
            y = math.radians(cam["fyaw"])
            fx, fz = math.sin(y), -math.cos(y)
            rx, rz = math.cos(y), math.sin(y)
            if keys[K_w]:
                cam["pos"][0] += fx * sp
                cam["pos"][2] += fz * sp
            if keys[K_s]:
                cam["pos"][0] -= fx * sp
                cam["pos"][2] -= fz * sp
            if keys[K_d]:
                cam["pos"][0] += rx * sp
                cam["pos"][2] += rz * sp
            if keys[K_a]:
                cam["pos"][0] -= rx * sp
                cam["pos"][2] -= rz * sp
            if keys[K_LEFT]:
                cam["fyaw"] -= 90 * dt
            if keys[K_RIGHT]:
                cam["fyaw"] += 90 * dt
        else:
            if keys[K_LEFT]:
                cam["yaw"] -= 90 * dt
            if keys[K_RIGHT]:
                cam["yaw"] += 90 * dt
            if keys[K_UP]:
                cam["pitch"] = min(89, cam["pitch"] + 60 * dt)
            if keys[K_DOWN]:
                cam["pitch"] = max(-85, cam["pitch"] - 60 * dt)

        if door_amt < door_target:
            door_amt = min(door_target, door_amt + dt * 1.2)
        elif door_amt > door_target:
            door_amt = max(door_target, door_amt - dt * 1.2)

        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glLoadIdentity()
        apply_camera()
        glLightfv(GL_LIGHT0, GL_POSITION, (0.4, 1.0, 0.6, 0.0))
        glLightfv(GL_LIGHT1, GL_POSITION, (-0.5, 0.4, -0.7, 0.0))
        glCallList(ROOM_LIST)
        glPushMatrix()
        sm = door_amt * door_amt * (3 - 2 * door_amt)
        glTranslatef(-PANEL_W * sm, 0, 0)
        glCallList(ROOM_LIST + 2)
        glPopMatrix()
        glCallList(ROOM_LIST + 1)
        glPushMatrix()
        glTranslatef(-PANEL_W * sm, 0, 0)
        glCallList(ROOM_LIST + 3)
        glPopMatrix()
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()