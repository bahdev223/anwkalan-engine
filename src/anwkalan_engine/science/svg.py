"""Safe standalone SVG preview renderer for compiler-owned IR."""
from html import escape
from math import isfinite

def esc(v): return escape(str(v),quote=True)
def xy(p): return f"{p[0]:.4f},{p[1]:.4f}"
def text(x,y,s,size=13):
    return f'<text x="{x}" y="{y}" text-anchor="middle" font-size="{size}" fill="#182d40">{esc(s)}</text>'
def line(points, color="#182d40"):
    return f'<polyline points="{" ".join(xy(p) for p in points)}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round"/>'

def render_svg(compiled):
    scene=compiled["scene"];w,h=scene["width"],scene["height"]
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img"><title>{esc(compiled["title"])}</title>',
           f'<rect width="{w}" height="{h}" fill="white"/>']
    if scene["kind"]=="circuit":
        for wire in scene["wires"]: parts.append(line(wire["points"]))
        for s in scene["symbols"]:
            x,y=s["x"],s["y"];k=s["type"]
            if k=="dc_source":
                parts.append(f'<path d="M{x} 70 V138 M{x-23} 138 H{x+23} M{x-13} 158 H{x+13} M{x} 158 V230" stroke="#182d40" stroke-width="3" fill="none"/>')
                parts.append(text(x-30,125,"+",16));parts.append(text(x+48,153,f'{s["value"]:g} V'))
            elif k=="resistor":
                parts.append(f'<rect x="{x-45}" y="{y-17}" width="90" height="34" fill="white" stroke="#182d40" stroke-width="2.5"/>')
                parts.append(text(x,y+5,f'{s["value"]:g} Ω'))
            elif k=="inductor":
                path=f'M{x-45} {y}'
                for i in range(4):
                    start=x-45+i*22.5
                    path+=f' C{start} {y-27} {start+22.5} {y-27} {start+22.5} {y}'
                parts.append(f'<path d="{path}" fill="none" stroke="#182d40" stroke-width="2.5"/>')
                parts.append(text(x,y+28,f'{s["value"]:g} H'))
            elif k=="capacitor":
                parts.append(f'<path d="M{x-45} {y} H{x-8} M{x-8} {y-25} V{y+25} M{x+8} {y-25} V{y+25} M{x+8} {y} H{x+45}" fill="none" stroke="#182d40" stroke-width="2.5"/>')
                parts.append(text(x,y+40,f'{s["value"]*1e6:g} µF'))
            parts.append(text(x,28 if k!="dc_source" else 105,s["id"]))
        parts.append('<path d="M370 230 H285 L296 224 M285 230 L296 236" fill="none" stroke="#1677a3" stroke-width="3"/>')
        parts.append(text(330,215,"Sens de référence de i"))
    elif scene["kind"]=="plot":
        points=compiled["curves"][0]["points"]
        xmin,xmax=points[0][0],points[-1][0]
        ymin=min(0,min(p[1] for p in points));ymax=max(0,max(p[1] for p in points))
        dx=xmax-xmin;dy=ymax-ymin or 1
        X=lambda v:65+530*(v-xmin)/dx
        Y=lambda v:305-260*(v-ymin)/dy
        for i in range(5):
            x=xmin+dx*i/4;y=ymin+dy*i/4
            parts.append(line([[X(x),45],[X(x),305]],"#e1e6ea"))
            parts.append(line([[65,Y(y)],[595,Y(y)]],"#e1e6ea"))
            parts.append(text(X(x),325,f"{x:.3g}",10));parts.append(text(33,Y(y)+3,f"{y:.3g}",10))
        if xmin<=0<=xmax: parts.append(line([[X(0),45],[X(0),305]]))
        if ymin<=0<=ymax: parts.append(line([[65,Y(0)],[595,Y(0)]]))
        parts.append(line([[X(x),Y(y)] for x,y in points],"#1677a3"))
        parts.append(text(330,345,"x"))
    else:
        # Same scale on both axes, fixed domain [-10,10].
        pos={k:[320+13*v[0],180-13*v[1]] for k,v in scene["points"].items()}
        parts.append(line([[190,180],[450,180]],"#cbd5e1"))
        parts.append(line([[320,50],[320,310]],"#cbd5e1"))
        parts.append(line([pos["A"],pos["B"],pos["C"],pos["A"]],"#1677a3"))
        for k,(x,y) in pos.items():
            parts.append(f'<circle cx="{x}" cy="{y}" r="4" fill="#1677a3"/>')
            parts.append(text(x,y-9,k))
        if scene["degenerate"]:parts.append(text(320,342,"Configuration dégénérée"))
    parts.append("</svg>")
    return "".join(parts)
