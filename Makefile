.PHONY: help install dev test lint format clean build publish

# 默认目标
help:
	@echo "SCA Skill 开发命令"
	@echo ""
	@echo "  install    安装项目依赖"
	@echo "  dev       设置开发环境"
	@echo "  test      运行测试"
	@echo "  lint      代码质量检查"
	@echo "  format    代码格式化"
	@echo "  build     构建包"
	@echo "  clean     清理构建文件"
	@echo "  publish   发布到PyPI"
	@echo ""

# 安装项目依赖
install:
	pip install -e .

# 设置开发环境
dev:
	bash setup-dev.sh

# 运行测试
test:
	python -m pytest tests/ -v --cov=sca_skill --cov-report=html

# 代码质量检查
lint:
	flake8 sca_skill/ tests/
	mypy sca_skill/
	black --check sca_skill/ tests/

# 代码格式化
format:
	black sca_skill/ tests/
	isort sca_skill/ tests/

# 清理构建文件
clean:
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	rm -rf htmlcov/
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/

# 构建包
build: clean
	python -m build

# 发布到PyPI（测试）
publish-test: build
	twine upload --repository testpypi dist/*

# 发布到PyPI
publish: build
	twine upload dist/*

# 运行开发服务器
server:
	uvicorn sca_skill.api.server:create_app --host 0.0.0.0 --port 8000 --reload

# 预提交检查
pre-commit:
	pre-commit run --all-files

# 生成文档
docs:
	mkdocs build

# 本地预览文档
docs-serve:
	mkdocs serve