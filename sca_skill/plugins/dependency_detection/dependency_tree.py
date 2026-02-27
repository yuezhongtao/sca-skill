"""
依赖关系树构建

构建项目依赖之间的层次关系树，用于展示直接依赖和间接依赖。
"""

from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field


@dataclass
class DependencyNode:
    """依赖树节点"""
    name: str
    version: str
    scope: str = "compile"
    dep_type: str = "standard"
    specifier: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    children: List["DependencyNode"] = field(default_factory=list)
    depth: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "version": self.version,
            "scope": self.scope,
            "type": self.dep_type,
            "specifier": self.specifier,
            "metadata": self.metadata,
            "depth": self.depth,
            "children": [child.to_dict() for child in self.children],
        }


class DependencyTree:
    """依赖关系树"""

    def __init__(self):
        self.roots: List[DependencyNode] = []
        self._all_nodes: Dict[str, DependencyNode] = {}

    # ─── 构建 API ──────────────────────────────────────────────────────

    def add_direct_dependency(self, dep_info: Dict[str, Any]) -> DependencyNode:
        """
        添加直接依赖作为根节点

        Args:
            dep_info: 依赖信息字典，至少包含 name 和 version

        Returns:
            新创建的依赖节点
        """
        node = DependencyNode(
            name=dep_info.get("name", "unknown"),
            version=dep_info.get("version", "unknown"),
            scope=dep_info.get("scope", dep_info.get("type", "standard")),
            dep_type=dep_info.get("type", "standard"),
            specifier=dep_info.get("specifier", ""),
            metadata={k: v for k, v in dep_info.items()
                      if k not in ("name", "version", "scope", "type", "specifier")},
            depth=0,
        )
        self.roots.append(node)
        self._all_nodes[node.name] = node
        return node

    def add_transitive_dependency(self, parent_name: str,
                                  dep_info: Dict[str, Any]) -> Optional[DependencyNode]:
        """
        添加间接依赖到指定父节点

        Args:
            parent_name: 父依赖名称
            dep_info: 依赖信息字典

        Returns:
            新创建的依赖节点，如果父节点不存在则返回 None
        """
        parent = self._all_nodes.get(parent_name)
        if parent is None:
            return None

        node = DependencyNode(
            name=dep_info.get("name", "unknown"),
            version=dep_info.get("version", "unknown"),
            scope=dep_info.get("scope", dep_info.get("type", "transitive")),
            dep_type="transitive",
            specifier=dep_info.get("specifier", ""),
            metadata={k: v for k, v in dep_info.items()
                      if k not in ("name", "version", "scope", "type", "specifier")},
            depth=parent.depth + 1,
        )
        parent.children.append(node)
        self._all_nodes[node.name] = node
        return node

    def build_from_flat_list(self, direct_deps: List[Dict[str, Any]],
                             transitive_deps: Optional[List[Dict[str, Any]]] = None) -> None:
        """
        从扁平的依赖列表构建依赖树

        Args:
            direct_deps: 直接依赖列表
            transitive_deps: 间接依赖列表，每项需要包含 parent 字段
        """
        # 添加直接依赖
        for dep in direct_deps:
            self.add_direct_dependency(dep)

        # 添加间接依赖
        if transitive_deps:
            for dep in transitive_deps:
                parent_name = dep.get("parent", "")
                if parent_name:
                    self.add_transitive_dependency(parent_name, dep)

    # ─── 查询 API ──────────────────────────────────────────────────────

    def get_all_dependencies(self) -> List[Dict[str, Any]]:
        """获取所有依赖的扁平列表"""
        result: List[Dict[str, Any]] = []
        visited: Set[str] = set()
        for root in self.roots:
            self._collect_nodes(root, result, visited)
        return result

    def get_direct_dependencies(self) -> List[Dict[str, Any]]:
        """获取直接依赖列表"""
        return [root.to_dict() for root in self.roots]

    def get_transitive_dependencies(self) -> List[Dict[str, Any]]:
        """获取所有间接依赖"""
        result: List[Dict[str, Any]] = []
        visited: Set[str] = set()
        for root in self.roots:
            for child in root.children:
                self._collect_nodes(child, result, visited)
        return result

    def get_dependency_chain(self, dep_name: str) -> List[str]:
        """
        获取从根到指定依赖的依赖链路

        Args:
            dep_name: 依赖名称

        Returns:
            从根到该依赖的路径列表
        """
        for root in self.roots:
            chain = self._find_chain(root, dep_name, [])
            if chain:
                return chain
        return []

    def get_depth(self) -> int:
        """获取依赖树的最大深度"""
        if not self.roots:
            return 0
        return max(self._get_max_depth(root) for root in self.roots)

    # ─── 统计 API ──────────────────────────────────────────────────────

    def get_statistics(self) -> Dict[str, Any]:
        """获取依赖树统计信息"""
        all_deps = self.get_all_dependencies()
        direct_count = len(self.roots)
        transitive_count = len(all_deps) - direct_count
        scopes: Dict[str, int] = {}

        for dep in all_deps:
            scope = dep.get("scope", "unknown")
            scopes[scope] = scopes.get(scope, 0) + 1

        return {
            "total_dependencies": len(all_deps),
            "direct_dependencies": direct_count,
            "transitive_dependencies": transitive_count,
            "max_depth": self.get_depth(),
            "scopes": scopes,
        }

    # ─── 序列化 ────────────────────────────────────────────────────────

    def to_dict(self) -> Dict[str, Any]:
        """将整棵树转换为字典"""
        return {
            "roots": [root.to_dict() for root in self.roots],
            "statistics": self.get_statistics(),
        }

    # ─── 内部辅助方法 ──────────────────────────────────────────────────

    def _collect_nodes(self, node: DependencyNode,
                       result: List[Dict[str, Any]],
                       visited: Set[str]) -> None:
        """递归收集节点"""
        if node.name in visited:
            return
        visited.add(node.name)
        result.append(node.to_dict())
        for child in node.children:
            self._collect_nodes(child, result, visited)

    def _find_chain(self, node: DependencyNode, target: str,
                    current_chain: List[str]) -> List[str]:
        """递归查找依赖链"""
        current_chain = current_chain + [node.name]
        if node.name == target:
            return current_chain
        for child in node.children:
            chain = self._find_chain(child, target, current_chain)
            if chain:
                return chain
        return []

    def _get_max_depth(self, node: DependencyNode) -> int:
        """递归获取最大深度"""
        if not node.children:
            return node.depth
        return max(self._get_max_depth(child) for child in node.children)
