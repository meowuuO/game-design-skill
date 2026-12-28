import json
import sys
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'game-design/scripts'))
from tempfile import TemporaryDirectory
from tables import load, write
from regression import compare
from playtest import summarize


class ImpactTests(unittest.TestCase):
    def setUp(self):
        p=root/'tests/fixtures/补签变更'
        self.a,self.b=load(p/'旧.json'),load(p/'新.json')

    def test_shared_rule(self):
        r=compare(self.a,self.b)
        self.assertEqual(r['rerun'],['T03','T04','T06'])
        self.assertEqual(r['unchanged_cases_to_review'],r['rerun'])

    def test_reassigned_case(self):
        self.b['验收'][2]['规则']='R1'
        r=compare(self.a,self.b)
        self.assertIn('T03',r['rerun'])
        self.assertEqual(r['removed_or_unlinked'],['T03'])

    def test_remove_rule(self):
        self.b['规则清单'].pop()
        r=compare(self.a,self.b)
        self.assertFalse(r['coverage']['ok'])
        self.assertEqual(r['changes'][1]['kind'],'removed')

    def test_missing(self):
        self.b['规则清单'].append({'规则':'R4','摘要':'补偿'})
        self.assertEqual(compare(self.a,self.b)['coverage']['missing'],['R4'])

    def test_order(self):
        self.a['验收'].reverse()
        self.assertEqual(compare(self.a,self.a)['rerun'],[])

    def test_edited_case(self):
        self.b['验收'][2]['预期']='拒绝操作'
        self.assertNotIn('T03',compare(self.a,self.b)['unchanged_cases_to_review'])


class CompositionTests(unittest.TestCase):
    def setUp(self):
        path=root/'tests/fixtures/商店促销'
        self.a,self.b,self.schema=[load(path/(name+'.json')) for name in ['旧','新','字段']]

    def result(self):
        return compare(self.a,self.b,schema=self.schema)

    def test_config_only(self):
        r=self.result()
        self.assertEqual(r['changes'],[])
        self.assertEqual(r['rerun'],['T01','T02','T03'])
        self.assertEqual(r['config_changes'][0]['key'],'折扣门槛')
        self.assertEqual(compare(self.a,self.b)['uncompared_tables'],['促销参数'])

    def test_excel_roundtrip(self):
        with TemporaryDirectory() as tmp:
            out=Path(tmp)/'新版.xlsx'
            write(self.b,out)
            self.assertEqual(compare(self.a,load(out),schema=self.schema),self.result())

    def test_old_and_new_links(self):
        self.b['促销参数'][0]['规则']='R2'
        self.assertEqual(self.result()['rerun'],['T01','T02','T03','T04'])

    def test_no_mapping(self):
        del self.schema['促销参数']['fields']['规则']
        r=self.result()
        self.assertEqual(r['unchecked_fields'],{'促销参数':['规则']})
        self.assertEqual(r['config_changes'][0]['missing_links'],['before','after'])

    def test_bad_config(self):
        self.b['促销参数'][0]['数值']=0
        with self.assertRaisesRegex(ValueError,'新版.*数值'):
            self.result()

    def test_deleted_row(self):
        self.a['促销参数'][0]['数值']=4
        self.b['促销参数'].pop()
        self.assertEqual(self.result()['rerun'],['T03','T04'])


class EventTests(unittest.TestCase):
    def setUp(self):
        p=root/'tests/fixtures/解谜试玩'
        self.rows=load(p/'事件.csv')['事件']
        self.spec=load(p/'映射.json')

    def test_groups(self):
        r=summarize(self.rows,self.spec)
        self.assertEqual([g['win_rate'] for g in r['groups']],[.5,1,None])
        self.assertEqual(r['groups'][0]['median_completed_seconds'],10)
        self.assertEqual(len(r['runs'][0]['segments']),2)

    def test_backwards(self):
        self.rows[3]['毫秒']='1'
        with self.assertRaises(ValueError):summarize(self.rows,self.spec)

    def test_wrong_end(self):
        self.spec['end']['重置']='loss'
        with self.assertRaises(ValueError):summarize(self.rows,self.spec)

    def test_bad_header(self):
        self.spec['fields']['time']='不存在'
        with self.assertRaises(ValueError):summarize(self.rows,self.spec)

    def test_unmapped(self):
        del self.spec['fields']['mode']
        result=summarize(self.rows[:5],self.spec)
        self.assertEqual(result['unmapped'],['mode'])
        self.assertEqual(result['groups'][0]['mode'],'unknown')
