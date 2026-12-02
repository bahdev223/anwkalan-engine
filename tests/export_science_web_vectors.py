"""Generate cross-language reference vectors; stdout is JSON, no secrets or live data."""
import itertools
import json
from anwkalan_engine.science import compile_component

def component(kind,config,controls):
    return {"schema":"kll.science.component.v1","id":"parity_"+kind,"kind":kind,"mode":"exploration","title":"Parité scientifique","prompt":"Observer et comparer.","config":config,"controls":controls}
def control(field,lo,hi,step):return {"field":field,"min":lo,"max":hi,"step":step}
def circuit(kinds):
    values={"dc_source":6,"resistor":30,"inductor":.4,"capacitor":.0001}
    ids={"dc_source":"G1","resistor":"R1","inductor":"L1","capacitor":"C1"}
    items=[{"id":ids[k],"type":k,"value":values[k]} for k in kinds]
    connections=[["G1.positive",items[1]["id"]+".a"]]
    connections.extend([a["id"]+".b",b["id"]+".a"] for a,b in zip(items[1:],items[2:]))
    connections.append([items[-1]["id"]+".b","G1.negative"])
    controls=[control("G1.value",2,12,2),control("R1.value",10,60,5)]
    if "inductor" in kinds:controls.append(control("L1.value",.1,1,.1))
    if "capacitor" in kinds:controls.append(control("C1.value",.00005,.0003,.00005))
    return component("circuit",{"components":items,"connections":connections},controls)
cases=[circuit(["dc_source","resistor"])]
cases += [circuit(["dc_source","resistor"]+list(t)) for t in (("inductor",),("capacitor",),("inductor","capacitor"))]
cases += [component("function",{"model":"quadratic","parameters":{"a":1,"b":-2,"c":0},"domain":[-5,5]},[control("a",.5,3,.5),control("b",-6,6,1),control("c",-4,4,1)]),
component("function",{"model":"exponential","parameters":{"a":2,"k":0},"domain":[-4,4]},[control("a",1,5,1),control("k",-1,1,.5)]),
component("triangle",{"points":{"A":[0,0],"B":[3,0],"C":[0,4]}},[control("B.x",0,6,1),control("C.y",0,6,1)])]
def export():
    output=[]
    for case in cases:
        initial=compile_component(case)
        controls=case["controls"]
        vectors=[]
        for vals in itertools.product(*[[c["min"],c["max"]] for c in controls]):
            overrides=dict(zip([c["field"] for c in controls],vals))
            expected=compile_component(case,overrides)
            vectors.append({"overrides":overrides,"expected":{"metrics":expected["metrics"],"curves":expected["curves"],"scene":expected["scene"]}})
        vectors.append({"overrides":{},"expected":{"metrics":initial["metrics"],"curves":initial["curves"],"scene":initial["scene"]}})
        output.append({"initial":initial,"vectors":vectors})
    return output
if __name__=="__main__": print(json.dumps(export(),allow_nan=False,separators=(",",":")))
