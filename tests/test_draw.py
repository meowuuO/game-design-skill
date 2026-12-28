import importlib.util
import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

base=Path(__file__).resolve().parents[1]/'game-design'
spec=importlib.util.spec_from_file_location('draw',base/'scripts/draw.py')
draw=importlib.util.module_from_spec(spec)
spec.loader.exec_module(draw)


class DiagramTests(unittest.TestCase):
    def load(self,name):
        return json.loads((base/'assets/diagrams'/f'{name}.json').read_text(encoding='utf8'))

    def test_graphs(self):
        for kind in ('flow','loop','state','sequence'):
            d=self.load(kind)
            svg,src=draw.render(d)
            tree=ET.fromstring(svg)
            self.assertEqual(len(tree.findall('.//*[@marker-end]')),len(d['edges']))
            self.assertEqual(src.count('->>')+src.count('-->'),len(d['edges']))
            for a,b,t in d['edges']:
                if t:
                    self.assertIn(t,list(tree.itertext()))
                    self.assertIn(t,src)

    def test_escape(self):
        d=self.load('flow')
        d['nodes'][0][1]='A & B < C'
        svg,src=draw.render(d)
        self.assertIn('A & B < C',list(ET.fromstring(svg).itertext()))
        self.assertNotIn('< C',src)

    def test_invalid(self):
        for edge in [['a','z',''],['a','c',''],['a','d','']]:
            d=self.load('flow')
            d['edges'].append(edge)
            with self.assertRaises(ValueError):
                draw.render(d)
        d=self.load('loop')
        d['edges'].pop()
        with self.assertRaises(ValueError):
            draw.render(d)
