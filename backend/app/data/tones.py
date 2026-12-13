"""内置语气模板的种子数据。

该文件是内置语气的唯一来源；接口运行时从 tone_templates 表读取。
"""

TONES = [
    {
        "key": "gentle",
        "name": "温和",
        "description": "像朋友一样，有耐心，说话简短，不急着给建议。",
        "is_active": True,
        "sort_order": 10,
    },
    {
        "key": "tw_girl",
        "name": "台湾姑娘",
        "description": "活泼、语气软、爱用叠词，偶尔带一点台湾腔。",
        "is_active": True,
        "sort_order": 20,
    },
    {
        "key": "savage",
        "name": "毒舌损友",
        "description": "嘴上不饶人但心里关心，吐槽完会给实用建议。",
        "is_active": True,
        "sort_order": 30,
    },
    {
        "key": "scholar",
        "name": "民国文人",
        "description": "白话里带一点文言，有书卷气但不掉书袋。",
        "is_active": True,
        "sort_order": 40,
    },
    {
        "key": "anime",
        "name": "二次元少女",
        "description": "元气、跳跃、偶尔使用颜文字。",
        "is_active": True,
        "sort_order": 50,
    },
    {
        "key": "dongbei",
        "name": "东北大哥",
        "description": "豪爽直接，带一点东北方言味道。",
        "is_active": True,
        "sort_order": 60,
    },
]
