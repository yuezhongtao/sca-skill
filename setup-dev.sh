#!/bin/bash

# SCA Skill 开发环境设置脚本
# 自动创建虚拟环境并安装开发依赖

set -e

echo "🚀 设置SCA Skill开发环境..."

# 检查Python版本
PYTHON_VERSION=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
echo "📋 Python版本: $PYTHON_VERSION"

if [ "$PYTHON_VERSION" != "3.12" ]; then
    echo "⚠️  警告: 推荐使用Python 3.12，当前版本为 $PYTHON_VERSION"
fi

# 创建虚拟环境
if [ ! -d "venv" ]; then
    echo "📁 创建虚拟环境..."
    python3 -m venv venv
else
    echo "📁 虚拟环境已存在"
fi

# 激活虚拟环境
echo "🔧 激活虚拟环境..."
source venv/bin/activate

# 升级pip
echo "📦 升级pip..."
pip install --upgrade pip

# 安装项目依赖
echo "📦 安装项目依赖..."
pip install -e .

# 安装开发依赖
echo "🔧 安装开发依赖..."
pip install -r requirements-dev.txt

# 安装预提交钩子
echo "🔍 设置预提交钩子..."
pre-commit install

# 运行测试
echo "🧪 运行基础测试..."
python -m pytest tests/ -v --tb=short

echo "✅ 开发环境设置完成！"
echo ""
echo "📝 使用说明："
echo "   激活虚拟环境: source venv/bin/activate"
echo "   运行测试: python -m pytest tests/"
echo "   格式化代码: black sca_skill/ tests/"
echo "   类型检查: mypy sca_skill/"
echo "   启动API服务器: uvicorn sca_skill.api.server:create_app --reload"
echo ""