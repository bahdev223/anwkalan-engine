import copy
import json
import math
from pathlib import Path
import unittest
from xml.etree import ElementTree

from anwkalan_engine.science import ScienceContractError, catalogue, compile_component, grade_component, render_svg, validate

ROOT=Path(__file__).resolve().parents[1]/"specifications/kll/science/v1"
def fixture():
    return json.loads((ROOT/"fixtures/rl.component.json").read_text())
def rubric():
    return json.loads((ROOT/"fixtures/rl.private-rubric.json").read_text())
def make(kind, config, controls=(), mode="exploration"):
    return {"schema":"kll.science.component.v1","id":"demo","kind":kind,"mode":mode,"title":"Démo","prompt":"Observer", "config":config,"controls":list(controls)}

class ScienceTests(unittest.TestCase):
    def assert_invalid(self, change):
        d=fixture();change(d)
        with self.assertRaises(ScienceContractError): compile_component(d)

    def test_rl_layout_and_values(self):
        d=fixture()
        result=compile_component(d,{"R1.value":20,"L1.value":.8})
        self.assertAlmostEqual(result["metrics"]["steady_current"]["value"],.3)
        self.assertAlmostEqual(result["metrics"]["time_constant"]["value"],.04)
        self.assertEqual([s["type"] for s in result["scene"]["symbols"]],["dc_source","resistor","inductor"])
        self.assertEqual(len(result["scene"]["wires"]),3)
        self.assertEqual(result["curves"][0]["points"][0],[0,0])
        self.assertAlmostEqual(result["curves"][0]["points"][-1][1],.3*(1-math.exp(-5)))
        self.assertEqual(d["config"]["components"][1]["value"],30)
        ElementTree.fromstring(render_svg(result))

    def test_reorder_and_flip_passive(self):
        d=fixture();d["config"]["components"].reverse()
        d["config"]["connections"]=[["L1.a","G1.negative"],["R1.a","L1.b"],["R1.b","G1.positive"]]
        scene=compile_component(d)["scene"]
        self.assertEqual(scene["symbols"][1]["id"],"R1")
        self.assertLess(scene["symbols"][1]["ports"]["b"][0],scene["symbols"][1]["ports"]["a"][0])

    def test_r_rc_rlc(self):
        d=fixture();d["controls"]=[]
        d["config"]["components"].pop();d["config"]["connections"]=[["G1.positive","R1.a"],["R1.b","G1.negative"]]
        self.assertAlmostEqual(compile_component(d)["metrics"]["power"]["value"],1.2)
        d["config"]["components"].append({"id":"C1","type":"capacitor","value":.0001})
        d["config"]["connections"]=[["G1.positive","R1.a"],["R1.b","C1.a"],["C1.b","G1.negative"]]
        rc=compile_component(d);self.assertAlmostEqual(rc["metrics"]["time_constant"]["value"],.003)
        self.assertEqual(rc["metrics"]["steady_current"]["value"],0)
        self.assertEqual(len(rc["curves"]),2)
        d["config"]["components"].append({"id":"L1","type":"inductor","value":.4})
        d["config"]["connections"]=[["G1.positive","R1.a"],["R1.b","C1.a"],["C1.b","L1.a"],["L1.b","G1.negative"]]
        rlc=compile_component(d);self.assertEqual(rlc["curves"],[])
        self.assertEqual(rlc["metrics"]["steady_current"]["value"],0)
        ElementTree.fromstring(render_svg(rlc))

    def test_private_grading(self):
        d=fixture()
        self.assertEqual(grade_component(d,{"R1.value":20,"L1.value":.8},rubric())["score"],10)
        self.assertEqual(grade_component(d,{"R1.value":30,"L1.value":.4},rubric())["score"],0)
        self.assertEqual(grade_component(d,{"R1.value":20,"L1.value":.4},rubric())["score"],5)
        for forged in ({"R1.value":20},{"R1.value":20,"L1.value":.8,"score":10},{"R1.value":20,"L1.value":.85}):
            with self.assertRaises(ScienceContractError): grade_component(d,forged,rubric())
        public=compile_component(d)
        self.assertNotIn("rubric",public)
        self.assertNotIn("target",public)
        self.assertNotIn("score",public)
        bad=rubric();bad[0]["unit"]="mA"
        with self.assertRaises(ScienceContractError): grade_component(d,{"R1.value":20,"L1.value":.8},bad)

    def test_invalid_contracts(self):
        cases=[
            lambda d:d.update({"schema":"future.v2"}),
            lambda d:d.update({"javascript":"alert(1)"}),
            lambda d:d["config"]["components"][0].update({"value":False}),
            lambda d:d["config"]["components"][1].update({"value":0}),
            lambda d:d["config"]["components"][2].update({"value":float("nan")}),
            lambda d:d["config"]["components"][2].update({"id":"R1"}),
            lambda d:d["config"]["connections"][0].__setitem__(1,"R1.z"),
            lambda d:d["config"]["connections"][1].__setitem__(0,"R1.a"),
            lambda d:d["config"]["connections"].pop(),
            lambda d:d["config"]["components"][2].update({"type":"motor"}),
            lambda d:d["controls"].append(d["controls"][0]),
            lambda d:d["controls"][0].update({"step":7}),
            lambda d:d.update({"mode":"demonstration"}),
            lambda d:d["controls"][0].update({"max":10001}),
        ]
        for i,change in enumerate(cases):
            with self.subTest(i=i):self.assert_invalid(change)

    def test_disconnected_loop(self):
        d=fixture();d["controls"]=[]
        d["config"]["components"].append({"id":"C1","type":"capacitor","value":.0001})
        d["config"]["connections"]=[["G1.positive","R1.a"],["R1.b","G1.negative"],["L1.a","C1.a"],["L1.b","C1.b"]]
        with self.assertRaises(ScienceContractError):compile_component(d)

    def test_function_and_triangle(self):
        q=make("function",{"model":"quadratic","parameters":{"a":1,"b":-4,"c":3},"domain":[-5,5]},
               [{"field":"b","min":-6,"max":6,"step":1}])
        r=compile_component(q);self.assertEqual(r["metrics"]["vertex_x"]["value"],2)
        self.assertEqual(r["metrics"]["vertex_y"]["value"],-1)
        self.assertEqual(compile_component(q,{"b":0})["metrics"]["vertex_x"]["value"],0)
        ElementTree.fromstring(render_svg(r))
        q["controls"]=[{"field":"a","min":-1,"max":2,"step":1}]
        with self.assertRaises(ScienceContractError):compile_component(q)
        e=make("function",{"model":"exponential","parameters":{"a":2,"k":0},"domain":[-5,5]})
        self.assertEqual(compile_component(e)["metrics"]["right_value"]["value"],2)
        t=make("triangle",{"points":{"A":[0,0],"B":[3,0],"C":[0,4]}})
        r=compile_component(t);self.assertEqual(r["metrics"]["area"]["value"],6)
        self.assertEqual(r["metrics"]["perimeter"]["value"],12)
        ElementTree.fromstring(render_svg(r))
        t["config"]["points"]["C"]=[1,0]
        self.assertTrue(compile_component(t)["scene"]["degenerate"])

    def test_schema_and_output_safety(self):
        from jsonschema import Draft202012Validator
        schema=json.loads((ROOT/"schema.json").read_text())
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(fixture())
        d=fixture();d["title"]="<script>alert(1)</script>"
        svg=render_svg(compile_component(d))
        self.assertNotIn("<script>",svg)
        ElementTree.fromstring(svg)
        self.assertEqual(catalogue()["renderer_status"],"preview_only")

if __name__=="__main__":unittest.main()
