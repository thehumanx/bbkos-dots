"""Where the stage rail's body sits on any edge, full length or hugging (modules/stage/RailGeometry.js), run under node."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

GEO = Path(__file__).resolve().parents[2] / "dotfiles/quickshell/.config/quickshell/modules/stage/RailGeometry.js"


def js(expr):
    src = GEO.read_text().replace(".pragma library", "", 1)
    out = subprocess.run(["node", "-e", src + "\nconsole.log(JSON.stringify(" + expr + "))"],
                         capture_output=True, text=True, timeout=10)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class RailGeometryTest(unittest.TestCase):
    def test_full_length_side_rail_fills_the_window_less_the_float(self):
        self.assertEqual(js('body({edge:"left",hug:false,align:"centre",float:6,thickness:100,windowLength:1095,contentLength:300,px:1})'),
                         {"x": 6, "y": 6, "width": 100, "height": 1083})

    def test_reach_moves_the_body_only_when_the_window_grows_away_from_its_edge(self):
        base = 'hug:false,align:"start",float:2,thickness:100,windowLength:1000,contentLength:300,px:1,reach:6'
        self.assertEqual([js(f'body({{edge:"{e}",{base}}})')[k] for e, k in (("left", "x"), ("top", "y"), ("right", "x"), ("bottom", "y"))],
                         [2, 2, 6, 6])

    def test_join_edge_is_the_window_content_on_whole_pixels(self):
        base = 'thickness:102,reach:6,margin:4,border:1'
        self.assertEqual(js(f'joinEdge({{edge:"left",scale:1,{base}}})'), 107)
        self.assertEqual(js(f'joinEdge({{edge:"right",scale:1,{base}}})'), 1)
        self.assertAlmostEqual(js(f'joinEdge({{edge:"top",scale:16/15,{base}}})') * 16 / 15, 114)

    def test_reach_makes_the_window_whole_in_physical_pixels(self):
        self.assertEqual([js(f'reachFor({{thickness:102,least:6,scale:{s}}})') for s in ("16/15", "1", "1.25", "1.6")], [18, 6, 6, 8])

    def test_join_window_is_the_one_beside_the_card(self):
        w = '[{address:"a",rect:{x:.1,y:0,width:.4,height:.5}},{address:"b",rect:{x:.1,y:.5,width:.4,height:.5}},{address:"c",rect:{x:.5,y:0,width:.5,height:1}}]'
        f = '{x:0,y:0,width:1000,height:1000}'
        pick = lambda edge, a, b: js(f'joinWindow({{edge:"{edge}",windows:{w},frame:{f},from:{a},to:{b}}})')["address"]
        self.assertEqual([pick("left", 100, 180), pick("left", 600, 680), pick("left", 470, 550)], ["a", "b", "b"])
        self.assertEqual(pick("right", 100, 180), "c")
        self.assertEqual([pick("top", 200, 280), pick("top", 700, 780), pick("bottom", 200, 280)], ["a", "c", "b"])
        over = w.replace('address:"c",', 'address:"c",covers:true,')
        self.assertEqual(js(f'joinWindow({{edge:"left",windows:{over},frame:{f},from:100,to:180}})')["address"], "c")
        self.assertIsNone(js(f'joinWindow({{edge:"left",windows:[],frame:{f},from:0,to:9}})'))

    def test_hug_aligns_start_centre_end_on_a_bottom_rail(self):
        base = 'edge:"bottom",hug:true,float:0,thickness:100,windowLength:1800,contentLength:400,px:1'
        self.assertEqual(js(f'body({{{base},align:"start"}})')["x"], 0)
        self.assertEqual(js(f'body({{{base},align:"centre"}})')["x"], 700)
        self.assertEqual(js(f'body({{{base},align:"end"}})')["x"], 1400)
        self.assertEqual(js(f'body({{{base},align:"end"}})')["y"], 0)

    def test_hug_never_exceeds_the_edge(self):
        self.assertEqual(js('body({edge:"right",hug:true,align:"end",float:8,thickness:100,windowLength:1000,contentLength:5000,px:1})')["height"], 984)

    def test_grid_snaps_to_whole_physical_pixels(self):
        b = js('body({edge:"top",hug:true,align:"centre",float:0,thickness:105,windowLength:1800,contentLength:401,px:0.9375})')
        for v in b.values():
            self.assertAlmostEqual(v / 0.9375, round(v / 0.9375), places=6)

    def test_window_origin_on_the_bar_edge_and_beside_it(self):
        self.assertEqual(js('windowOrigin({edge:"top",screenWidth:1800,screenHeight:1125,windowThickness:100,barPosition:"top",barInset:30})'), {"x": 0, "y": 30})
        self.assertEqual(js('windowOrigin({edge:"right",screenWidth:1800,screenHeight:1125,windowThickness:100,barPosition:"top",barInset:30})'), {"x": 1700, "y": 30})

    def test_window_origin_without_reserve(self):
        self.assertEqual(js('windowMargins({edge:"bottom",reserve:false,barPosition:"bottom",barInset:30,gridPad:0})'), {"top": 0, "bottom": 30, "left": 0, "right": 0})
        self.assertEqual(js('windowMargins({edge:"right",reserve:true,barPosition:"right",barInset:30,gridPad:1})'), {"top": 0, "bottom": 0, "left": 0, "right": 1})

    def test_margins_match_todays_left_rail(self):
        # today's Stage.qml: a reserving left rail under a top bar keeps gridPad from it; not reserving it keeps the bar's inset
        self.assertEqual(js('windowMargins({edge:"left",reserve:true,barPosition:"top",barInset:30,gridPad:1})'), {"top": 1, "bottom": 0, "left": 0, "right": 0})
        self.assertEqual(js('windowMargins({edge:"left",reserve:false,barPosition:"right",barInset:30,gridPad:0})'), {"top": 0, "bottom": 0, "left": 0, "right": 0})

    def test_screen_at(self):
        # The owner's two monitors: the external one above, its logical size not the laptop's.
        two = '[{name:"eDP-1",x:0,y:0,width:1800,height:1125},{name:"HDMI-A-1",x:0,y:-1080,width:1920,height:1080}]'
        self.assertEqual(js(f'[screenAt({two},300,-1),screenAt({two},300,0),screenAt({two},1850,10)]'), ["HDMI-A-1", "eDP-1", ""])

    def test_a_scrolling_rail_does_not_take_a_card_drag(self):
        # A rail with more cards than fit scrolls, and its Flickable took every drag that was not straight across (measured
        # 2026-12-28 with a plain Flickable and MouseArea). No pointer can be injected here, so this only pins the property.
        card = (GEO.parent / "StageCard.qml").read_text()
        self.assertEqual(card.count("MouseArea {"), 2)
        self.assertEqual(card.count("preventStealing: true"), 2)


if __name__ == "__main__":
    unittest.main()
