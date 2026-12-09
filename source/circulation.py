"""Non-geographic visitor corridors that join the exhibits in a sealed walkable gallery."""

PASSAGE_HEIGHT = 112
WALL_THICKNESS = 24

# The door keys are centers of the generated stage rooms. All openings face
# the purpose-built visitor concourses.
DOORS = {
    (-1632, -19): ("south", -2115, 96),
    (0, 0): ("south", 238, 96),
    (1800, -57): ("south", 1800, 96),
    (-1650, 1500): ("east", 1130, 96),
    (0, 1500): ("south", 0, 96),
    (1700, 1500): ("south", 1828, 88),
    (-1650, -1500): ("north", -1480, 96),
    (0, -1500): ("north", 0, 96),
    (1700, -1500): ("south", 1700, 96),
}


def room_shell(exhibit, x, X, y, Y, top, floor, wall, ceiling):
    door = DOORS.get(((x + X) / 2, (y + Y) / 2))
    t = WALL_THICKNESS
    for side,a,b in (("west",x-t,x),("east",X,X+t)):
        if door and side == door[0]:
            low, high = door[1] - door[2]/2, door[1] + door[2]/2
            exhibit.box(a,b,y-t,low,0,top,wall,group="shell")
            exhibit.box(a,b,high,Y+t,0,top,wall,group="shell")
            exhibit.box(a,b,low,high,PASSAGE_HEIGHT,top,wall,group="shell")
        else:
            exhibit.box(a,b,y-t,Y+t,0,top,wall,group="shell")
    for side,c,d in (("south",y-t,y),("north",Y,Y+t)):
        if door and side == door[0]:
            hole_min, hole_max = door[1] - door[2]/2, door[1] + door[2]/2
            exhibit.box(x,hole_min,c,d,0,top,wall,group="shell")
            exhibit.box(hole_max,X,c,d,0,top,wall,group="shell")
            exhibit.box(hole_min,hole_max,c,d,PASSAGE_HEIGHT,top,wall,group="shell")
        else:
            exhibit.box(x,X,c,d,0,top,wall,group="shell")
    exhibit.box(x-t,X+t,y-t,Y+t,-24,0,floor,group="shell")
    exhibit.box(x-t,X+t,y-t,Y+t,top,top+24,ceiling,group="shell")


def connect(exhibit):
    # Two concourses and an outer bridge create an original exhibition layout.
    floorplan = [
        (-2582,2112,-770,-666), (-2582,-2478,-770,860), (-2582,1872,756,860),
        (-2163,-2067,-770,-192), (190,286,-770,-544), (1752,1848,-770,-270),
        (-1336,-1240,756,1178), (-1392,-1240,1082,1178), (-48,48,756,1335), (1784,1872,756,1315),
        (-1528,-1432,-956,-666), (-48,48,-956,-666),
        (2008,2112,-1840,-666), (1652,2112,-1840,-1736), (1652,1748,-1840,-1703),
    ]
    ends = [
        (-192,-2163,-2067),(-544,190,286),(-270,1752,1848),
        (1335,-48,48),(1315,1784,1872),
        (-956,-1528,-1432),(-956,-48,48),(-1703,1652,1748),
    ]
    xs=sorted({x for a,b,_,_ in floorplan for x in (a,b)})
    ys=sorted({y for _,_,c,d in floorplan for y in (c,d)})
    cells=set()
    for i,(left,right) in enumerate(zip(xs,xs[1:])):
        for j,(bottom,top) in enumerate(zip(ys,ys[1:])):
            if any(a<=left and right<=b and c<=bottom and top<=d for a,b,c,d in floorplan):
                cells.add((i,j))
    # Rasterize the union into a sealed corridor shell, omitting only the
    # boundaries that coincide with the pre-cut stage doorways.
    t = WALL_THICKNESS
    h = PASSAGE_HEIGHT
    for i,j in sorted(cells):
        a,b,c,d=xs[i],xs[i+1],ys[j],ys[j+1]
        exhibit.box(a,b,c,d,-24,0,"stone",group="shell")
        exhibit.box(a,b,c,d,h,h+24,"plaster",group="shell")
        for neighbor,rect,opening in [
                ((i-1,j),(a-t,a,c-t,d+t),a == -1392 and 1082 <= c and d <= 1178),
                ((i+1,j),(b,b+t,c-t,d+t),False),
                ((i,j-1),(a,b,c-t,c),any(y==c and x<=a and b<=X for y,x,X in ends)),
                ((i,j+1),(a,b,d,d+t),any(y==d and x<=a and b<=X for y,x,X in ends))]:
            if neighbor not in cells and not opening:
                exhibit.box(*rect,0,h,"corridorwall",group="shell",fit=True)
    for y in (-718,808):
        for x in range(-2475,2060 if y<0 else 1860,195):
            exhibit.box(x-14,x+14,y-4,y+4,h-4,h-2,"led")
            exhibit.pointlight((x,y,87),(225,232,241),112,.72)
    for x,c,d in [(-2530,-690,795),(-2115,-665,-192),(238,-665,-544),
                  (1800,-665,-270),(-1288,864,1178),(0,864,1335),
                  (1828,864,1315),(-1480,-945,-665),(0,-945,-665),
                  (2060,-1785,-678),(1700,-1837,-1704)]:
        for y in range(int(c)+57,int(d),165):
            exhibit.pointlight((x,y,88),(226,236,255),103,.72)
    for x,y,key in [(-2115,-203,"return"),(238,-555,"r01"),(1800,-281,"r05"),
                    (-1288,990,"r06"),(0,1323,"r07"),(1828,1303,"r08"),
                    (-1480,-944,"r09"),(0,-944,"r10"),(1700,-1714,"r11")]:
        exhibit.box(x-23,x+23,y-2,y,87,108,key,fit=True)

    exhibit.pointlight((-1352,1130,90),(242,238,213),128,.8)
    exhibit.box(-1380,-1378,1105,1155,89,109,"r01",fit=True)
