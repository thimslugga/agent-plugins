"""English display labels for saved records and source citations."""
from functools import wraps
from source_presentation import SOURCE_LABELS


def with_source_labels(function):
    @wraps(function)
    def wrapped(data, *args, **kwargs):
        if (data.get('meta') or {}).get('language') != 'en':
            raise ValueError('Set meta.language to en and supply English study content.')
        source_token = SOURCE_LABELS.set(data.get('sourceLabels', {}))
        try:
            return function(data, *args, **kwargs)
        finally:
            SOURCE_LABELS.reset(source_token)
    return wrapped


CATEGORY_EN = dict(zip(
    ('英文缩写', '领域术语', '方法框架', '角色与流程', '指标与工具'),
    ('Abbreviations', 'Domain terms', 'Methods and frameworks', 'Roles and processes', 'Metrics and tools'),
))
ABILITY_EN = dict(zip(('记忆', '解释', '应用', '迁移'), ('Recall', 'Explain', 'Apply', 'Transfer')))


def english_enum(value):
    if isinstance(value, str):
        return CATEGORY_EN.get(value, ABILITY_EN.get(value, value))
    return value
