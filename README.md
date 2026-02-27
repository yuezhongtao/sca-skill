# SCA Skill - 通用代码成分分析技能

一个通用的代码成分分析（SCA）Python包，提供开源依赖检测、代码度量分析和工具集成能力。支持Claude Code、CodeBuddy等智能编程工具调用。

## 功能特性

- 🔍 **依赖检测**: 自动检测项目中的开源软件依赖和间接依赖关系
- 📊 **代码度量**: 统计代码行数、文件数量、复杂度等基础度量指标
- 🔌 **插件架构**: 模块化插件架构，支持扩展新的分析能力
- 🌐 **工具集成**: 提供RESTful API和命令行接口，支持多种工具集成
- 🚀 **高性能**: 优化的分析算法，支持大规模项目分析

## 快速开始

### 安装

```bash
# 从源码安装
pip install .

# 或者使用开发模式安装
pip install -e .
```

### 基本使用

#### 命令行使用

```bash
# 分析当前目录
sca-analyze .

# 分析指定项目目录
sca-analyze /path/to/project

# 只执行依赖检测
sca-analyze . --type dependency_detection

# 输出JSON格式结果
sca-analyze . --format json
```

#### Python API使用

```python
from sca_skill import SCAnalyzer

# 创建分析器实例
analyzer = SCAnalyzer()

# 分析项目
results = analyzer.analyze_project("/path/to/project")

# 查看分析结果
for plugin_name, result in results.items():
    print(f"{plugin_name}: {result.success}")
    if result.success:
        print(f"Data: {result.data}")
```

#### API服务器使用

```bash
# 启动API服务器
uvicorn sca_skill.api.server:create_app --host 0.0.0.0 --port 8000

# 发送分析请求
curl -X POST http://localhost:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{"project_path": "/path/to/project"}'
```

## 项目结构

```
sca_skill/
├── core/           # 核心分析框架
│   ├── analyzer.py    # 主分析器类
│   └── plugin_base.py  # 插件基类定义
├── plugins/        # 分析插件
│   ├── dependency_detection/  # 依赖检测插件
│   └── code_metrics/         # 代码度量插件
├── api/            # API接口模块
│   ├── server.py   # FastAPI服务器
│   └── models.py   # 数据模型
├── cli/            # 命令行接口
│   └── main.py     # CLI主程序
└── __init__.py     # 包初始化
```

## 开发指南

### 添加新的分析插件

1. 在 `plugins/` 目录下创建新的插件模块
2. 继承 `AnalysisPlugin` 基类
3. 实现必要的抽象方法
4. 注册插件到分析框架

### 扩展支持的语言

项目支持通过插件扩展对新的编程语言的支持。每个语言插件需要实现：

- 依赖文件解析器
- 代码分析器
- 度量指标计算

## 许可证

MIT License

## 贡献

欢迎提交Issue和Pull Request来改进这个项目！