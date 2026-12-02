"""Deterministic compiler and private metric evaluator for KLL science."""
from math import exp, expm1, hypot, sqrt, isclose
from .contract import VERSION, SYMBOLS, circuit_order, resolve, fail, closed, number, catalogue, validate


def metric(value,unit):
    return {"value":value,"unit":unit}


def samples(lo,hi,fn,count=120):
    return [[lo+(hi-lo)*i/count,fn(lo+(hi-lo)*i/count)] for i in range(count+1)]


def circuit(config):
    source,ordered=circuit_order(config)
    vals={item["type"]:item["value"] for item,_,_ in ordered}
    u,r=source["value"],vals["resistor"]
    l,c=vals.get("inductor"),vals.get("capacitor")
    # Semantic symbol IR: the browser may draw it without evaluating user code.
    source_id=source["id"]
    terminals={source_id+".positive":[60,70],source_id+".negative":[60,230]}
    symbols=[{"id":source_id,"type":"dc_source","value":u,"unit":"V","orientation":"vertical",
              "x":60,"y":150,"ports":{"positive":[60,70],"negative":[60,230]}}]
    n=len(ordered)
    for i,(item,entry,exit_) in enumerate(ordered):
        x=140+(i+.5)*(420/n)
        pins={entry:[x-45,70],exit_:[x+45,70]}
        terminals.update({item["id"]+"."+k:v for k,v in pins.items()})
        symbols.append({"id":item["id"],"type":item["type"],"value":item["value"],"unit":SYMBOLS[item["type"]]["unit"],
                        "orientation":"horizontal","x":x,"y":70,"ports":pins})
    wires=[]
    for a,b in config["connections"]:
        p,q=terminals[a],terminals[b]
        if source_id+".negative" in (a,b):
            other=q if a==source_id+".negative" else p
            path=[[60,230],[600,230],[600,70],other]
            if b==source_id+".negative":path.reverse()
        else:path=[p,q]
        wires.append({"from":a,"to":b,"points":path})
    metrics={"voltage":metric(u,"V"),"resistance":metric(r,"ohm"),
             "steady_current":metric(0 if c else u/r,"A")}
    curves=[]
    if l and not c:
        tau=l/r
        metrics.update(time_constant=metric(tau,"s"),current_at_tau=metric(u/r*(1-exp(-1)),"A"))
        curves=[{"name":"current","x_unit":"s","y_unit":"A","points":samples(0,5*tau,lambda t:-u/r*expm1(-t/tau))}]
    elif c and not l:
        tau=r*c
        metrics.update(time_constant=metric(tau,"s"),initial_current=metric(u/r,"A"),final_capacitor_voltage=metric(u,"V"))
        curves=[{"name":"current","x_unit":"s","y_unit":"A","points":samples(0,5*tau,lambda t:u/r*exp(-t/tau))},
                {"name":"capacitor_voltage","x_unit":"s","y_unit":"V","points":samples(0,5*tau,lambda t:-u*expm1(-t/tau))}]
    elif not c and not l:
        metrics["power"]=metric(u*u/r,"W")
    else:
        metrics["final_capacitor_voltage"]=metric(u,"V")
    return {"scene":{"kind":"circuit","width":640,"height":280,"symbols":symbols,"wires":wires},
            "metrics":metrics,"curves":curves,
            "assumptions":"Ideal DC series circuit; zero initial current/charge for RL/RC; RLC steady state only."}


def function(config):
    model,p=config["model"],config["parameters"]
    lo,hi=config["domain"]
    if model=="quadratic":
        a,b,c=p["a"],p["b"],p["c"]
        fn=lambda x:a*x*x+b*x+c
        xv=-b/(2*a)
        metrics={"vertex_x":metric(xv,"1"),"vertex_y":metric(fn(xv),"1"),"discriminant":metric(b*b-4*a*c,"1")}
    else:
        a,k=p["a"],p["k"]
        fn=lambda x:a*exp(k*x)
        metrics={"initial_value":metric(a,"1"),"unit_factor":metric(exp(k),"1")}
    metrics["left_value"]=metric(fn(lo),"1")
    metrics["right_value"]=metric(fn(hi),"1")
    curves=[{"name":model,"x_unit":"1","y_unit":"1","points":samples(lo,hi,fn)}]
    return {"scene":{"kind":"plot","width":640,"height":360},"metrics":metrics,"curves":curves,
            "assumptions":"Real-valued registered function; fixed finite plotting domain."}


def triangle(config):
    a,b,c=[config["points"][k] for k in ("A","B","C")]
    distance=lambda p,q:hypot(p[0]-q[0],p[1]-q[1])
    ab,bc,ca=distance(a,b),distance(b,c),distance(c,a)
    area=abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2
    metrics={"area":metric(area,"unit²"),"perimeter":metric(ab+bc+ca,"unit"),
             "AB":metric(ab,"unit"),"BC":metric(bc,"unit"),"CA":metric(ca,"unit")}
    return {"scene":{"kind":"triangle","width":640,"height":360,"points":config["points"],"degenerate":area<1e-9},
            "metrics":metrics,"curves":[],"assumptions":"Euclidean plane; degenerate configurations are permitted and explicitly flagged."}


COMPILERS={"circuit":circuit,"function":function,"triangle":triangle}


def compile_component(component, overrides=None):
    effective=resolve(component,overrides)
    result=COMPILERS[effective["kind"]](effective["config"])
    # No targets, rubrics, identity, credentials or arbitrary code in this IR.
    return {"schema":"kll.science.ir.v1","component_id":effective["id"],"kind":effective["kind"],
            "mode":effective["mode"],"title":effective["title"],"prompt":effective["prompt"],
            "controls":effective["controls"],"config":effective["config"],**result}


def grade_component(component, submitted_parameters, private_rubric):
    """Internal server function only. Never accept the rubric or canonical component from a learner."""
    validate(component)
    if component["mode"] not in ("exercise","assessment","exam","remediation"):
        fail("mode","this component is not gradable")
    if type(submitted_parameters) is not dict or set(submitted_parameters)!={c["field"] for c in component["controls"]}:
        fail("submission","all and only editable parameters must be submitted")
    calculated=compile_component(component,submitted_parameters)["metrics"]
    if not isinstance(private_rubric,list) or not 1<=len(private_rubric)<=12:
        fail("rubric","1–12 criteria required")
    seen=set();score=0.;maximum=0.;details=[]
    for criterion in private_rubric:
        closed(criterion,("metric","target","unit","abs_tolerance","points"),"criterion")
        name=criterion["metric"]
        if not isinstance(name,str) or name not in calculated or name in seen:
            fail("criterion","unknown or duplicate metric")
        seen.add(name)
        actual=calculated[name]
        if criterion["unit"]!=actual["unit"]:
            fail("criterion.unit","incompatible unit")
        target=number(criterion["target"],-1e12,1e12,"target")
        tolerance=number(criterion["abs_tolerance"],0,1e9,"abs_tolerance")
        points=number(criterion["points"],.001,100,"points")
        correct=isclose(actual["value"],target,abs_tol=tolerance,rel_tol=0)
        score+=points if correct else 0;maximum+=points
        details.append({"metric":name,"correct":correct})
    return {"score":score,"max_score":maximum,"criteria":details,"evidence":"parameter_configuration",
            "official_grade":False}
