"""Verify visitor access to the fictional concourses without using map teleports."""
import json
import math
from collections import deque


def verify_walks(bsp, report_path):
    arrivals = {e[b"targetname"].decode(): tuple(map(float, e[b"origin"].split()))[:2]
                for e in bsp.entities if e.get(b"classname") == b"info_teleport_destination"
                and e.get(b"targetname", b"").startswith(b"R")}
    origin = next(tuple(map(float, e[b"origin"].split()))[:2] for e in bsp.entities
                  if e.get(b"classname") == b"info_player_start")
    shortcut_bounds = [bsp.brush_bounds(e) for e in bsp.entities if e.get(b"classname") == b"trigger_teleport"]

    def clear(point):
        x,y = point
        if any(a-16<=x<=A+16 and b-16<=y<=B+16 for a,b,_,A,B,_ in shortcut_bounds):
            return False
        return bsp.standing_clear((x,y,38))

    def segment(a,b):
        steps=max(1,math.ceil(math.dist(a,b)/4))
        for i in range(steps+1):
            if not clear((a[0]+(b[0]-a[0])*i/steps,a[1]+(b[1]-a[1])*i/steps)):
                return False
        return True

    # Snap to a 16-unit grid anchored to the visitor start; additionally
    # sample each edge and its crossing of a stage doorway.
    checks=dict(arrivals)
    reached={}
    pending=deque([origin])
    distance={origin:0}
    while pending and checks:
        p=pending.popleft()
        for key in list(checks):
            end=checks[key]
            if math.dist(p,end)<=24 and segment(p,end):
                reached[key]=round(distance[p]+math.dist(p,end),1)
                del checks[key]
        for q in ((p[0]-16,p[1]),(p[0]+16,p[1]),(p[0],p[1]-16),(p[0],p[1]+16)):
            if q not in distance and segment(p,q):
                distance[q]=distance[p]+16
                pending.append(q)
    if checks:
        raise ValueError(f"No continuous walking route with shortcuts excluded: {sorted(checks)}")
    if len(reached)!=11:
        raise ValueError("Expected walking routes to all 11 station viewpoints")
    report_path.write_text(json.dumps({"walkable_station_count":len(reached),
                                       "teleport_triggers_excluded":True},indent=2)+"\n")
    print(f"Verified continuous walking access to {len(reached)} stations without triggering teleport shortcuts",
          flush=True)
