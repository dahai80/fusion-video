import re

# Keep nouns separate from geometry. A model can name a subject without choosing an SVG or coordinates.
SUBJECTS = {
    "phone": r"手机|移动端|平板|\b(?:smartphone|phone|mobile|tablet)\b",
    "flash": r"固态硬盘|固态盘|闪存|\b(?:ssd|nand|flash storage)\b",
    "disk": r"磁盘|硬盘|\b(?:disk|drive|hdd)\b",
    "gateway": r"网关|负载均衡器|路由器|代理|\b(?:gateway|router|proxy|load balancer)\b",
    "database": r"数据库|数据仓库|\b(?:database|data warehouse|sql)\b",
    "warehouse": r"仓库|仓储中心|分拣中心|\b(?:warehouse|depot|sorting center)\b",
    "truck": r"配送车|运输车|快递车|货车|\b(?:delivery van|truck|van)\b",
    "shop": r"门店|商铺|商店|自提点|\b(?:shop|pickup point|retail store)\b",
    "recipient": r"收件人|收货人|顾客|\b(?:recipient|customer)\b",
    "server": r"应用服务器|服务器|服务端|服务节点|数据源|\b(?:server|backend|host|origin)\b",
    "chip": r"内存|缓存|芯片|处理器|显卡|\b(?:chip|memory|cache|[cgn]pu|processor)\b",
    "code": r"代码|终端|编辑器|\b(?:code|terminal|editor)\b",
    "screen": r"电脑|计算机|桌面|屏幕|显示器|应用(?!服务器)|客户端|请求方|浏览器|\b(?:desktop|pc|screen|computer|client|app|browser|monitor)\b",
    "photo": r"照片|图片|图像|相片|\b(?:image|photo|picture)\b",
    "document": r"文档|文件|文本|报告|\b(?:file|document|text|report)\b",
    "tool": r"工具|插件|\b(?:tool|tools|plug-in)\b",
    "agent": r"智能体|\b(?:AI agent|agent)\b",
    "training": r"训练|\btraining\b",
    "inference": r"推理|\binference\b",
    "attention": r"注意力|\battention\b",
    "network": r"神经网络|大模型|模型|推理引擎|\b(?:model|llm|neural network)\b",
    "cloud": r"云端|云朵|云层|云|\bclouds?\b",
    "water": r"水滴|水面|水蒸气|水|\bwater\b",
    "rain": r"雨滴|雨水|降雨|雨|\brain\b",
}
TERMS = re.compile("|".join(f"(?P<{kind}>{expr})" for kind, expr in SUBJECTS.items()), re.IGNORECASE)

# A process step can stand for an action. Keep these verbs out of the device/endpoint parser.
STEPS = {
    "parcel": r"包裹|快件|货物|\b(?:parcel|shipment|package)\b",
    "search": r"搜索|检索|查询|\b(?:search|lookup|query|retrieval|retrieve)\b",
    "filter": r"过滤|筛选|清洗|\b(?:filter|cleanup|cleaning|sift)\b",
    "analytics": r"分析|统计|指标|看板|\b(?:analytics|analyze|analyse|metrics|dashboard)\b",
    "queue": r"队列|排队|消息流|\b(?:queue|stream|buffer)\b",
    "document": r"提交|申请|填表|\b(?:submit|apply|submission)\b",
    "review": r"复核|审核|审批|评估|检验|质检|校验|\b(?:review|approve|verify|evaluate|inspect|check|test)\b",
    "payment": r"付款|支付|转账|打款|\b(?:pay|payment|payout)\b",
    "database": r"收集|采集|入库|\b(?:collect|collection|capture)\b",
    "training": r"\b(?:train|retrain)\b",
    "deploy": r"部署|发布|上线|\b(?:deploy|ship|release)\b",
}


def subject_for(label):
    for catalog in (SUBJECTS, STEPS):
        for kind, expr in catalog.items():
            if re.search(expr, label, re.IGNORECASE):
                return kind
    return "node"


def subjects(text):
    return [(m.lastgroup, m[0]) for m in TERMS.finditer(text)]
