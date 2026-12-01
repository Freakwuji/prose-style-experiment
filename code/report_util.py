#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""报告分节替换的公共工具：保证"只替换本节"，不会吃掉后面新加的节。"""
import re

_SECTION = re.compile(r"(?m)^(### 4\.\d+|## 5 )")


def replace_section(text, heading, new_section):
    """把以 heading 开头的那一节整体换掉（含到下一个 ### 4.x / ## 5 之前）。

    heading 形如 "### 4.19"；若不存在则插在 "## 5 讨论" 之前。
    """
    i = text.find(heading)
    if i < 0:
        j = text.find("## 5 讨论")
        assert j > 0
        return text[:j] + new_section + text[j:]
    m = _SECTION.search(text, i + len(heading))
    end = m.start() if m else text.find("## 5 讨论")
    assert end > i
    # 保留 end 前的空行结构
    return text[:i] + new_section + text[end:]
