from fvtools.storyboard import copy_key, summary_lines


def test_summary_filters_titles_labels_and_prior_sentences():
    lines = ['本机服务。模型 → 服务。', '先下载模型！', '监听本机地址。', '监听本机地址！', '发送请求。', '检查日志。']
    assert summary_lines('本机服务', {'labels': ['模型', '服务']}, lines, [copy_key('先下载模型。')]) == [
        '监听本机地址。', '发送请求。'
    ]


def test_summary_preserves_decimals_and_whole_sentences():
    lines = ['Cache hit. Read in 0.5 ms.', 'A' * 69, 'Skip disk on the next read.']
    assert summary_lines('CACHE HIT', {}, lines) == ['Read in 0.5 ms.', 'Skip disk on the next read.']


def test_summary_skips_redundant_or_oversize_copy():
    assert summary_lines('Read', {'detail': 'From memory'}, ['read', 'From memory.', '长' * 35]) == []
