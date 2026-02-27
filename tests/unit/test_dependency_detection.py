"""
依赖检测插件单元测试

测试 Python、JavaScript、Java 依赖检测器以及依赖树和元数据丰富功能。
"""

import pytest
import tempfile
import os
import json
from pathlib import Path

from sca_skill.plugins.dependency_detection import (
    PythonDependencyDetector,
    JavaScriptDependencyDetector,
    JavaDependencyDetector,
    DependencyTree,
)


# ─── PythonDependencyDetector 测试 ────────────────────────────────────


class TestPythonDependencyDetector:

    def test_detect_requirements_txt(self):
        detector = PythonDependencyDetector()
        with tempfile.TemporaryDirectory() as tmpdir:
            req_file = Path(tmpdir) / "requirements.txt"
            req_file.write_text("flask>=2.0.0\nrequests==2.28.0\nnumpy\n")

            result = detector.analyze(tmpdir)
            assert result.success is True
            deps = result.data.get("direct_dependencies", [])
            names = [d["name"] for d in deps]
            assert "flask" in names
            assert "requests" in names

    def test_detect_pyproject_toml(self):
        detector = PythonDependencyDetector()
        with tempfile.TemporaryDirectory() as tmpdir:
            pyproject = Path(tmpdir) / "pyproject.toml"
            pyproject.write_text(
                '[project]\nname = "test"\nversion = "1.0"\n'
                'dependencies = ["fastapi>=0.100.0", "pydantic>=2.0"]\n'
            )

            result = detector.analyze(tmpdir)
            assert result.success is True

    def test_no_dependency_files(self):
        detector = PythonDependencyDetector()
        with tempfile.TemporaryDirectory() as tmpdir:
            result = detector.analyze(tmpdir)
            assert result.success is True
            assert len(result.data.get("direct_dependencies", [])) == 0

    def test_plugin_properties(self):
        detector = PythonDependencyDetector()
        assert detector.name == "python_dependency_detector"
        assert "python" in detector.description.lower() or "Python" in detector.description


# ─── JavaScriptDependencyDetector 测试 ────────────────────────────────


class TestJavaScriptDependencyDetector:

    def test_detect_package_json(self):
        detector = JavaScriptDependencyDetector()
        with tempfile.TemporaryDirectory() as tmpdir:
            pkg = Path(tmpdir) / "package.json"
            pkg.write_text(json.dumps({
                "name": "test-app",
                "version": "1.0.0",
                "dependencies": {
                    "express": "^4.18.0",
                    "lodash": "^4.17.21"
                },
                "devDependencies": {
                    "jest": "^29.0.0"
                }
            }))

            result = detector.analyze(tmpdir)
            assert result.success is True
            deps = result.data.get("direct_dependencies", [])
            names = [d["name"] for d in deps]
            assert "express" in names
            assert "lodash" in names

    def test_no_package_json(self):
        detector = JavaScriptDependencyDetector()
        with tempfile.TemporaryDirectory() as tmpdir:
            result = detector.analyze(tmpdir)
            assert result.success is True


# ─── JavaDependencyDetector 测试 ──────────────────────────────────────


class TestJavaDependencyDetector:

    def test_detect_pom_xml(self):
        detector = JavaDependencyDetector()
        with tempfile.TemporaryDirectory() as tmpdir:
            pom = Path(tmpdir) / "pom.xml"
            pom.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>test-app</artifactId>
    <version>1.0.0</version>
    <dependencies>
        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-core</artifactId>
            <version>5.3.0</version>
        </dependency>
        <dependency>
            <groupId>junit</groupId>
            <artifactId>junit</artifactId>
            <version>4.13.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>""")

            result = detector.analyze(tmpdir)
            assert result.success is True
            deps = result.data.get("direct_dependencies", [])
            # 默认不包含test依赖
            names = [d["name"] for d in deps]
            assert "org.springframework:spring-core" in names

    def test_detect_build_gradle(self):
        detector = JavaDependencyDetector()
        with tempfile.TemporaryDirectory() as tmpdir:
            gradle = Path(tmpdir) / "build.gradle"
            gradle.write_text("""
plugins {
    id 'java'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter:3.0.0'
    testImplementation 'junit:junit:4.13.2'
}
""")

            result = detector.analyze(tmpdir)
            assert result.success is True
            deps = result.data.get("direct_dependencies", [])
            names = [d["name"] for d in deps]
            assert "org.springframework.boot:spring-boot-starter" in names

    def test_pom_with_properties(self):
        detector = JavaDependencyDetector()
        with tempfile.TemporaryDirectory() as tmpdir:
            pom = Path(tmpdir) / "pom.xml"
            pom.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <properties>
        <spring.version>5.3.0</spring.version>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-core</artifactId>
            <version>${spring.version}</version>
        </dependency>
    </dependencies>
</project>""")

            result = detector.analyze(tmpdir)
            assert result.success is True
            deps = result.data.get("direct_dependencies", [])
            assert len(deps) > 0
            assert deps[0]["version"] == "5.3.0"

    def test_no_java_files(self):
        detector = JavaDependencyDetector()
        with tempfile.TemporaryDirectory() as tmpdir:
            result = detector.analyze(tmpdir)
            assert result.success is True
            assert len(result.data.get("direct_dependencies", [])) == 0


# ─── DependencyTree 测试 ─────────────────────────────────────────────


class TestDependencyTree:

    def test_add_direct_dependency(self):
        tree = DependencyTree()
        node = tree.add_direct_dependency({"name": "flask", "version": "2.0.0"})
        assert node.name == "flask"
        assert len(tree.roots) == 1

    def test_add_transitive_dependency(self):
        tree = DependencyTree()
        tree.add_direct_dependency({"name": "flask", "version": "2.0.0"})
        child = tree.add_transitive_dependency("flask", {"name": "werkzeug", "version": "2.0.0"})
        assert child is not None
        assert child.depth == 1

    def test_add_transitive_to_nonexistent_parent(self):
        tree = DependencyTree()
        result = tree.add_transitive_dependency("nonexistent", {"name": "x", "version": "1.0"})
        assert result is None

    def test_build_from_flat_list(self):
        tree = DependencyTree()
        tree.build_from_flat_list(
            direct_deps=[
                {"name": "flask", "version": "2.0.0"},
                {"name": "requests", "version": "2.28.0"},
            ],
            transitive_deps=[
                {"name": "werkzeug", "version": "2.0.0", "parent": "flask"},
            ]
        )
        assert len(tree.roots) == 2
        all_deps = tree.get_all_dependencies()
        assert len(all_deps) == 3

    def test_get_statistics(self):
        tree = DependencyTree()
        tree.build_from_flat_list(
            direct_deps=[{"name": "a", "version": "1.0"}],
            transitive_deps=[{"name": "b", "version": "1.0", "parent": "a"}]
        )
        stats = tree.get_statistics()
        assert stats["total_dependencies"] == 2
        assert stats["direct_dependencies"] == 1
        assert stats["transitive_dependencies"] == 1

    def test_dependency_chain(self):
        tree = DependencyTree()
        tree.add_direct_dependency({"name": "a", "version": "1.0"})
        tree.add_transitive_dependency("a", {"name": "b", "version": "1.0"})
        chain = tree.get_dependency_chain("b")
        assert chain == ["a", "b"]

    def test_to_dict(self):
        tree = DependencyTree()
        tree.add_direct_dependency({"name": "a", "version": "1.0"})
        d = tree.to_dict()
        assert "roots" in d
        assert "statistics" in d
