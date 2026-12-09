"""Independent, walkable interpretation rooms for the architectural gallery."""
import math


class Room:
    """Place stage geometry in a local coordinate system."""
    def __init__(self, exhibit, station, width, length, height, floor, wall):
        self.map = exhibit
        self.x, self.y = station["offset"]
        self.w, self.l, self.h = width / 2, length / 2, height
        exhibit.room(self.x - self.w, self.x + self.w, self.y - self.l, self.y + self.l,
                     height, floor, wall, "plaster")
        self.light(0, -self.l + 80, height - 31, 130)
        self.light(0, self.l - 74, height - 28, 155)

    def p(self, x, y, z):
        return self.x + x, self.y + y, z

    def box(self, x, X, y, Y, z, Z, material, fit=False):
        self.map.box(self.x + x, self.x + X, self.y + y, self.y + Y, z, Z, material, fit=fit)

    def light(self, x, y, z, power, color=(239, 239, 226), preview=.85):
        self.map.pointlight(self.p(x, y, z), color, power, preview)

    def disc(self, x, y, r, z, Z, material, sides=10):
        outline = [(self.x + x + r * math.cos(math.tau * j / sides),
                    self.y + y + r * math.sin(math.tau * j / sides)) for j in range(sides)]
        self.map.extrude(outline, z, Z, material)

    def table(self, x, y, width, length, top="walnut", h=39):
        a,b = x - width / 2, x + width / 2
        c,d = y - length / 2, y + length / 2
        self.box(a,b,c,d,h-3,h,top)
        for u in (a + 5, b - 9):
            for v in (c + 5, d - 9):
                self.box(u,u+4,v,v+4,0,h-3,"steel")
        self.box(a+6,b-6,c+3,d-3,h-7,h-3,"walnut")

    def ceiling_lamps(self, coordinates):
        for x,y in coordinates:
            self.box(x-12,x+12,y-4,y+4,self.h-5,self.h-3,"led")
            self.light(x,y,self.h-17,115,(217,231,255),.75)


def glass_door(r,x,y,base=1,scale=1.5):
    e=r.map
    for depth,w,b,s,t,mat in [(0,91,0,66,103,"floral"), (3,74,1,65,95,"white"),
                              (5,64,3,62,88,"blueglass")]:
        e.arch(r.x+x,r.y+y-depth,w*scale,base+b*scale,base+s*scale,base+t*scale,2,mat,fit=True)
    for dx in (-15,0,15):
        r.box(x+dx*scale-.85,x+dx*scale+.85,y-9,y-7,base+4,base+70*scale,"white")
    for dz in (18,37,62):
        r.box(x-32*scale,x+32*scale,y-9,y-7,base+dz*scale,base+dz*scale+2.2,"white")
    for dx in (-29, 1):
        r.box(x+dx*scale,x+(dx+28)*scale,y-10,y-8,base+3,base+17*scale,"white")
    for dx in (-3,3):
        r.box(x+dx-1,x+dx+1,y-12,y-9,base+31,base+37,"steel")


EXHIBIT_WIDTH = 516
EXHIBIT_LENGTH = 1088


def meeting(exhibit, station, chair):
    r=Room(exhibit,station,EXHIBIT_WIDTH,EXHIBIT_LENGTH,203,"redcarpet","brick")
    # Long side faces the fictional visitor concourse through open glazed leaves.
    door_y = -370
    for y in (-163, 44, 251):
        for depth,width,base,spring,tip,material in [
                (0,132,2,114,172,"floral"), (3,113,3,111,160,"white"),
                (6,98,8,105,149,"blueglass")]:
            exhibit.arch(r.x+r.w-1-depth,r.y+y,width,base,spring,tip,2,
                         material,orientation=3,fit=True)
        for offset in (-24,0,24):
            r.box(r.w-11,r.w-8,y+offset-1,y+offset+1,8,107,"white")
        for z in (36,70,105):
            r.box(r.w-11,r.w-8,y-48,y+48,z,z+2,"white")
    for x in (-r.w+1,r.w-4):
        spans = [(-r.l,r.l)] if x < 0 else [(-r.l,door_y-48),(door_y+48,r.l)]
        for low, high in spans:
            r.box(x,x+3,low,high,1,55,"stone")
            r.box(x,x+3,low,high,55,58,"walnut")
        r.box(x,x+3,-r.l,r.l,176,191,"band")
    r.box(r.w-4,r.w+9,door_y-50,door_y-46,0,112,"white")
    r.box(r.w-4,r.w+9,door_y+46,door_y+50,0,112,"white")
    r.box(r.w-4,r.w+9,door_y-49,door_y+49,108,113,"white")
    for y in (door_y-46,door_y+44):
        r.box(r.w-40,r.w-2,y,y+2,2,104,"white")
        r.box(r.w-37,r.w-5,y-.4,y+2.4,28,98,"blueglass")
        r.box(r.w-39,r.w-3,y-.8,y+2.8,61,64,"white")
    for y in range(-420,440,48):
        for side in (-1,1):
            if side > 0 and abs(y-door_y)<78:
                continue
            chair(exhibit,r.x+side*222,r.y+y,-side,True)
    for x,y in [(-77,36),(-84,-10),(76,37),(84,-10),(66,81),(-66,80)]:
        chair(exhibit,r.x+x,r.y+y,1 if x<0 else -1,True)
    for x,y in [(-92,24),(96,35)]:
        r.disc(x,y,5,170,182,"steel")
        r.disc(x,y,1.3,178,203,"steel",6)
        for angle in (0, math.tau/3, 2*math.tau/3):
            a=(r.x+x,r.y+y)
            b=(a[0]+math.cos(angle)*29,a[1]+math.sin(angle)*29)
            exhibit.strip(a,b,5,174,176,"walnut")
    r.ceiling_lamps([(x,y) for x in (-147,143) for y in (-390,-180,35,245,449)])
    return r


def capsule(r,x,y,z,width,height,material):
    radius=height/2
    length=width/2-radius
    points=[]
    for side in (1,-1):
        start=-math.pi/2 if side==1 else math.pi/2
        for j in range(7):
            a=start+math.pi*j/6
            points.append((x+side*length+math.cos(a)*radius,z+math.sin(a)*radius))
    r.map.extrude(points,y-2,y,material,fit=True,
                  transform=lambda u,v,d:(r.x+u,r.y+d,v))


def tea_room(exhibit, station, chair):
    r=Room(exhibit,station,360,330,119,"stone","softmarble")
    r.box(-147,38,156,162,63,105,"darksteel")
    r.box(-141,32,154,156,68,100,"mirrorblue",fit=True)
    r.box(-166,-126,55,104,0,81,"white")
    r.box(-163,-130,52,55,8,78,"plaster")
    r.box(-155,-132,50,53,53,56,"steel")
    for x in (-92,54):
        r.box(x-2,x+2,124,150,46,49,"steel")
        r.box(x-2,x+2,123,128,42,49,"steel")
    r.box(-151,151,110,161,13,35,"walnut")
    r.box(-151,151,110,161,35,38,"softmarble")
    for x in (-105,51):
        r.box(x-33,x+33,116,146,38,39,"blackmosaic")
        for a,b,c,d in [(x-35,x-31,113,151),(x+31,x+35,113,151),(x-31,x+31,113,117),(x-31,x+31,147,151)]:
            r.box(a,b,c,d,39,42,"steel")
    r.box(122,171,157,164,50,103,"white")
    r.box(125,168,155,157,53,100,"blueglass",fit=True)
    r.box(145,147,153,155,52,101,"white")
    r.box(124,169,153,155,75,77,"white")
    r.box(120,174,151,164,48,51,"stone")
    r.table(111,19,58,87,"softmarble",38)
    r.box(92,130,-11,28,38,39,"steel")
    for x in range(128,168,8):
        r.box(x,x+1.4,151,153,53,101,"white")
    r.disc(113,44,12,39,43,"steel")
    r.disc(113,44,9,43,59,"steel")
    r.disc(113,44,7,59,61,"black")
    for i in range(5):
        x=101+(i%2)*14
        y=-4+(i//2)*11
        r.disc(x,y,4.7,38,39,"white")
        r.disc(x,y,3,39,43,"glasswhite",8)
        r.disc(x,y,2.4,43,44,"tea",8)
    r.ceiling_lamps([(-125,-65),(16,-58),(123,74),(-127,84)])
    return r


def stair_exhibit(exhibit, station, chair):
    r=Room(exhibit,station,370,370,218,"stone","softmarble")
    r.box(-120,-24,-94,-80,0,8,"stone")
    for i in range(7):
        y=-94+i*16
        r.box(-120,-24,y,y+16,0,8*(i+1),"stone")
        r.box(-120,-24,y,y+2,8*(i+1)-1,8*(i+1),"blackmosaic")
    r.box(-120,74,18,88,0,56,"stone")
    for i in range(7):
        y=2-i*16
        r.box(-20,74,y,y+16,0,56+8*(i+1),"stone")
        r.box(-20,74,y+14,y+16,55+8*(i+1),56+8*(i+1),"blackmosaic")
    r.box(-20,74,-146,-94,0,112,"stone")
    glass_door(r,27,-139,base=112,scale=1.0)
    # Rails are deliberately separate from the stair treads.
    for x,y,z in [(-120,-89,8),(-120,-42,32),(-120,12,56),(-120,82,56),
                  (74,80,56),(74,16,56),(74,-37,80),(74,-90,112),(74,-140,112)]:
        r.box(x-1.6,x+1.6,y-1.6,y+1.6,z,z+34,"steel")
    for x,path in [(-120,[(-89,42),(12,90),(82,90)]),(74,[(80,90),(16,90),(-90,146),(-140,146)])]:
        for a,b in zip(path,path[1:]):
            exhibit.strip(a,b,2.7,x-1.5,x+1.5,"steel",lambda u,v,d:(r.x+d,r.y+u,v))
    r.ceiling_lamps([(-94,-91),(86,105),(123,-65)])
    return r


def kitchen(exhibit, station, chair):
    r=Room(exhibit,station,656,1088,145,"wornfloor","kitchentile")
    for x in (-184,-52,91):
        r.table(x,71,55,585,"walnut")
    for x in (-184,-52,91):
        for y in range(-180,311,54):
            for dx in (-14,12):
                r.box(x+dx-8,x+dx+8,y-7,y+6,39,42,"white")
                r.box(x+dx-7,x+dx+7,y-6,y+5,42,44,"softmarble")
    r.box(-215,-156,-245,-207,39,42,"crateyellow")
    for x in (-215,-158):
        r.box(x,x+2,-245,-207,42,62,"crateyellow")
    for y in (-245,-209):
        for z in (44,59):
            r.box(-215,-156,y,y+2,z,z+3,"crateyellow")
        for x in range(-212,-157,7):
            r.box(x,x+2,y,y+2,44,62,"crateyellow")
    for y in (-182,-70,43,154,266,377):
        r.box(241,325,y-43,y+43,0,31,"steel")
        r.box(236,326,y-45,y+45,31,37,"black")
        r.disc(269,y-17,12,37,43,"black")
        r.disc(270,y+20,16,40,52,"steel")
        r.disc(270,y+20,17,51,54,"black")
        r.disc(270,y+20,3,54,57,"steel")
    for y in (-210,4,218,432):
        outline=[(238,99),(328,99),(328,132),(274,132)]
        exhibit.extrude(outline,y-101,y+101,"steel",
                        transform=lambda u,v,d:(r.x+u,r.y+d,v))
        r.box(237,328,y-101,y+101,97,102,"darksteel")
    for y in (-370,-190,-10,170,350,460):
        for x in (-212,17,208):
            r.light(x,y,120,125,(221,232,255),.58)
    r.ceiling_lamps([(-155,y) for y in (-345,-155,35,225,415)])
    return r


def library(exhibit, station, chair):
    r=Room(exhibit,station,EXHIBIT_WIDTH,EXHIBIT_LENGTH,123,"cloth","plaster")
    for side in (-1,1):
        x=side*229
        for y in (-362,-238,-114,10,134,258,382):
            r.box(x-19,x+19,y-46,y+46,3,99,"walnut")
            front=x-side*23
            for z in (18,36,54,72):
                r.box(min(front,x),max(front,x),y-44,y+44,z,z+16,"books",fit=True)
                r.box(front-1.2,front+1.2,y-46,y+46,z-2,z,"walnut")
    for y in (-305,-65,65,195,350):
        for x in (-99,99):
            r.table(x,y,55,68,"walnut",34)
            chair(exhibit,r.x+x+38,r.y+y,-1,True)
            r.box(x-11,x+7,y-11,y+9,34,36,"band")
            r.disc(x+17,y+18,5,34,36,"darksteel")
            r.disc(x+17,y+18,1.3,36,49,"darksteel",6)
            r.disc(x+17,y+18,4,48,52,"amberlight")
    r.box(159,164,-310,345,0,45,"plaster")
    r.box(157,166,-310,345,45,48,"walnut")
    for y in (-286,-75,136,331):
        r.box(153,170,y-8,y+8,48,123,"darksteel")
    for y in (-420,-240,-60,120,300,460):
        for x in (-112,112):
            r.box(x-32,x+32,y-4,y+4,111,115,"amberlight")
            r.light(x,y,102,134,(255,199,147),.7)
    return r


def street(exhibit, station, chair):
    r=Room(exhibit,station,530,406,232,"asphalt","nightwall")
    r.box(-265,265,87,203,0,7,"stone")
    for y in range(-144,83,34):
        r.box(-51,50,y,y+14,0,.8,"crosswhite")
    r.box(-265,265,153,202,7,196,"oldbrick")
    r.box(-265,265,137,158,192,201,"darksteel")
    for x in (-176,179):
        r.box(x-39,x+39,143,153,51,119,"darksteel")
        r.box(x-31,x+31,141,143,56,113,"blueglass")
        for dx in (-20,0,20):
            r.box(x+dx-1,x+dx+1,139,142,54,115,"steel")
    glass_door(r,0,151,base=7,scale=1.65)
    capsule(r,0,138,178,111,26,"band")
    r.box(-65,65,119,154,151,155,"darksteel")
    for x in (-78,78):
        r.box(x-3,x+3,111,118,7,153,"darksteel")
        r.disc(x,109,5,145,151,"amberlight")
        r.light(x,101,142,225,(255,172,99),1.0)
    for x in (-226,222):
        r.disc(x,104,4,7,142,"walnut")
        r.disc(x,104,27,135,152,"foliage",11)
        r.disc(x+10,89,22,153,168,"foliage",11)
    r.light(0,-90,159,165,(151,180,238),.8)
    return r


BUILDERS=(meeting,tea_room,stair_exhibit,kitchen,library,street)


def furnish(exhibit, stations, chair, destination, exit_gate):
    for builder,station in zip(BUILDERS,stations,strict=True):
        detail_start = len(exhibit.details)
        room=builder(exhibit,station,chair)
        # Keep annex furnishings in a solid brush model to limit world visibility leaves.
        local_brushes = exhibit.details[detail_start:]
        del exhibit.details[detail_start:]
        exhibit.entity("func_wall", brushes=local_brushes, zhlt_lightflags=2)
        destination(exhibit,station["id"],station["position"],90)
        offset=-124 if station["id"]=="R08" else min(room.w-35,115)
        exit_gate(exhibit,room.x + offset,room.y-room.l+53)
