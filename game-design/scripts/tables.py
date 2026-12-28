"""Data-only schemas. No evaluation of workbook formulas or user expressions."""
import argparse,csv,json,math,re,sys
from pathlib import Path
from collections import Counter

def load(p):
    if p.suffix.lower()=='.json':
        obj=json.loads(p.read_text(encoding='utf-8-sig'))
        return obj if isinstance(obj,dict) else {p.stem:obj}
    if p.suffix.lower()=='.csv':
        with p.open(encoding='utf-8-sig',newline='') as f:return {p.stem:records(csv.reader(f,strict=True))}
    if p.suffix.lower()!='.xlsx':raise ValueError('需要 xlsx、csv 或 json')
    import openpyxl
    b=openpyxl.load_workbook(p,read_only=True,data_only=False,keep_links=False)
    try:
        out={}
        for ws in b:
            def plain():
                for row in ws.rows:
                    for c in row:
                        if c.data_type in ('f','e'):raise ValueError(f'{ws.title} {c.coordinate} 需要常量')
                    yield [c.value for c in row]
            out[ws.title]=records(plain())
        return out
    finally:b.close()

def records(rows):
    head=next(rows,[])
    if not head or not all(isinstance(h,str) and h.strip() for h in head) or len(set(head))!=len(head):
        raise ValueError('表头缺失、重复或为空')
    result=[]
    for i,row in enumerate(rows,2):
        if len(row)!=len(head):raise ValueError(f'第 {i} 行列数与表头不符')
        result.append(dict(zip(head,row)))
    return result

def scalar(v,t):
    if t=='str' and isinstance(v,str):return v
    if t=='int' and (type(v)==int or isinstance(v,str) and re.fullmatch(r'[+-]?[0-9]+',v)):return int(v)
    if t=='float' and type(v) in (str,int,float) and math.isfinite(float(v)):return float(v)
    if t=='bool':
        if type(v)==bool:return v
        if isinstance(v,str) and v.lower() in ('true','false'):return v.lower()=='true'
    raise ValueError(t)

def check(schema,data):
    if not isinstance(schema,dict) or not schema:raise ValueError('空规则')
    errors=[];refs=[];out={}
    for name,s in schema.items():
        if set(s)-{'key','fields','rows'}:raise ValueError(f'{name} 存在未知表规则')
        key=s['key'];fields=s['fields']
        if key not in fields:raise ValueError('主键未声明 '+key)
        rows=data.get(name)
        if not isinstance(rows,list) or not rows:errors.append(f'{name} 缺表或无数据');continue
        if 'rows' in s and len(rows)!=s['rows']:errors.append(f"{name} 预期 {s['rows']} 行，实际 {len(rows)}")
        seen={f:set() for f in fields}
        out[name]=[]
        for i,row in enumerate(rows,2):
            if not isinstance(row,dict):raise ValueError(f'{name} 第 {i} 行不是对象')
            normalized={}
            for f,c in fields.items():
                loc=f'{name} 第{i}行 {f}'
                if set(c)-{'type','min','max','unique','optional','enum','ref','split','prefix','count','distinct'}:raise ValueError(loc+' 未知字段规则')
                v=row.get(f)
                if v is None or isinstance(v,str) and not v.strip():
                    if f==key or not c.get('optional'):errors.append(loc+' 缺少必填值')
                    normalized[f]=None
                    continue
                try:v=scalar(v,c.get('type','str'))
                except (ValueError,OverflowError):
                    errors.append(loc+' 类型错误');continue
                normalized[f]=v
                if (f==key or c.get('unique')) and v in seen[f]:errors.append(loc+f' 重复值 {v}')
                seen[f].add(v)
                if ('min' in c and v<c['min']) or ('max' in c and v>c['max']):errors.append(loc+f' 越界 {v}')
                if 'enum' in c and v not in c['enum']:errors.append(loc+f' 不在枚举内 {v}')
                parts=[a.strip() for a in v.split(c['split'])] if 'split' in c else [v]
                if '' in parts:errors.append(loc+' 含空项')
                if 'count' in c and str(len(parts))!=str(row.get(c['count'])):errors.append(loc+' 数量不一致')
                if c.get('distinct') and len(set(parts))!=len(parts):errors.append(loc+' 重复项')
                if 'ref' in c:
                    for x in parts:
                        if 'prefix' not in c or str(x).startswith(c['prefix']):refs.append((loc,x,c['ref']))
            out[name].append(normalized)
    for loc,x,(t,f) in refs:
        if not any(row.get(f)==x for row in out.get(t,[])):errors.append(f'{loc} 找不到 {t}.{f} = {x}')
    return errors,out

def write(data,p):
    if p.exists():raise ValueError('输出已存在，请另取文件名 '+str(p))
    for t,rows in data.items():
        if not isinstance(rows,list) or not rows or not all(isinstance(r,dict) and r and r.keys()==rows[0].keys() for r in rows):
            raise ValueError(t+' 需要非空、字段一致的记录')
        for r in rows:
            for v in r.values():
                if v is not None and not isinstance(v,(int,float,bool,str)):raise ValueError('只支持标量单元格')
    if p.suffix=='.json':p.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8');return
    if p.suffix=='.csv':
        if len(data)!=1:raise ValueError('CSV 只支持单表')
        rows=next(iter(data.values()))
        if any(isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) for r in rows for v in [*r.keys(),*r.values()]):raise ValueError('CSV 有公式风险，请导出 xlsx')
        with p.open('x',encoding='utf-8-sig',newline='') as h:
            w=csv.DictWriter(h,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
        return
    if p.suffix!='.xlsx':raise ValueError('不支持的输出格式')
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    from openpyxl.utils import get_column_letter
    b=Workbook();b.remove(b.active)
    for t,rows in data.items():
        if len(t)>31 or t.lower() in [n.lower() for n in b.sheetnames]:raise ValueError('工作表名称过长或重名')
        ws=b.create_sheet(t);ws.freeze_panes='B2';ws.sheet_view.showGridLines=False
        headers=list(rows[0])
        ws.append(headers)
        for row in rows:ws.append([row[k] for k in headers])
        ws.auto_filter.ref=ws.dimensions
        ws.sheet_properties.pageSetUpPr.fitToPage=True;ws.page_setup.fitToWidth=1;ws.page_setup.fitToHeight=0;ws.page_setup.orientation='landscape'
        for j,col in enumerate(ws.columns,1):
            width=min(52,max(14,max(len(str(c.value).encode('utf8'))*.76+4 for c in col)))
            ws.column_dimensions[get_column_letter(j)].width=width
            for c in col:
                first=c.row==1
                if isinstance(c.value,str):c.data_type='s'
                c.font=Font(name='Microsoft YaHei',size=11,bold=first,color='FFFFFF' if first else '153447')
                c.fill=PatternFill('solid',fgColor='076C70' if first else ('EAF5F4' if c.row%2==0 else 'F7FAFC'))
                c.alignment=Alignment(vertical='center',wrap_text=True,indent=1)
                dim=ws.row_dimensions[c.row]
                dim.height=max(dim.height or 29,20*sum(max(1,math.ceil(len(line.encode('utf8'))*.76/(width-3))) for line in str(c.value).split('\n')))
    b.save(p)

def diff(schema,a,b):
    changes=[]
    for t,s in schema.items():
        old,new=({r[s['key']]:r for r in v[t]} for v in (a,b))
        for k in sorted(old.keys()|new.keys(),key=str):
            if old.get(k)!=new.get(k):
                changes.append(dict(table=t,key=k,before=old.get(k),after=new.get(k)))
    return changes

def main():
    p=argparse.ArgumentParser()
    p.add_argument('op',choices=['check','export','diff'])
    p.add_argument('inputs',type=Path,nargs='+')
    p.add_argument('--schema',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    schema=load(a.schema) if a.schema else None
    if a.op!='export' and not schema:p.error('需要 --schema')
    if a.op=='diff' and len(a.inputs)!=2:p.error('需要新旧两份文件')
    docs=[load(f) for f in a.inputs]
    if a.op!='diff':
        data={}
        for doc in docs:
            if data.keys()&doc.keys():raise ValueError('输入表重名')
            data.update(doc)
        docs=[data]
    checked=[]
    for doc in docs:
        if schema:
            errors,norm=check(schema,doc)
            if errors:print(json.dumps(dict(ok=False,errors=errors),ensure_ascii=False));return 1
            checked.append(norm)
    info=dict(ok=True,rows=[{k:len(v) for k,v in d.items()} for d in docs],checked_fields={k:list(v['fields']) for k,v in (schema or {}).items()})
    if a.op=='diff':info['changes']=diff(schema,*checked)
    if a.op=='export':
        if not a.out:p.error('需要 --out')
        write(data,a.out)
        back=load(a.out)
        if a.out.suffix=='.csv':back={next(iter(data)):next(iter(back.values()))}
        if schema and check(schema,back)!=([],checked[0]):raise ValueError('导出后校验不一致')
        if a.out.suffix!='.csv' and back!=data:raise ValueError('导出回读不同，请检查空字符串或长文本')
    print(json.dumps(info,ensure_ascii=False))
    return 0
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:
        print(json.dumps(dict(ok=False,error=str(e)),ensure_ascii=False));sys.exit(2)

