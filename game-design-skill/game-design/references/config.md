# 数据工具

Python 3.10+。Excel 需要 openpyxl，其余只用标准库。命令中的文件用实际路径替换。先读 assets/示例规则.json 和 assets/示例配置.json 了解格式。

    python -X utf8 scripts/tables.py check 表一.csv 表二.csv --schema 规则.json
    python -X utf8 scripts/tables.py export 数据.json --schema 规则.json --out 配置.xlsx
    python -X utf8 scripts/tables.py diff 旧.xlsx 新.xlsx --schema 规则.json

JSON 为表名到非空记录列表的映射。CSV 表名取文件名去扩展名，Excel 每页一表，第一行为唯一列名，单元格只用常量。输出 CSV 仅支持单表，跨格式使用相同表名。脚本不会覆盖旧文件。导出 xlsx 后回读，遇到公式或错误值需要另取常量表，勿直接改源表。超长编号和前导零用文本。

规则每表含 key 主键、可选 rows 精确行数和 fields 字段字典。字段规则默认必填文本，type 可选 str、int、float、bool。min、max 含端点，enum 限定值，unique 唯一，optional 允许缺值，ref 为 [目标表,目标字段]。文本多值可用 split 指定分隔符，保留重复并去首尾空格。count 指向同一行记录数量的字段，distinct 要求拆分后不重复，prefix 仅对指定前缀应用引用校验。引用两端类型一致。

校验和主键差异只覆盖声明的字段。未声明字段导出时保留。输出 JSON 中 ok=false 或非零退出码均需核查。先报原值和规则依据，再对生成副本做最小修正并复检。不得通过放宽约束来消除报错。时序、语义和覆盖度仍需结合策划案检查。
