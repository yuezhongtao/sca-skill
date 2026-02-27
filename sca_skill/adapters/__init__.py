"""
工具适配器模块

提供面向不同智能编程工具的结果格式转换适配器。
"""

from .claude_code_adapter import ClaudeCodeAdapter
from .codebuddy_adapter import CodeBuddyAdapter
from .base_adapter import BaseAdapter

__all__ = [
    'BaseAdapter',
    'ClaudeCodeAdapter',
    'CodeBuddyAdapter',
]
