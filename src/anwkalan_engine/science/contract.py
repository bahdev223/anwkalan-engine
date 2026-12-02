"""KLL scientific component contract v1: no executable user expressions."""
from copy import deepcopy
import math
import re

VERSION = "kll.science.component.v1"
MODES = ("demonstration", "exploration", "exercise", "assessment", "exam", "remediation")
SYMBOLS = {
    "dc_source": {"unit": "V", "minimum": 0.1, "maximum": 24, "ports": ["positive", "negative"]},
    "resistor": {"unit": "ohm", "minimum": 1, "maximum": 10000, "ports": ["a", "b"]},
    "inductor": {"unit": "H", "minimum": 0.001, "maximum": 10, "ports": ["a", "b"]},
    "capacitor": {"unit": "F", "minimum": 0.0000001, "maximum": 0.01, "ports": ["a", "b"]},
}
FUNCTIONS = {
    "quadratic": {"a": [-5, 5], "b": [-10, 10], "c": [-10, 10]},
    "exponential": {"a": [0.1, 10], "k": [-1, 1]},
}
ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")
POINTS = ("A", "B", "C")


class ScienceContractError(ValueError):
    """Invalid or unsupported scientific component."""


def fail(path, message):
    raise ScienceContractError(f"{path}: {message}")


def closed(obj, fields, path):
    if type(obj) is not dict or set(obj) != set(fields):
        fail(path, "expected exactly " + ", ".join(fields))


def number(v, low, high, path):
    if type(v) not in (int, float) or not low <= v <= high or not math.isfinite(v):
        fail(path, "finite number within declared limits required")
    return float(v)


def bounded_text(v, path, size=200):
    if not isinstance(v, str) or not v.strip() or len(v) > size:
        fail(path, "nonempty bounded text required")


def identifier(v, path):
    if not isinstance(v, str) or not ID.fullmatch(v):
        fail(path, "invalid identifier")


def circuit_order(config):
    """Validate a single closed series loop. Return source and oriented passive elements."""
    closed(config, ("components", "connections"), "config")
    items, edges = config["components"], config["connections"]
    if not isinstance(items, list) or not 2 <= len(items) <= 4:
        fail("components", "2–4 components required")
    by_id, by_type, ports = {}, {}, set()
    for item in items:
        closed(item, ("id", "type", "value"), "component")
        cid, kind = item["id"], item["type"]
        identifier(cid, "component.id")
        if not isinstance(kind, str) or kind not in SYMBOLS or kind in by_type or cid in by_id:
            fail("component", "unknown or repeated component type/id")
        spec = SYMBOLS[kind]
        number(item["value"], spec["minimum"], spec["maximum"], cid+".value")
        by_id[cid], by_type[kind] = item, item
        ports.update(cid+"."+port for port in spec["ports"])
    if "dc_source" not in by_type or "resistor" not in by_type:
        fail("components", "one source and one resistor required")
    if not isinstance(edges, list) or len(edges) != len(items):
        fail("connections", "exactly one wire per component required")
    neighbours = {}
    for wire in edges:
        if not isinstance(wire, list) or len(wire) != 2 or any(not isinstance(x,str) for x in wire):
            fail("connections", "wire must connect two named ports")
        a,b = wire
        if a not in ports or b not in ports or a.split(".")[0] == b.split(".")[0] or a in neighbours or b in neighbours:
            fail("connections", "unknown, shorted or reused terminal")
        neighbours[a], neighbours[b] = b,a
    if set(neighbours) != ports:
        fail("connections", "every port must be connected")
    source = by_type["dc_source"]
    pos, neg = source["id"]+".positive", source["id"]+".negative"
    entry = neighbours[pos]
    seen, order = set(), []
    while entry != neg:
        cid, pin = entry.split(".")
        if cid == source["id"] or cid in seen:
            fail("connections", "not a single closed series loop")
        seen.add(cid)
        other = "b" if pin == "a" else "a"
        order.append((by_id[cid], pin, other))
        entry = neighbours[cid+"."+other]
    if seen != set(by_id)-{source["id"]}:
        fail("connections", "disconnected components")
    return source, order


def fields_for(kind, config):
    """Allowed scalar controls and their intrinsic bounds."""
    if kind == "circuit":
        circuit_order(config)
        return {c["id"]+".value": [SYMBOLS[c["type"]]["minimum"], SYMBOLS[c["type"]]["maximum"]] for c in config["components"]}
    if kind == "function":
        closed(config, ("model","parameters","domain"), "config")
        model = config["model"]
        if not isinstance(model,str) or model not in FUNCTIONS:
            fail("model", "unknown function model")
        bounds = FUNCTIONS[model]
        closed(config["parameters"], tuple(bounds), "parameters")
        for k,(lo,hi) in bounds.items():
            number(config["parameters"][k],lo,hi,k)
        if model == "quadratic" and abs(config["parameters"]["a"]) < .1:
            fail("a", "quadratic coefficient must satisfy |a| >= 0.1")
        domain = config["domain"]
        if not isinstance(domain,list) or len(domain)!=2:
            fail("domain","two bounds expected")
        lo,hi = (number(x,-10,10,"domain") for x in domain)
        if lo >= hi or hi-lo < .1:
            fail("domain","increasing domain required")
        return bounds
    if kind == "triangle":
        closed(config, ("points",), "config")
        closed(config["points"],POINTS,"points")
        for name in POINTS:
            xy=config["points"][name]
            if not isinstance(xy,list) or len(xy)!=2:
                fail(name,"two coordinates expected")
            for v in xy: number(v,-10,10,name)
        return {name+"."+axis: [-10,10] for name in POINTS for axis in ("x","y")}
    fail("kind","unsupported scientific kind")


def read_field(kind, config, name):
    if kind == "circuit":
        return next(c["value"] for c in config["components"] if c["id"]+".value"==name)
    if kind == "function":
        return config["parameters"][name]
    point, axis = name.split(".")
    return config["points"][point][0 if axis=="x" else 1]


def write_field(kind, config, name, value):
    if kind == "circuit":
        next(c for c in config["components"] if c["id"]+".value"==name)["value"]=value
    elif kind == "function":
        config["parameters"][name]=value
    else:
        point,axis=name.split(".")
        config["points"][point][0 if axis=="x" else 1]=value


def validate(component):
    closed(component, ("schema","id","kind","mode","title","prompt","config","controls"), "component")
    if component["schema"] != VERSION or component["mode"] not in MODES:
        fail("component","unsupported schema or mode")
    identifier(component["id"],"id")
    bounded_text(component["title"],"title")
    bounded_text(component["prompt"],"prompt",1000)
    kind, config = component["kind"],component["config"]
    bounds=fields_for(kind,config)
    controls=component["controls"]
    if not isinstance(controls,list) or len(controls)>12:
        fail("controls","at most twelve controls")
    if component["mode"]=="demonstration" and controls:
        fail("controls","demonstrations are read-only")
    seen=set()
    for c in controls:
        closed(c,("field","min","max","step"),"control")
        name=c["field"]
        if not isinstance(name,str) or name not in bounds or name in seen:
            fail("control.field","unknown or duplicate control")
        seen.add(name)
        low,high=bounds[name]
        lo=number(c["min"],low,high,name+".min")
        hi=number(c["max"],low,high,name+".max")
        step=number(c["step"],1e-9,high-low,name+".step")
        value=read_field(kind,config,name)
        if lo>=hi or step>hi-lo or not lo<=value<=hi:
            fail("control","invalid interval or initial value")
        if (hi-lo)/step>10000 or not math.isclose((value-lo)/step,round((value-lo)/step),abs_tol=1e-7,rel_tol=0):
            fail("control","initial value must lie on a bounded step grid")
        if kind=="function" and name=="a" and config["model"]=="quadratic" and lo<.1 and hi>-.1:
            fail("control","quadratic slider cannot cross zero")
    return component


def resolve(component, overrides=None):
    validate(component)
    result=deepcopy(component)
    overrides={} if overrides is None else overrides
    if type(overrides) is not dict:
        fail("overrides","object required")
    controls={c["field"]:c for c in component["controls"]}
    for field,value in overrides.items():
        if field not in controls: fail("overrides","field not editable")
        c=controls[field]
        v=number(value,c["min"],c["max"],field)
        ticks=(v-c["min"])/c["step"]
        if not math.isclose(ticks,round(ticks),abs_tol=1e-7,rel_tol=0):
            fail(field,"value must follow the declared step")
        write_field(result["kind"],result["config"],field,v)
    return validate(result)


def catalogue():
    return {"schema":VERSION,"modes":list(MODES),"kinds":["circuit","function","triangle"],
            "symbols":deepcopy(SYMBOLS),"function_models":deepcopy(FUNCTIONS),
            "limitations":["single ideal DC series loop R/RL/RC/RLC", "RLC steady state only",
                           "quadratic and exponential functions", "2D triangles"],
            "renderer_status":"preview_only"}
