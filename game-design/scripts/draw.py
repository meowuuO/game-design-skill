"""Render small planning diagrams as standalone SVG and editable Mermaid."""
import argparse
import json
import re
import unicodedata
from pathlib import Path
from html import escape


def units(s):
    return sum(2 if unicodedata.east_asian_width(c) in 'WFA' else 1 for c in s)


def check(s, limit=32):
    if not isinstance(s, str) or not s.strip() or units(s) > limit or not s.isprintable():
        raise ValueError(f'请使用非空单行短文本，最多 {limit} 个半角字符或一半数量的汉字')
    return s.strip()


def mer(s):
    return re.sub(r'[^\w ，。？！、（）]', lambda m: f'#{ord(m[0])};', s)


def render(data):
    kind = data['type']
    title = check(data['title'], 48)
    seq = kind == 'sequence'
    if kind not in ('flow', 'loop', 'state', 'sequence'):
        raise ValueError('未知图类型')
    nodes, edges = data['nodes'], data['edges']
    if not 2 <= len(nodes) <= 24 or not 1 <= len(edges) <= 40:
        raise ValueError('请用 2–24 个节点和 1–40 条连线，复杂流程请拆图')
    pos, names, cells = {}, {}, set()
    body, links, labels = [], [], []
    src = ['sequenceDiagram' if seq else 'flowchart TD']
    def text(x, y, s, size=17, color='#183450', weight=500, anchor='middle'):
        return (f'<text x="{x}" y="{y+size*.34:g}" text-anchor="{anchor}" '
                f'font-weight="{weight}" fill="{color}" font-size="{size}">{escape(s)}</text>')
    for i, node in enumerate(nodes):
        key, label = node[:2]
        check(key)
        label = check(label, 20)
        if key in pos:
            raise ValueError('节点 ID 重复')
        row, col = (0, i) if seq else node[2:4]
        if any(type(v) is not int or not 0 <= v < 10 for v in (row, col)) or (row,col) in cells:
            raise ValueError('行列必须是 0–9 的整数且不能重叠')
        cells.add((row,col))
        x, y = 158 + col*364, 139 + row*158
        pos[key], names[key] = (x,y), f'N{i}'
        role = node[4] if not seq and len(node)>4 else ('start' if not i else 'step')
        fill, stroke, ink = {'start':('#174464','#174464','white'), 'step':('#ffffff','#a3bace','#19364f'),
            'gate':('#fff2d5','#d29735','#744407'), 'end':('#dbf5ee','#2a9485','#11594e')}[role]
        if seq:
            src.append(f'    participant N{i} as {mer(label)}')
        else:
            left,right = ('{','}') if role=='gate' else ('(',')')
            src.append(f'    N{i}{left}"{mer(label)}"{right}')
        body.append(f'<rect x="{x-110}" y="{y-32}" width="220" height="64" rx="14" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        body.append(text(x,y,label,17,ink,600))
    w = max(x for x,y in pos.values())+158
    h = 220 + len(edges)*78 if seq else max(y for x,y in pos.values())+82
    if seq:
        for x,y in pos.values():
            links.append(f'<path d="M{x} {y+32} V{h-32}" stroke="#8aa4b6" stroke-dasharray="5 5"/>')
    used = set()
    seen = {nodes[0][0]}
    for i, edge in enumerate(edges):
        a,b,label = edge
        if a not in pos or b not in pos or a==b:
            raise ValueError(f'连线 {i+1} 的端点不存在或相同')
        x,y = pos[a]
        u,v = pos[b]
        if seq:
            check(label,34)
            y = v = 239+i*78
            src.append(f'    {names[a]}->>{names[b]}: {mer(label)}')
        else:
            if (x!=u and y!=v) or frozenset([a,b]) in used:
                raise ValueError('连线须同行或同列，折返请加中间步骤或拆图')
            used.add(frozenset([a,b]))
            if any(min(x,u)<xx<max(x,u) and yy==y or min(y,v)<yy<max(y,v) and xx==x for xx,yy in pos.values()):
                raise ValueError('连线穿过节点，请调整行列')
            if label:
                check(label,14)
            tag = f'|"{mer(label)}"|' if label else ''
            src.append(f'    {names[a]} -->{tag} {names[b]}')
        dx,dy = (u>x)-(u<x),(v>y)-(v<y)
        pad = 0 if seq else 110
        links.append(f'<path d="M{x+dx*pad} {y+dy*32} L{u-dx*(pad+4)} {v-dy*36}" stroke="#407489" stroke-width="2" marker-end="url(#tip)"/>')
        if label:
            cx,cy = (x+u)//2,(y+v)//2-(19 if dx else 0)
            width = units(label)*8+16
            labels.append(f'<rect x="{cx-width//2}" y="{cy-13}" width="{width}" height="26" rx="6" fill="#f4f8fb"/>')
            labels.append(text(cx,cy,label,15,'#205e70'))
    if not seq:
        for _ in nodes:
            seen.update(b for a,b,_ in edges if a in seen)
        if seen != set(pos):
            raise ValueError('存在从首节点不可达的步骤')
        if kind=='loop' and not any(b==nodes[0][0] for a,b,_ in edges):
            raise ValueError('循环图缺少返回起点的路径')
    w=max(w,units(title)*14+96)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Microsoft YaHei, PingFang SC, sans-serif">',
           f'<title>{escape(title)}</title>',
           '<defs><marker id="tip" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto"><path d="M0 0 L11 6 L0 12Z" fill="#407489"/></marker></defs>',
           '<rect width="100%" height="100%" rx="18" fill="#f4f8fb"/>',
           '<rect x="48" y="30" width="6" height="28" rx="3" fill="#1b9686"/>',
           text(68,44,title,24,'#173d59',700,'start'),*links,*body,*labels,'</svg>']
    return '\n'.join(svg)+'\n','\n'.join(src)+'\n'


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path)
    parser.add_argument('--out',type=Path,required=True,help='新建的输出目录')
    args=parser.parse_args()
    try:
        svg,mmd=render(json.loads(args.input.read_text(encoding='utf-8-sig')))
        args.out.mkdir(parents=True,exist_ok=False)
        for ext,content in [('svg',svg),('mmd',mmd)]:
            p=args.out/(args.input.stem+'.'+ext)
            p.write_text(content,encoding='utf-8')
            print(p)
    except (ValueError,KeyError,IndexError,TypeError,OSError) as e:
        parser.error(str(e))
