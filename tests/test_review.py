import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'game-design/scripts'))
from review import main, load
from playtest import summarize


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out=Path(tmp.name)/'结果'
        self.example=root/'tests/fixtures/解谜试玩'
        self.current=self.example/'验收.json'
        self.cmd=[self.current,'--events',self.example/'事件.csv','--mapping',self.example/'映射.json']

    def run_cli(self,code,*args):
        with contextlib.redirect_stdout(io.StringIO()) as log:
            result=main([str(x) for x in (*args,'--out',self.out)])
        self.assertEqual(result,code,log.getvalue())
        if code==2:
            return
        self.assertTrue((self.out/'结论.md').is_file())
        self.book=load(self.out/'复核.xlsx')
        self.report=load(self.out/'结果.json')

    def save(self,name,data):
        path=self.out.parent/name
        path.write_text(json.dumps(data),'utf8')
        return path

    def test_events(self):
        self.run_cli(0,*self.cmd)
        self.assertEqual([r['win_rate'] for r in self.book['试玩分组']],[0.5,1,None])
        self.assertEqual(len(self.book['局次索引']),5)
        self.assertEqual(self.book['验收清单'][0]['原状态'],'待实测')

    def test_preserves_output(self):
        self.out.mkdir()
        f=self.out/'结果.json'
        f.write_text('preserve')
        self.run_cli(2,self.current)
        self.assertEqual(f.read_text(),'preserve')

    def test_incomplete_case(self):
        data=load(self.current)
        data['验收'][0]['预期']=''
        data['验收'][0]['规则']='R9'
        self.run_cli(1,self.save('gap.json',data))
        self.assertEqual(self.report['coverage']['missing'],['R1'])
        self.assertEqual(len(self.book['待核对']),3)

    def test_old_rules(self):
        data=load(self.current)
        data['规则清单'][0]['摘要']='旧描述'
        del data['验收']
        old=self.save('old.json',data)
        self.run_cli(2,self.current,'--old',old)
        self.assertFalse(self.out.exists())
        self.run_cli(0,self.current,'--old',old,'--reuse-cases')
        self.assertEqual(self.report['reasons'],{'T01':['规则 R1']})
        self.assertEqual(self.book['版本差异'][0]['旧值'],'旧描述')

    def test_no_substitution(self):
        self.run_cli(2,self.current,'--old',self.current,'--reuse-cases')
        self.assertFalse(self.out.exists())

    def test_duplicate_mapping(self):
        spec=load(self.example/'映射.json')
        spec['fields']['session']=spec['fields']['time']
        with self.assertRaises(ValueError):
            summarize([{}],spec)

    def test_config_explanation(self):
        p=root/'tests/fixtures/商店促销'
        self.run_cli(0,p/'新.json','--old',p/'旧.json','--schema',p/'字段.json')
        self.assertEqual(list(self.report['reasons']),['T01','T02','T03'])
        self.assertEqual(self.book['版本差异'][0]['新值'],4)
        self.assertIn('折扣门槛',self.book['验收清单'][0]['复核原因'])

    def test_event_index(self):
        self.run_cli(0,*self.cmd)
        row=self.book['事件定位'][0]
        self.assertEqual((row['阶段'],row['起始行'],row['结束行']),('机关',2,4))
        self.assertEqual((row['事件'],row['次数']),('进入',1))
