"""
Mock Backend — 内存存储，模拟完整编排流程
运行: python3 mock_backend.py  →  http://localhost:8000
"""
import uuid, time, asyncio, shutil, json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, List, Dict

from fastapi import FastAPI, UploadFile, File, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import pandas as pd

# ─── 内存存储 ─────────────────────────────────────
_data_sources: dict[str, dict] = {}
_ontologies:   dict[str, dict] = {}
_tasks:        dict[str, dict] = {}
_batches:      dict[str, dict] = {}
_qa_sessions:  dict[str, dict] = {}
_chat_history: dict[str, list] = {}   # ontology_id → [msg, ...]
_import_logs:  dict[str, dict] = {}   # import_log_id → log_data

UPLOAD_DIR = Path(__file__).parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

app = FastAPI(title="Ontology Agent Mock", version="0.1.0-mock")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ─── helpers ──────────────────────────────────────
def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _uid() -> str:
    return str(uuid.uuid4())

# 中文到英文字段名映射表（反向映射）
_ZH_TO_EN_FIELD_MAP: dict[str, str] = {
    "员工编号": "employee_id",
    "姓名": "name",
    "工作邮箱": "email",
    "邮箱": "email",
    "月薪": "salary",
    "入职日期": "hire_date",
    "状态": "status",
    "部门编号": "department_id",
    "直属上级": "manager_id",
    "部门名称": "department_name",
    "年度预算": "budget",
    "预算": "budget",
    "办公地点": "location",
    "订单编号": "order_id",
    "客户名称": "customer_name",
    "产品名称": "product",
    "产品": "product",
    "订单金额": "amount",
    "金额": "amount",
    "创建日期": "order_date",
    "日期": "date",
    "备注": "notes",
    "客户编号": "customer_id",
    "订单总数": "total_orders",
    "手机号码": "phone",
    "手机": "phone",
    "住宅地址": "address",
    "地址": "address",
    "创建时间": "created_at",
    "更新时间": "updated_at",
    "税务编号": "tax_id",
    "编号": "id",
    "ID": "id",
    "标识": "id",
    "描述": "description",
    "职位": "position",
    "角色": "role",
    "性别": "gender",
    "年龄": "age",
    "电话": "phone",
    "联系人": "contact",
    "公司": "company",
    "标题": "title",
    "内容": "content",
    "类型": "type",
    "分类": "category",
    "标签": "tags",
    "优先级": "priority",
    "进度": "progress",
    "开始时间": "start_time",
    "结束时间": "end_time",
    "负责人": "owner",
    "创建人": "creator",
    "修改人": "modifier",
}

def _contains_chinese(text: str) -> bool:
    """检测字符串是否包含中文字符"""
    return bool(re.search(r'[\u4e00-\u9fff]', text))

def _translate_field_name(col_name: str) -> tuple[str, str]:
    """
    翻译字段名
    返回: (name_英文, label_中文)
    如果是中文，返回 (翻译后的英文, 原始中文)
    如果是英文，返回 (原始英文, 翻译后的中文)
    """
    if _contains_chinese(col_name):
        # 中文名：查找映射表转换为英文
        en_name = _ZH_TO_EN_FIELD_MAP.get(col_name)
        if not en_name:
            # 如果映射表没有，使用拼音（简单处理：移除特殊字符后小写）
            en_name = ''.join(c if c.isalnum() else '_' for c in col_name).lower()
        return (en_name, col_name)
    else:
        # 英文名：查找映射表转换为中文
        zh_label = _FIELD_LABEL_MAP.get(col_name, (col_name, f"{col_name}字段"))[0]
        return (col_name, zh_label)

# ─── 动态本体生成函数 ─────────────────────────────
def _infer_type(series: pd.Series) -> str:
    """推断pandas列的数据类型"""
    series = series.dropna()
    if len(series) == 0:
        return "varchar"

    # 检查数值类型
    if pd.api.types.is_integer_dtype(series):
        return "int32"
    if pd.api.types.is_float_dtype(series):
        return "float64"
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"

    # 字符串类型进一步检查
    if pd.api.types.is_string_dtype(series) or pd.api.types.is_object_dtype(series):
        # 检查是否是日期
        try:
            pd.to_datetime(series.head(10))
            return "date"
        except:
            pass

        # 检查是否是枚举（唯一值少于10个且少于总数的50%）
        unique_count = series.nunique()
        if unique_count < 10 and unique_count < len(series) * 0.5:
            return "enum"

        # 检查是否是email
        if series.astype(str).str.contains('@', na=False).sum() > len(series) * 0.8:
            return "email"

        # 默认varchar
        max_len = series.astype(str).str.len().max()
        if max_len > 500:
            return "text"
        return "varchar"

    return "varchar"

def _get_storage_type(data_type: str) -> str:
    """根据数据类型返回存储类型"""
    type_map = {
        "int32": "INTEGER",
        "int64": "BIGINT",
        "float64": "DECIMAL(38,2)",
        "boolean": "BOOLEAN",
        "date": "DATE",
        "datetime": "TIMESTAMP",
        "email": "VARCHAR(320)",
        "text": "TEXT",
        "varchar": "VARCHAR(255)",
        "enum": "VARCHAR(100)"
    }
    return type_map.get(data_type, "VARCHAR(255)")

def _analyze_file_and_generate_ontology(file_path: str, data_source_name: str) -> Optional[dict]:
    """
    根据文件真实内容动态生成本体类
    """
    try:
        file_path_obj = Path(file_path)
        suffix = file_path_obj.suffix.lower()

        # 1. 读取文件
        if suffix in ['.csv']:
            df = pd.read_csv(file_path, encoding='utf-8')
        elif suffix in ['.xlsx', '.xls']:
            df = pd.read_excel(file_path)
        elif suffix == '.json':
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, list):
                    df = pd.DataFrame(data)
                else:
                    df = pd.DataFrame([data])
        else:
            # 不支持的格式，返回None使用默认
            return None

        if df.empty:
            return None

        # 2. 生成类名（从文件名推断）
        class_name = file_path_obj.stem  # 去掉扩展名
        # 移除特殊字符，转换为有效的类名
        class_name_clean = ''.join(c if c.isalnum() or c in ['_', ' '] else '' for c in class_name)

        # 翻译类名：如果是中文，转换为英文
        if _contains_chinese(class_name_clean):
            # 尝试从映射表查找
            class_name_en = _ZH_TO_EN_FIELD_MAP.get(class_name_clean)
            if not class_name_en:
                # 简单的拼音转换（小写，用下划线分隔）
                class_name_en = ''.join(c if c.isalnum() else '_' for c in class_name_clean).lower()
            # PascalCase
            class_name = ''.join(word.capitalize() for word in class_name_en.split('_'))
            class_label = class_name_clean  # 中文标签
        else:
            # 英文名：保持PascalCase
            class_name = ''.join(word.capitalize() for word in class_name_clean.replace('_', ' ').split())
            # 查找中文标签
            class_label = _FIELD_LABEL_MAP.get(class_name.lower(), (class_name, class_name))[0]

        if not class_name:
            class_name = "DataEntity"
            class_label = "数据实体"

        # 3. 分析每一列，生成properties
        properties = []
        for i, col in enumerate(df.columns):
            col_str = str(col)
            col_type = _infer_type(df[col])

            # 翻译字段名：根据中英文自动转换
            name_en, label_zh = _translate_field_name(col_str)

            # 生成描述
            if _contains_chinese(col_str):
                description = f"{col_str}字段的数据"
            else:
                description = f"{label_zh}字段的数据"

            prop = {
                "name": name_en,           # 英文作为技术名
                "label": label_zh,         # 中文作为显示标签
                "type": col_type,
                "confidence": 0.90,
                "storage_type": _get_storage_type(col_type),
                "is_primary_key": (i == 0),
                "description": description,
                "source": f"{data_source_name} → {col_str}",
                "display_name": label_zh   # 默认显示名称为中文
            }
            properties.append(prop)

        # 4. 生成本体类
        ontology_class = {
            "name": class_name,          # 英文类名
            "label": class_label,        # 中文标签
            "description": f"从数据源 {data_source_name} 自动生成的本体类，包含 {len(properties)} 个属性",
            "properties": properties,
            "parent": None
        }

        # 5. 生成所有实体（保留所有数据行）
        entities = []
        for idx, row in df.iterrows():
            entity = {"_id": f"{class_name.lower()}_{idx}"}
            for col in df.columns:
                val = row[col]
                if pd.notna(val):
                    entity[str(col)] = str(val)
            entities.append(entity)

        return {
            "classes": [ontology_class],
            "relations": [],
            "entities": entities
        }
    except Exception as e:
        print(f"解析文件失败 {file_path}: {e}")
        return None


def _infer_relations(ontologies: list[dict]) -> list[dict]:
    """
    推断本体之间的关系
    基于多种匹配策略：
    1. 查找以ID/_id结尾的字段
    2. 查找字段名与其他类名相似的情况
    3. 基于语义相似性匹配
    """
    relations = []

    # 构建本体类名到主键字段的映射
    class_pk_map = {}
    for ont in ontologies:
        if ont.get('classes'):
            for cls in ont['classes']:
                class_name = cls['name']
                class_label = cls.get('label', class_name)
                # 找主键字段
                pk_field = None
                for prop in cls.get('properties', []):
                    if prop.get('is_primary_key'):
                        pk_field = prop['name']
                        break
                if pk_field:
                    class_pk_map[class_name.lower()] = {
                        'class_name': class_name,
                        'class_label': class_label,
                        'pk_field': pk_field
                    }

    # 遍历所有本体，查找外键字段
    for ont in ontologies:
        if not ont.get('classes'):
            continue

        for cls in ont['classes']:
            source_class = cls['name']
            source_class_lower = source_class.lower()

            for prop in cls.get('properties', []):
                field_name = prop['name']
                field_lower = field_name.lower()
                field_label = prop.get('label', field_name)

                # 跳过主键
                if prop.get('is_primary_key'):
                    continue

                # 策略1: 查找以ID/_id/Id/编号/ID结尾的字段
                is_foreign_key = (
                    field_lower.endswith('id') or
                    field_lower.endswith('_id') or
                    field_label.endswith('编号') or
                    field_label.endswith('ID')
                )

                if is_foreign_key:
                    # 提取前缀（去掉ID/_id/Id/编号）
                    prefix = field_lower
                    if field_lower.endswith('_id'):
                        prefix = field_lower[:-3]
                    elif field_lower.endswith('id'):
                        prefix = field_lower[:-2]

                    # 尝试匹配其他本体
                    for target_class_lower, target_info in class_pk_map.items():
                        # 检查前缀是否匹配目标类名（忽略大小写）
                        if prefix and target_class_lower.startswith(prefix):
                            target_class = target_info['class_name']
                            target_pk = target_info['pk_field']

                            # 避免自引用
                            if source_class == target_class:
                                continue

                            # 生成关系
                            relation = {
                                "source_class": source_class,
                                "target_class": target_class,
                                "relation_name": f"{source_class}_关联_{target_class}",
                                "relation_type": "many_to_one",
                                "confidence": 0.90,
                                "cardinality": "n:1",
                                "source_field": field_name,
                                "target_field": target_pk,
                                "inferred_from": "naming",
                                "metadata": {}
                            }
                            relations.append(relation)
                            break  # 找到一个匹配就跳出

                # 策略2: 查找字段名直接匹配其他类名（语义关联）
                for target_class_lower, target_info in class_pk_map.items():
                    target_class = target_info['class_name']
                    target_class_label = target_info['class_label']

                    # 跳过自引用
                    if source_class == target_class:
                        continue

                    # 检查字段名是否匹配目标类名或标签
                    # 例如: department 字段对应 Department 类
                    name_match = (
                        field_lower == target_class_lower or
                        field_lower in target_class_lower or
                        target_class_lower in field_lower
                    )

                    label_match = False
                    if field_label and target_class_label:
                        label_match = (
                            field_label == target_class_label or
                            field_label in target_class_label or
                            target_class_label in field_label
                        )

                    if name_match or label_match:
                        # 检查是否已经存在相同的关系
                        existing = False
                        for rel in relations:
                            if (rel['source_class'] == source_class and
                                rel['target_class'] == target_class and
                                rel['source_field'] == field_name):
                                existing = True
                                break

                        if not existing:
                            relation = {
                                "source_class": source_class,
                                "target_class": target_class,
                                "relation_name": f"{source_class}_关联_{target_class}",
                                "relation_type": "many_to_one",
                                "confidence": 0.75,
                                "cardinality": "n:1",
                                "source_field": field_name,
                                "target_field": target_info['pk_field'],
                                "inferred_from": "semantic",
                                "metadata": {}
                            }
                            relations.append(relation)

    return relations

# ─── 预置示例数据（开启时自动生成） ──────────────
MOCK_CLASSES = [
    {
        "name": "Employee",
        "label": "员工",
        "description": "企业员工信息，包含基本信息及组织归属。核心业务实体，与部门存在归属关系，与自身存在汇报层级关系。",
        "properties": [
            {"name": "employee_id",   "label": "员工编号",    "type": "int32",    "confidence": 0.97, "storage_type": "INTEGER",       "is_primary_key": True,  "description": "唯一标识每位员工的系统编号",                    "source": "employees.xlsx → employee_id"},
            {"name": "name",          "label": "姓名",        "type": "varchar",  "confidence": 0.90, "storage_type": "VARCHAR(255)",  "is_primary_key": False, "description": "员工的全名",                                    "source": "employees.xlsx → name"},
            {"name": "email",         "label": "工作邮箱",    "type": "email",    "confidence": 0.98, "storage_type": "VARCHAR(320)",  "is_primary_key": False, "description": "员工的企业邮箱地址，用于系统通知和身份认证",        "source": "employees.xlsx → email"},
            {"name": "salary",        "label": "月薪",       "type": "float64",  "confidence": 0.96, "storage_type": "DECIMAL(38,2)", "is_primary_key": False, "description": "员工当前月薪金额，单位：元",                    "source": "employees.xlsx → salary"},
            {"name": "hire_date",     "label": "入职日期",    "type": "date",     "confidence": 0.99, "storage_type": "DATE",         "is_primary_key": False, "description": "员工正式入公司的日期",                            "source": "employees.xlsx → hire_date"},
            {"name": "status",        "label": "在职状态",    "type": "enum",     "confidence": 0.95, "storage_type": "VARCHAR(100)", "is_primary_key": False, "description": "员工当前在职状态，枚举值：active / resigned",     "source": "employees.xlsx → status"},
            {"name": "department_id", "label": "所属部门",    "type": "int32",    "confidence": 0.94, "storage_type": "INTEGER",       "is_primary_key": False, "description": "外键 → Department.department_id，标识员工所属部门", "source": "employees.xlsx → department_id"},
            {"name": "manager_id",    "label": "直属上级",    "type": "int32",    "confidence": 0.72, "storage_type": "INTEGER",       "is_primary_key": False, "description": "外键（自引用）→ Employee.employee_id，直属汇报上级", "source": "employees.xlsx → manager_id"},
        ],
        "parent": None,
    },
    {
        "name": "Department",
        "label": "部门",
        "description": "企业部门信息，是组织架构的基本单元。包含预算和地点信息，供财务和行政管理使用。",
        "properties": [
            {"name": "department_id",   "label": "部门编号",   "type": "int32",    "confidence": 0.97, "storage_type": "INTEGER",       "is_primary_key": True,  "description": "唯一标识每个部门的系统编号",           "source": "departments.xlsx → department_id"},
            {"name": "department_name", "label": "部门名称",   "type": "varchar",  "confidence": 0.88, "storage_type": "VARCHAR(255)",  "is_primary_key": False, "description": "部门的正式名称，如：工程部",            "source": "departments.xlsx → department_name"},
            {"name": "budget",          "label": "年度预算",   "type": "float64",  "confidence": 0.95, "storage_type": "DECIMAL(38,2)", "is_primary_key": False, "description": "部门当前年度预算金额，单位：元",        "source": "departments.xlsx → budget"},
            {"name": "location",        "label": "办公地点",   "type": "varchar",  "confidence": 0.85, "storage_type": "VARCHAR(255)",  "is_primary_key": False, "description": "部门主要办公所在城市",                  "source": "departments.xlsx → location"},
        ],
        "parent": None,
    },
    {
        "name": "Order",
        "label": "订单",
        "description": "客户订单记录，包含订单详情和当前流程状态。与客户表和员工表分别存在关联关系，是核心交易实体。",
        "properties": [
            {"name": "order_id",      "label": "订单编号",   "type": "varchar",  "confidence": 0.92, "storage_type": "VARCHAR(255)",  "is_primary_key": True,  "description": "唯一标识每条订单的编号，如 ORD-001",     "source": "orders.xlsx → order_id"},
            {"name": "customer_name", "label": "客户名称",   "type": "varchar",  "confidence": 0.88, "storage_type": "VARCHAR(255)",  "is_primary_key": False, "description": "外键 → Customer.name，关联客户实体",     "source": "orders.xlsx → customer_name"},
            {"name": "product",       "label": "产品名称",   "type": "varchar",  "confidence": 0.87, "storage_type": "VARCHAR(255)",  "is_primary_key": False, "description": "本订单包含的产品名称",                    "source": "orders.xlsx → product"},
            {"name": "amount",        "label": "订单金额",   "type": "float64",  "confidence": 0.96, "storage_type": "DECIMAL(38,2)", "is_primary_key": False, "description": "订单总金额，单位：元",                      "source": "orders.xlsx → amount"},
            {"name": "order_date",    "label": "创建日期",   "type": "date",     "confidence": 0.99, "storage_type": "DATE",         "is_primary_key": False, "description": "订单创建（下单）的日期",                    "source": "orders.xlsx → order_date"},
            {"name": "status",        "label": "订单状态",   "type": "enum",     "confidence": 0.95, "storage_type": "VARCHAR(100)", "is_primary_key": False, "description": "订单流程状态：pending / completed / negotiating", "source": "orders.xlsx → status"},
            {"name": "notes",         "label": "备注",       "type": "text",     "confidence": 0.82, "storage_type": "TEXT",         "is_primary_key": False, "description": "订单附加备注信息，可选",                    "source": "orders.xlsx → notes"},
            {"name": "employee_id",   "label": "负责人",     "type": "int32",    "confidence": 0.91, "storage_type": "INTEGER",       "is_primary_key": False, "description": "外键 → Employee.employee_id，负责处理此订单的员工", "source": "orders.xlsx → employee_id"},
        ],
        "parent": None,
    },
    {
        "name": "Customer",
        "label": "客户",
        "description": "客户信息实体，由订单数据汇聚识别生成。与订单表存在一对多关系，是收入来源的核心维度。",
        "properties": [
            {"name": "customer_id",  "label": "客户编号",  "type": "varchar", "confidence": 0.85, "storage_type": "VARCHAR(255)", "is_primary_key": True,  "description": "唯一标识客户的编号，由系统汇聚生成",      "source": "orders.xlsx → customer_name (汇聚去重)"},
            {"name": "name",         "label": "客户名称",  "type": "varchar", "confidence": 0.88, "storage_type": "VARCHAR(255)", "is_primary_key": False, "description": "客户的名称",                            "source": "orders.xlsx → customer_name"},
            {"name": "total_orders", "label": "订单总数",  "type": "int32",   "confidence": 0.90, "storage_type": "INTEGER",      "is_primary_key": False, "description": "该客户名下的历史订单总数（统计汇聚）", "source": "orders.xlsx → COUNT(*) 汇聚"},
        ],
        "parent": None,
    },
]

MOCK_RELATIONS = [
    {
        "source_class": "Employee",
        "target_class": "Department",
        "relation_name": "belongs_to",
        "relation_type": "many_to_one",
        "confidence": 0.95,
        "cardinality": "n:1",
        "source_field": "department_id",
        "target_field": "department_id",
        "inferred_from": "foreign_key",
        "metadata": {},
    },
    {
        "source_class": "Employee",
        "target_class": "Employee",
        "relation_name": "reports_to",
        "relation_type": "many_to_one",
        "confidence": 0.70,
        "cardinality": "n:1",
        "source_field": "manager_id",
        "target_field": "employee_id",
        "inferred_from": "naming",
        "metadata": {"note": "自引用关系"},
    },
    {
        "source_class": "Order",
        "target_class": "Employee",
        "relation_name": "handled_by",
        "relation_type": "many_to_one",
        "confidence": 0.95,
        "cardinality": "n:1",
        "source_field": "employee_id",
        "target_field": "employee_id",
        "inferred_from": "foreign_key",
        "metadata": {},
    },
    {
        "source_class": "Order",
        "target_class": "Customer",
        "relation_name": "belongs_to",
        "relation_type": "many_to_one",
        "confidence": 0.88,
        "cardinality": "n:1",
        "source_field": "customer_name",
        "target_field": "name",
        "inferred_from": "naming",
        "metadata": {},
    },
]

MOCK_GRAPH_NODES = [
    {"id": "emp1", "label": "张三",   "data": {"name": "张三",   "department": "工程部", "salary": "85000"}},
    {"id": "emp2", "label": "李四",   "data": {"name": "李四",   "department": "工程部", "salary": "72000"}},
    {"id": "emp3", "label": "王五",   "data": {"name": "王五",   "department": "产品部", "salary": "92000"}},
    {"id": "emp4", "label": "赵六",   "data": {"name": "赵六",   "department": "产品部", "salary": "68000"}},
    {"id": "emp5", "label": "刘八",   "data": {"name": "刘八",   "department": "销售部", "salary": "95000"}},
    {"id": "dept1","label": "工程部", "data": {"name": "工程部", "budget": "500000",    "location": "北京"}},
    {"id": "dept2","label": "产品部", "data": {"name": "产品部", "budget": "300000",    "location": "上海"}},
    {"id": "dept3","label": "销售部", "data": {"name": "销售部", "budget": "400000",    "location": "深圳"}},
    {"id": "ord1", "label": "ORD-001","data": {"order_id": "ORD-001", "customer": "客户甲", "amount": "12000", "status": "completed"}},
    {"id": "ord2", "label": "ORD-002","data": {"order_id": "ORD-002", "customer": "客户乙", "amount": "8500",  "status": "pending"}},
    {"id": "ord3", "label": "ORD-005","data": {"order_id": "ORD-005", "customer": "客户丁", "amount": "25000", "status": "negotiating"}},
    {"id": "cust1","label": "客户甲", "data": {"name": "客户甲", "total_orders": "2"}},
    {"id": "cust2","label": "客户乙", "data": {"name": "客户乙", "total_orders": "1"}},
    {"id": "cust3","label": "客户丁", "data": {"name": "客户丁", "total_orders": "1"}},
]

MOCK_GRAPH_EDGES = [
    {"source": "emp1", "target": "dept1", "label": "BELONGS_TO"},
    {"source": "emp2", "target": "dept1", "label": "BELONGS_TO"},
    {"source": "emp3", "target": "dept2", "label": "BELONGS_TO"},
    {"source": "emp4", "target": "dept2", "label": "BELONGS_TO"},
    {"source": "emp5", "target": "dept3", "label": "BELONGS_TO"},
    {"source": "emp2", "target": "emp1",  "label": "REPORTS_TO"},
    {"source": "emp4", "target": "emp3",  "label": "REPORTS_TO"},
    {"source": "ord1", "target": "emp1",  "label": "HANDLED_BY"},
    {"source": "ord2", "target": "emp4",  "label": "HANDLED_BY"},
    {"source": "ord3", "target": "emp1",  "label": "HANDLED_BY"},
    {"source": "ord1", "target": "cust1", "label": "BELONGS_TO_CUSTOMER"},
    {"source": "ord2", "target": "cust2", "label": "BELONGS_TO_CUSTOMER"},
    {"source": "ord3", "target": "cust3", "label": "BELONGS_TO_CUSTOMER"},
]

MOCK_ENTITIES = [
    {"_id": "emp1", "name": "张三",   "email": "zhang3@company.com", "department_id": "10", "salary": "85000", "status": "active"},
    {"_id": "emp2", "name": "李四",   "email": "li4@company.com",    "department_id": "10", "salary": "72000", "status": "active"},
    {"_id": "emp3", "name": "王五",   "email": "wang5@company.com",  "department_id": "20", "salary": "92000", "status": "active"},
    {"_id": "dept1","department_name": "工程部", "budget": "500000", "location": "北京"},
    {"_id": "dept2","department_name": "产品部", "budget": "300000", "location": "上海"},
    {"_id": "ord1", "order_id": "ORD-001", "customer_name": "客户甲", "amount": "12000", "status": "completed"},
]

# ─── Mock 问答 ────────────────────────────────────
MOCK_QA: list[tuple[str, str, list]] = [
    ("工程部", "工程部共有 2 名员工：**张三**（薪资 85,000）和 **李四**（薪资 72,000）。李四 直接汇报给 张三。",
     [{"type": "graph", "content": "Employee(张三) -BELONGS_TO-> Department(工程部)", "entity_type": "Employee"},
      {"type": "graph", "content": "Employee(李四) -BELONGS_TO-> Department(工程部)", "entity_type": "Employee"}]),
    ("薪资最高", "薪资最高的员工是**刘八**（销售部），薪资为 **95,000 元**。",
     [{"type": "vector", "content": "刘八 | 销售部 | salary=95000", "entity_type": "Employee"}]),
    ("订单", "当前共 3 条订单：\n- **ORD-001**：客户甲，12,000 元，已完成\n- **ORD-002**：客户乙，8,500 元，待处理\n- **ORD-005**：客户丁，25,000 元，谈判中\n\n总金额 **45,500 元**。",
     [{"type": "vector", "content": "ORD-001 | 客户甲 | 12000 | completed", "entity_type": "Order"},
      {"type": "vector", "content": "ORD-002 | 客户乙 | 8500  | pending",   "entity_type": "Order"}]),
    ("部门", "目前有 3 个部门：**工程部**（北京，预算 50W）、**产品部**（上海，预算 30W）、**销售部**（深圳，预算 40W）。",
     [{"type": "graph", "content": "Department(工程部) budget=500000 location=北京", "entity_type": "Department"}]),
    ("客户甲", "**客户甲** 共有 2 条订单（ORD-001、续约记录），均已完成，总金额 24,000 元，属于高价值客户。",
     [{"type": "vector", "content": "客户甲 | total_orders=2", "entity_type": "Customer"}]),
]

# ─── 数据源字段（用于审核页 "添加属性"） ──────────────
_MOCK_FIELDS: list[dict] = []
_seen_fields: set[str] = set()
for _c in MOCK_CLASSES:
    for _p in _c["properties"]:
        _src = _p.get("source", "")
        if "→" in _src:
            _tbl, _fld = [s.strip() for s in _src.split("→")]
            if _fld not in _seen_fields:
                _seen_fields.add(_fld)
                _MOCK_FIELDS.append({"name": _fld, "table": _tbl, "source": _src, "sample_values": []})
# 额外字段（模拟未被自动选中的字段，供用户手动添加）
_MOCK_FIELDS.extend([
    {"name": "phone",      "table": "employees.xlsx", "source": "employees.xlsx → phone",      "sample_values": ["138-0000-0001", "139-0000-0002"]},
    {"name": "address",    "table": "employees.xlsx", "source": "employees.xlsx → address",    "sample_values": ["北京市海淀区", "上海市浦东新区"]},
    {"name": "created_at", "table": "employees.xlsx", "source": "employees.xlsx → created_at", "sample_values": ["2023-01-15", "2023-03-20"]},
    {"name": "tax_id",     "table": "employees.xlsx", "source": "employees.xlsx → tax_id",     "sample_values": ["91350000MA5W3Y6K0Y", "91440300MA5N6JK7B8"]},
])

# ─── 属性标签映射（模拟大模型翻译） ────────────────────
_FIELD_LABEL_MAP: dict[str, tuple[str, str]] = {
    "employee_id":     ("员工编号",   "唯一标识每位员工的系统编号"),
    "name":            ("姓名",       "人员的全名信息"),
    "email":           ("工作邮箱",   "员工的企业邮箱地址，用于通知和身份认证"),
    "salary":          ("月薪",      "员工当前的月薪金额（元）"),
    "hire_date":       ("入职日期",   "员工正式入公司的日期"),
    "status":          ("状态",      "当前状态枚举值"),
    "department_id":   ("部门编号",   "所属部门的唯一编号，外键关联 Department"),
    "manager_id":      ("直属上级",   "直接汇报上级的员工编号，自引用外键"),
    "department_name": ("部门名称",   "部门的正式名称"),
    "budget":          ("年度预算",   "部门当前年度预算金额（元）"),
    "location":        ("办公地点",   "部门主要办公所在城市"),
    "order_id":        ("订单编号",   "唯一标识每条订单的编号"),
    "customer_name":   ("客户名称",   "关联客户实体的名称，外键"),
    "product":         ("产品名称",   "本订单包含的产品名称"),
    "amount":          ("订单金额",   "订单总金额（元）"),
    "order_date":      ("创建日期",   "订单创建（下单）的日期"),
    "notes":           ("备注",      "附加备注信息，可选填写"),
    "customer_id":     ("客户编号",   "唯一标识客户的编号"),
    "total_orders":    ("订单总数",   "该客户名下的历史订单总数"),
    "phone":           ("手机号码",   "员工的个人手机号码"),
    "address":         ("住宅地址",   "员工的住宅地址信息"),
    "created_at":      ("创建时间",   "记录在系统中的创建时间戳"),
    "tax_id":          ("税务编号",   "企业或个人的税务识别编号"),
}


def _mock_answer(question: str, ontology_ids: list[str] = []) -> dict[str, Any]:
    """
    基于真实本体数据的简单问答
    """
    q = question.lower()

    # 收集所有相关本体的实体数据
    all_entities = []
    for ont_id in ontology_ids:
        ont = _ontologies.get(ont_id)
        if ont:
            entities = ont.get("_entities", [])
            # 为每个实体添加来源信息
            for entity in entities:
                all_entities.append({
                    **entity,
                    "_ontology_id": ont_id,
                    "_ontology_name": ont.get("name", "")
                })

    if not all_entities:
        return {
            "answer": f"关于「{question}」：当前没有可查询的数据。请先上传并分析数据源。",
            "sources": [],
            "cypher_query": None,
        }

    # 简单关键词匹配搜索
    matches = []
    keywords = q.split()

    for entity in all_entities:
        score = 0
        matched_fields = []

        # 遍历实体的所有字段
        for key, value in entity.items():
            if key.startswith('_'):  # 跳过内部字段
                continue

            value_str = str(value).lower()

            # 检查是否包含关键词
            for keyword in keywords:
                if keyword in value_str:
                    score += 1
                    matched_fields.append(f"{key}={value}")

        if score > 0:
            matches.append({
                "entity": entity,
                "score": score,
                "matched_fields": matched_fields
            })

    # 按匹配度排序
    matches.sort(key=lambda x: x["score"], reverse=True)

    if not matches:
        # 提供一些建议
        sample_fields = set()
        for entity in all_entities[:5]:
            for key in entity.keys():
                if not key.startswith('_'):
                    sample_fields.add(key)

        suggestions = "、".join(list(sample_fields)[:5]) if sample_fields else "姓名、联系方式等"

        return {
            "answer": f"关于「{question}」：在当前数据中未找到匹配结果。\n\n您可以尝试查询：{suggestions}",
            "sources": [],
            "cypher_query": None,
        }

    # 构建答案
    top_matches = matches[:5]
    answer_lines = [f"关于「{question}」，找到 {len(matches)} 条相关数据：\n"]

    sources = []
    for i, match in enumerate(top_matches, 1):
        entity = match["entity"]

        # 构建实体描述
        display_fields = []
        for key, value in entity.items():
            if not key.startswith('_') and value:
                display_fields.append(f"{key}: {value}")

        answer_lines.append(f"{i}. " + " | ".join(display_fields[:5]))

        # 添加到sources
        sources.append({
            "type": "entity",
            "content": " | ".join(display_fields[:3]),
            "entity_type": "Data"
        })

    if len(matches) > 5:
        answer_lines.append(f"\n...还有 {len(matches) - 5} 条相关数据")

    return {
        "answer": "\n".join(answer_lines),
        "sources": sources,
        "cypher_query": f"MATCH (n) WHERE ... RETURN n LIMIT {len(matches)}"
    }

# ═══════════════════════════════════════════════════
# 路由
# ═══════════════════════════════════════════════════

# ── 健康 ──────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0-mock"}

@app.get("/")
async def root():
    return {"message": "Ontology Agent Mock API", "docs": "/docs"}


# ── 数据源 CRUD ────────────────────────────────────
class _DSCreate(BaseModel):
    name: str
    type: str
    config: dict[str, Any] = {}

@app.post("/api/v1/data-sources/")
async def ds_create(payload: _DSCreate):
    ds = {
        "id": _uid(), "name": payload.name, "type": payload.type,
        "status": "created", "config": payload.config,
        "schema_info": None, "error_message": None,
        "created_at": _now(), "updated_at": _now(),
    }
    _data_sources[ds["id"]] = ds
    return ds

@app.post("/api/v1/data-sources/upload")
async def ds_upload(file: UploadFile = File(...), name: str = Form(default="")):
    dest = UPLOAD_DIR / (file.filename or "upload")
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    ds = {
        "id": _uid(), "name": name or file.filename or "upload", "type": "file",
        "status": "created", "config": {"file_path": str(dest), "original_name": file.filename},
        "schema_info": None, "error_message": None,
        "created_at": _now(), "updated_at": _now(),
    }
    _data_sources[ds["id"]] = ds
    return ds

@app.post("/api/v1/data-sources/upload/batch")
async def ds_upload_batch(files: list[UploadFile]):
    results = []
    for file in files:
        dest = UPLOAD_DIR / (file.filename or "upload")
        with open(dest, "wb") as f:
            shutil.copyfileobj(file.file, f)
        ds = {
            "id": _uid(), "name": file.filename or "upload", "type": "file",
            "status": "created", "config": {"file_path": str(dest), "original_name": file.filename},
            "schema_info": None, "error_message": None,
            "created_at": _now(), "updated_at": _now(),
        }
        _data_sources[ds["id"]] = ds
        results.append(ds)
    return results

@app.get("/api/v1/data-sources/")
async def ds_list():
    return list(_data_sources.values())

@app.get("/api/v1/data-sources/{source_id}")
async def ds_get(source_id: str):
    return _data_sources.get(source_id, {"error": "not found"})

@app.post("/api/v1/data-sources/{source_id}/test-connection")
async def ds_test(source_id: str):
    return {"ok": True, "error": None}

@app.get("/api/v1/data-sources/{source_id}/fields")
async def ds_fields(source_id: str):
    """返回数据源可用字段列表（审核页用于添加属性）。"""
    return {"fields": _MOCK_FIELDS}

@app.delete("/api/v1/data-sources/{source_id}")
async def ds_delete(source_id: str):
    """删除单个数据源"""
    if source_id in _data_sources:
        _data_sources.pop(source_id)
        return {"ok": True, "message": "删除成功"}
    return {"ok": False, "error": "数据源不存在"}

class _BatchDeleteReq(BaseModel):
    source_ids: list[str]

@app.post("/api/v1/data-sources/batch-delete")
async def ds_batch_delete(payload: _BatchDeleteReq):
    """批量删除数据源"""
    deleted = []
    for sid in payload.source_ids:
        if sid in _data_sources:
            _data_sources.pop(sid)
            deleted.append(sid)
    return {"ok": True, "deleted_count": len(deleted), "deleted_ids": deleted}


# ── 触发分析 + 模拟进度 ───────────────────────────
@app.post("/api/v1/data-sources/{source_id}/analyze")
async def ds_analyze(source_id: str):
    task_id = _uid()
    _tasks[task_id] = {
        "id": task_id, "status": "running", "current_stage": "data_understanding",
        "progress": 5, "error": None, "created_at": _now(), "updated_at": _now(),
        "_source_id": source_id, "_started": time.time(),
    }
    # 后台模拟进度
    asyncio.create_task(_simulate_progress(task_id, source_id))
    return _tasks[task_id]

@app.get("/api/v1/data-sources/{source_id}/task/{task_id}")
async def ds_task(source_id: str, task_id: str):
    return _tasks.get(task_id, {"id": task_id, "status": "failed", "current_stage": "error", "progress": 0, "error": "Task not found", "created_at": _now(), "updated_at": _now()})


async def _simulate_progress(task_id: str, source_id: str):
    """模拟编排五阶段，每阶段停留 1.5s。"""
    stages = [
        ("data_understanding",   15, "数据理解"),
        ("entity_recognition",   35, "实体识别"),
        ("relation_discovery",   55, "关系发现"),
        ("ontology_generation",  75, "本体生成"),
        ("data_instantiation",   95, "数据实例化"),
    ]
    for stage_name, progress, _label in stages:
        await asyncio.sleep(1.5)
        _tasks[task_id].update(status="running", current_stage=stage_name, progress=progress, updated_at=_now())

    # 完成 → 创建本体
    await asyncio.sleep(1)
    ont_id = _uid()
    ds = _data_sources.get(source_id, {})
    ds_name = ds.get("name", "Unknown")

    # 尝试动态生成本体
    file_path = ds.get("config", {}).get("file_path")
    ontology_data = None
    if file_path:
        ontology_data = _analyze_file_and_generate_ontology(file_path, ds_name)

    # 如果动态生成失败，使用默认
    if ontology_data is None:
        ontology_data = {
            "classes": MOCK_CLASSES,
            "relations": MOCK_RELATIONS,
            "entities": MOCK_ENTITIES
        }

    _ontologies[ont_id] = {
        "id": ont_id,
        "name": f"Ontology from {ds_name}",
        "description": f"自动编排生成 — 数据源: {ds_name}",
        "status": "pending",
        "data_source_id": source_id,
        "classes": ontology_data["classes"],
        "relations": ontology_data["relations"],
        "instances_count": len(ontology_data.get("entities", [])),
        "_entities": ontology_data.get("entities", []),  # 保存实体数据
        "created_at": _now(),
        "updated_at": _now(),
    }
    _data_sources[source_id]["status"] = "analyzed"
    _tasks[task_id].update(
        status="completed", current_stage="completed", progress=100, updated_at=_now(),
        result={"ontology_id": ont_id},
    )


# ── 批量分析 ──────────────────────────────────────
class _BatchAnalyzeReq(BaseModel):
    source_ids: list[str]

@app.post("/api/v1/data-sources/batch-analyze")
async def ds_batch_analyze(payload: _BatchAnalyzeReq):
    batch_id = _uid()
    _batches[batch_id] = {
        "batch_id": batch_id, "status": "running", "progress": 0,
        "current_stage": "准备中", "source_ids": payload.source_ids,
        "ontology_ids": [], "error": None,
    }
    asyncio.create_task(_simulate_batch(batch_id, payload.source_ids))
    return {"batch_id": batch_id, "status": "running", "source_count": len(payload.source_ids)}

@app.get("/api/v1/data-sources/batches")
async def ds_list_batches():
    return [
        {"batch_id": b["batch_id"], "status": b["status"],
         "source_count": len(b.get("source_ids") or []),
         "created_at": _now()}
        for b in _batches.values()
    ]

@app.get("/api/v1/data-sources/batch/{batch_id}")
async def ds_get_batch(batch_id: str):
    b = _batches.get(batch_id)
    if not b:
        return {"batch_id": batch_id, "status": "failed", "progress": 0,
                "current_stage": "未找到", "source_ids": [], "ontology_ids": [], "error": "Batch not found"}
    return b

async def _simulate_batch(batch_id: str, source_ids: list[str]):
    """模拟批量分析进度。"""
    stages = ["准备中", "数据理解", "实体识别", "关系发现", "本体生成"]
    total = len(source_ids)
    for i, sid in enumerate(source_ids):
        ds = _data_sources.get(sid, {})
        ds_name = ds.get("name", "Unknown")
        base = int((i / total) * 80)
        for j, stage in enumerate(stages):
            await asyncio.sleep(0.6)
            _batches[batch_id].update(status="running", progress=base + j * 4, current_stage=f"[{ds_name}] {stage}")

        # 为每个数据源动态生成本体
        file_path = ds.get("config", {}).get("file_path")
        ontology_data = None
        if file_path:
            ontology_data = _analyze_file_and_generate_ontology(file_path, ds_name)

        # 如果动态生成失败，使用默认
        if ontology_data is None:
            ontology_data = {
                "classes": MOCK_CLASSES,
                "relations": MOCK_RELATIONS,
                "entities": MOCK_ENTITIES
            }

        ont_id = _uid()
        _ontologies[ont_id] = {
            "id": ont_id,
            "name": f"Ontology from {ds_name}",
            "description": f"自动编排生成 — 数据源: {ds_name}",
            "status": "pending",
            "data_source_id": sid,
            "batch_id": batch_id,
            "classes": ontology_data["classes"],
            "relations": ontology_data["relations"],
            "instances_count": len(ontology_data.get("entities", [])),
            "_entities": ontology_data.get("entities", []),  # 保存实体数据用于图展示
            "created_at": _now(),
            "updated_at": _now(),
        }
        _batches[batch_id]["ontology_ids"].append(ont_id)
        _data_sources[sid]["status"] = "analyzed"

    # 推断本体之间的关系
    ontology_list = [_ontologies[oid] for oid in _batches[batch_id]["ontology_ids"] if oid in _ontologies]
    inferred_relations = _infer_relations(ontology_list)

    # 将推断的关系分配给每个本体
    # 为每个本体收集与它相关的关系
    for ont_id in _batches[batch_id]["ontology_ids"]:
        if ont_id not in _ontologies:
            continue

        ont = _ontologies[ont_id]
        if not ont.get('classes'):
            continue

        class_name = ont['classes'][0]['name']

        # 收集涉及这个类的所有关系
        ont_relations = []
        for rel in inferred_relations:
            if rel['source_class'] == class_name or rel['target_class'] == class_name:
                ont_relations.append(rel)

        _ontologies[ont_id]['relations'] = ont_relations

    # 全部完成
    _batches[batch_id].update(status="completed", progress=100, current_stage="分析完成")


# ── 本体 CRUD ─────────────────────────────────────
@app.get("/api/v1/ontologies/")
async def ont_list(batch_id: Optional[str] = None):
    onts = list(_ontologies.values())
    if batch_id:
        onts = [o for o in onts if o.get("batch_id") == batch_id]
    return onts

@app.get("/api/v1/ontologies/{ontology_id}")
async def ont_get(ontology_id: str):
    return _ontologies.get(ontology_id, {"error": "not found"})

class _OntUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    classes: Optional[list] = None
    relations: Optional[list] = None

@app.put("/api/v1/ontologies/{ontology_id}")
async def ont_update(ontology_id: str, payload: _OntUpdate):
    ont = _ontologies.get(ontology_id)
    if not ont:
        return {"error": "not found"}
    if payload.name is not None:        ont["name"] = payload.name
    if payload.description is not None: ont["description"] = payload.description
    if payload.classes is not None:     ont["classes"] = payload.classes
    if payload.relations is not None:   ont["relations"] = payload.relations
    ont["updated_at"] = _now()
    return ont

@app.post("/api/v1/ontologies/{ontology_id}/publish")
async def ont_publish(ontology_id: str):
    ont = _ontologies.get(ontology_id)
    if not ont:
        return {"error": "not found"}
    ont["status"] = "published"
    ont["updated_at"] = _now()
    return ont


# ── 生成的 API 列表 ───────────────────────────────
@app.get("/api/v1/ontologies/{ontology_id}/apis")
async def ont_apis(ontology_id: str):
    base = f"/api/v1/ontologies/{ontology_id}"
    apis = [
        {"id": _uid(), "path": f"{base}/entities",          "method": "GET",  "description": "查询所有实体（支持 class 过滤）"},
        {"id": _uid(), "path": f"{base}/entities/Employee", "method": "GET",  "description": "查询 Employee 实体"},
        {"id": _uid(), "path": f"{base}/entities/Employee", "method": "POST", "description": "创建 Employee 实体"},
        {"id": _uid(), "path": f"{base}/entities/Department","method":"GET",  "description": "查询 Department 实体"},
        {"id": _uid(), "path": f"{base}/entities/Order",    "method": "GET",  "description": "查询 Order 实体"},
        {"id": _uid(), "path": f"{base}/entities/Order",    "method": "POST", "description": "创建 Order 实体"},
        {"id": _uid(), "path": f"{base}/entities/Customer", "method": "GET",  "description": "查询 Customer 实体"},
        {"id": _uid(), "path": f"{base}/search",            "method": "POST", "description": "语义搜索（向量检索）"},
        {"id": _uid(), "path": f"{base}/graph-query",       "method": "POST", "description": "图谱查询（Cypher）"},
        {"id": _uid(), "path": f"{base}/graph",             "method": "GET",  "description": "获取图拓扑可视化数据"},
    ]
    return apis


# ── 图拓扑 ────────────────────────────────────────
@app.get("/api/v1/ontologies/{ontology_id}/graph")
async def ont_graph(ontology_id: str):
    """根据本体的真实数据生成图拓扑"""
    ont = _ontologies.get(ontology_id)
    if not ont:
        return {"nodes": [], "edges": []}

    # 获取实体数据
    entities = ont.get("_entities", [])
    if not entities:
        # 如果没有保存的实体数据，返回空图
        return {"nodes": [], "edges": []}

    # 生成节点
    nodes = []
    for entity in entities[:20]:  # 最多显示20个节点
        entity_id = entity.get("_id", "")
        # 尝试找一个合适的标签字段
        label = entity.get("name") or entity.get("姓名") or entity.get("名称") or entity_id

        # 收集数据用于显示
        data = {k: v for k, v in entity.items() if k != "_id"}

        nodes.append({
            "id": entity_id,
            "label": str(label),
            "data": data
        })

    # 生成边（基于关系）
    edges = []
    relations = ont.get("relations", [])

    # TODO: 这里简化处理，实际需要根据实体数据的外键字段来连接
    # 目前仅作为示例，不生成实际的边
    # 如果需要真实的边，需要分析entities中的外键字段值

    return {"nodes": nodes, "edges": edges}


# ── 实体查询 ──────────────────────────────────────
@app.get("/api/v1/ontologies/{ontology_id}/entities")
async def ont_entities(ontology_id: str, class_name: Optional[str] = None):
    """返回本体的真实实体数据"""
    ont = _ontologies.get(ontology_id)
    if not ont:
        return {"entities": [], "count": 0}

    # 获取本体保存的真实实体数据
    entities = ont.get("_entities", [])

    if not entities:
        # 如果没有实体数据，返回空
        return {"entities": [], "count": 0}

    # 如果指定了class_name，可以尝试过滤（简化处理，暂不过滤）
    # 因为每个本体通常只有一个类，所以直接返回所有实体

    return {"entities": entities, "count": len(entities)}


# ── 语义搜索 ──────────────────────────────────────
class _SearchReq(BaseModel):
    query: str = ""
    top_k: int = 5

@app.post("/api/v1/ontologies/{ontology_id}/search")
async def ont_search(ontology_id: str, payload: _SearchReq):
    q = payload.query.lower()
    results = []
    for e in MOCK_ENTITIES:
        if any(q in str(v).lower() for v in e.values()):
            results.append({"id": e["_id"], "score": 0.92, "content": " | ".join(f"{k}={v}" for k, v in e.items() if k != "_id"), "entity_type": "Unknown"})
    return {"results": results[:payload.top_k] or [{"id": "mock", "score": 0.5, "content": "无精确匹配，建议尝试其他关键词", "entity_type": "Info"}]}


# ── 图谱查询 ──────────────────────────────────────
class _CypherReq(BaseModel):
    cypher: str = ""

@app.post("/api/v1/ontologies/{ontology_id}/graph-query")
async def ont_graph_query(ontology_id: str, payload: _CypherReq):
    # mock 返回
    return {"results": [{"n": {"name": "张三", "department": "工程部"}}, {"n": {"name": "李四", "department": "工程部"}}]}


# ── 智能问答 ──────────────────────────────────────
class _ChatReq(BaseModel):
    question: str
    history: list[dict[str, str]] = []

@app.post("/api/v1/ontologies/{ontology_id}/chat")
async def ont_chat(ontology_id: str, payload: _ChatReq):
    # 模拟 0.8s 延迟
    await asyncio.sleep(0.8)
    return _mock_answer(payload.question, [ontology_id])


# ── 重新分析 ──────────────────────────────────────
class _ReanalyzeReq(BaseModel):
    description: str
    class_name: Optional[str] = None

class _GenerateLabelReq(BaseModel):
    name: str
    data_source_id: Optional[str] = None

@app.post("/api/v1/ontologies/{ontology_id}/generate-label")
async def ont_generate_label(ontology_id: str, payload: _GenerateLabelReq):
    """模拟大模型：根据英文字段名生成中文名称和描述。"""
    await asyncio.sleep(0.6)
    label, desc = _FIELD_LABEL_MAP.get(payload.name, (payload.name, f"字段 {payload.name} 的数据信息"))
    return {"label": label, "description": desc}


@app.post("/api/v1/ontologies/{ontology_id}/reanalyze")
async def ont_reanalyze(ontology_id: str, payload: _ReanalyzeReq):
    ont = _ontologies.get(ontology_id)
    if not ont:
        return {"error": "not found"}
    # mock: 返回原本体不变（演示用）
    await asyncio.sleep(1.0)
    ont["updated_at"] = _now()
    return ont


# ── 打包 ──────────────────────────────────────────
class _PackageReq(BaseModel):
    ontology_ids: list[str]

@app.post("/api/v1/ontologies/package/spec")
async def ont_package_spec(payload: _PackageReq):
    spec = {
        "openapi": "3.0.0",
        "info": {"title": "Ontology Agent API", "version": "1.0.0"},
        "paths": {
            f"/api/v1/ontologies/{oid}/entities": {
                "get": {"summary": f"Query entities from {oid}", "responses": {"200": {"description": "OK"}}}
            }
            for oid in payload.ontology_ids
        },
    }
    return {"spec": spec}

@app.post("/api/v1/ontologies/package/download")
async def ont_package_download(payload: _PackageReq):
    import io, zipfile
    from fastapi.responses import StreamingResponse
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for oid in payload.ontology_ids:
            ont = _ontologies.get(oid, {"id": oid})
            import json
            zf.writestr(f"{oid}.json", json.dumps(ont, ensure_ascii=False, indent=2))
        zf.writestr("README.md", "# Ontology Package\nGenerated by Ontology Agent (mock).\n")
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/zip", headers={"Content-Disposition": "attachment; filename=ontology_package.zip"})


# ── 智能问答应用 (QA Sessions) ────────────────────
class _QASessionCreate(BaseModel):
    name: str
    ontology_ids: list[str]

class _QASessionUpdate(BaseModel):
    name: str
    ontology_ids: list[str]

def _make_session(name: str, ontology_ids: list[str]) -> dict:
    sid = _uid()
    return {
        "id": sid, "name": name, "ontology_ids": ontology_ids,
        "api_key": f"sk-mock-{sid[:16]}",
        "embed_url": f"/api/v1/qa/sessions/{sid}/embed",
        "status": "active",
        "created_at": _now(), "updated_at": _now(),
    }

@app.post("/api/v1/qa/sessions")
async def qa_create(payload: _QASessionCreate):
    s = _make_session(payload.name, payload.ontology_ids)
    _qa_sessions[s["id"]] = s
    return s

@app.get("/api/v1/qa/sessions")
async def qa_list():
    return list(_qa_sessions.values())

@app.get("/api/v1/qa/sessions/{session_id}")
async def qa_get(session_id: str):
    return _qa_sessions.get(session_id, {"error": "not found"})

@app.put("/api/v1/qa/sessions/{session_id}")
async def qa_update(session_id: str, payload: _QASessionUpdate):
    s = _qa_sessions.get(session_id)
    if not s:
        return {"error": "not found"}
    s["name"] = payload.name
    s["ontology_ids"] = payload.ontology_ids
    s["updated_at"] = _now()
    return s

@app.delete("/api/v1/qa/sessions/{session_id}")
async def qa_delete(session_id: str):
    _qa_sessions.pop(session_id, None)
    return {"ok": True}

class _QAChatReq(BaseModel):
    question: str
    history: list[dict[str, str]] = []

@app.post("/api/v1/qa/sessions/{session_id}/chat")
async def qa_chat(session_id: str, payload: _QAChatReq):
    await asyncio.sleep(0.8)
    # 获取会话关联的本体 IDs
    s = _qa_sessions.get(session_id, {})
    ont_ids = s.get("ontology_ids", [])
    # 传递本体 IDs 到搜索函数
    result = _mock_answer(payload.question, ont_ids)
    # 附加来源本体 id
    result["ontology_id"] = ont_ids[0] if ont_ids else None
    return result


# ═══════════════════════════════════════════════════
# ── 导入日志 ────────────────────────────────────────
# ═══════════════════════════════════════════════════

class _ImportRequest(BaseModel):
    cleaning_config: dict = {"operators": []}

@app.post("/api/v1/ontologies/{ontology_id}/import")
async def import_ontology(ontology_id: str, payload: _ImportRequest):
    """创建导入任务"""
    if ontology_id not in _ontologies:
        return {"error": "Ontology not found"}, 404

    log_id = _uid()
    ontology = _ontologies[ontology_id]

    # 创建导入日志（failure_summary 在 _simulate_import 完成后写入）
    _import_logs[log_id] = {
        "id": log_id,
        "ontology_id": ontology_id,
        "batch_id": None,
        "status": "running",
        "total_records": 0,
        "success_count": 0,
        "failure_count": 0,
        "failure_summary": {},
        "cleaning_config": payload.cleaning_config,
        "failed_records": [],
        "error_summary": "",
        "created_at": _now(),
        "updated_at": _now(),
        "completed_at": None,
    }

    # 模拟异步导入任务
    asyncio.create_task(_simulate_import(log_id, ontology_id))

    return {"import_log_id": log_id, "status": "running"}


async def _simulate_import(log_id: str, ontology_id: str):
    """模拟导入过程"""
    await asyncio.sleep(2)  # 模拟处理延迟

    log = _import_logs[log_id]
    ontology = _ontologies.get(ontology_id)

    if not ontology:
        log["status"] = "failed"
        log["error_summary"] = "Ontology not found"
        log["completed_at"] = _now()
        return

    # 模拟导入成功
    entities = ontology.get("_entities", [])
    total = len(entities)

    # 模拟90%成功，10%失败，失败中部分为清洗过滤、部分为导入失败
    import random
    success = int(total * 0.9)
    failed = total - success

    failed_records = []
    for i in range(failed):
        # 约一半为数据清洗过滤，一半为导入失败，便于测试按失败类型筛选
        failure_type = "cleaning" if i % 2 == 0 else "import"
        failed_records.append({
            "row_index": random.randint(0, total - 1),
            "data": {"mock": "data", "row": i + 1},
            "error": "Mock 数据清洗过滤" if failure_type == "cleaning" else "Mock 导入写入失败",
            "failure_type": failure_type,
        })

    # 按失败类型统计，供列表和详情按失败分类展示
    failure_summary = {}
    for r in failed_records:
        t = r.get("failure_type") or "unknown"
        failure_summary[t] = failure_summary.get(t, 0) + 1

    log["total_records"] = total
    log["success_count"] = success
    log["failure_count"] = failed
    log["failed_records"] = failed_records
    log["failure_summary"] = failure_summary
    log["status"] = "completed" if failed == 0 else "partial"
    log["error_summary"] = f"Mock import error: {failed} records" if failed > 0 else ""
    log["completed_at"] = _now()
    log["updated_at"] = _now()


@app.get("/api/v1/import-logs/")
async def list_import_logs():
    """获取所有导入日志"""
    logs = sorted(_import_logs.values(), key=lambda x: x["created_at"], reverse=True)
    return logs


@app.get("/api/v1/import-logs/{log_id}")
async def get_import_log(log_id: str):
    """获取单个导入日志详情"""
    log = _import_logs.get(log_id)
    if not log:
        return {"error": "Import log not found"}, 404
    return log


@app.get("/api/v1/import-logs/{log_id}/failed-records")
async def get_failed_records(log_id: str, page: int = 1, page_size: int = 20, failure_type: str = None):
    """分页获取失败记录，failure_type 可选：cleaning（数据清洗过滤）、import（导入失败）"""
    log = _import_logs.get(log_id)
    if not log:
        return {"error": "Import log not found"}, 404

    failed_records = log.get("failed_records", [])
    if failure_type in ("cleaning", "import"):
        failed_records = [r for r in failed_records if r.get("failure_type") == failure_type]
    total = len(failed_records)
    start = (page - 1) * page_size
    end = start + page_size

    return {
        "records": failed_records[start:end],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@app.post("/api/v1/import-logs/{log_id}/retry")
async def retry_failed_records(log_id: str, payload: dict):
    """重新导入失败记录"""
    log = _import_logs.get(log_id)
    if not log:
        return {"error": "Import log not found"}, 404

    records = payload.get("records", [])
    # 模拟重试成功
    success_count = len(records)

    return {
        "success_count": success_count,
        "failure_count": 0,
        "total_success": log["success_count"] + success_count,
        "total_failure": log["failure_count"] - success_count,
    }


@app.delete("/api/v1/import-logs/{log_id}")
async def delete_import_log(log_id: str):
    """删除导入日志"""
    if log_id not in _import_logs:
        return {"error": "Import log not found"}, 404

    del _import_logs[log_id]
    return {"ok": True, "message": f"Import log {log_id} deleted"}


# ── MCP 配置（与真实后端一致，供开发者页展示） ──
@app.get("/api/v1/mcp/config")
async def get_mcp_config(request: Request):
    base = str(request.base_url).rstrip("/")
    sse_url = f"{base}/api/v1/mcp/sse"
    return {
        "sse_url": sse_url,
        "cursor_config": {
            "mcpServers": {
                "ontology-agent": {"url": sse_url, "transport": "streamable-http"},
            },
        },
        "description": "Ontology Agent MCP: 列出本体、查询实体、语义检索、智能问答。",
    }


@app.get("/api/v1/mcp/sse")
@app.post("/api/v1/mcp/sse")
async def mcp_sse_placeholder():
    return JSONResponse(
        status_code=501,
        content={
            "error": "not_implemented",
            "message": "MCP server not implemented in mock. Use REST API.",
        },
    )


# ═══════════════════════════════════════════════════
# ── 启动时自动加载已有文件 ─────────────────────────
def _auto_load_existing_files():
    """启动时自动加载 uploads 目录中的所有文件"""
    import os
    if not os.path.exists(UPLOAD_DIR):
        return

    files = [f for f in os.listdir(UPLOAD_DIR) if f.endswith(('.xlsx', '.csv', '.json'))]
    if not files:
        return

    print(f"\n🔄 自动加载 {len(files)} 个已存在的数据文件...")
    for filename in files:
        file_path = os.path.join(UPLOAD_DIR, filename)
        # 创建数据源记录
        ds_id = _uid()
        ds_name = os.path.splitext(filename)[0]
        _data_sources[ds_id] = {
            "id": ds_id,
            "name": ds_name,
            "file_path": file_path,
            "status": "analyzed",
            "progress": 100,
            "config": {"file_path": file_path},
            "uploaded_at": _now(),
            "updated_at": _now(),
        }

        # 生成本体数据
        ontology_data = _analyze_file_and_generate_ontology(file_path, ds_name)
        if ontology_data:
            ont_id = _uid()
            _ontologies[ont_id] = {
                "id": ont_id,
                "name": f"Ontology from {ds_name}",
                "description": f"自动编排生成 — 数据源: {ds_name}",
                "status": "pending",
                "data_source_id": ds_id,
                "classes": ontology_data["classes"],
                "relations": ontology_data["relations"],
                "instances_count": len(ontology_data.get("entities", [])),
                "_entities": ontology_data.get("entities", []),
                "created_at": _now(),
                "updated_at": _now(),
            }
            _data_sources[ds_id]["ontology_id"] = ont_id
            print(f"   ✓ {ds_name} → 本体ID: {ont_id[:8]}...")

    print(f"✅ 加载完成！共 {len(_data_sources)} 个数据源，{len(_ontologies)} 个本体\n")

# ═══════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    print("\n╔══════════════════════════════════════════╗")
    print("║   Ontology Agent — Mock Backend          ║")
    print("║   http://localhost:8001                   ║")
    print("║   Swagger: http://localhost:8001/docs     ║")
    print("╚══════════════════════════════════════════╝\n")

    # 自动加载已有文件
    _auto_load_existing_files()

    uvicorn.run(app, host="0.0.0.0", port=3001)
