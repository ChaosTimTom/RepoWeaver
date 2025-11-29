import ast
import os
import re

import networkx as nx

from logger import get_logger

LOG = get_logger()


class GraphEngine:
    def __init__(self):
        self.graph = nx.DiGraph()

    def build_graph(self, repo_path: str):
        LOG.info("Building symbol graph for %s", repo_path)
        self.graph.clear()
        
        for root, dirs, files in os.walk(repo_path):
            if any(x in root for x in ["node_modules", ".git", "__pycache__"]):
                continue
                
            for file in files:
                file_path = os.path.join(root, file)
                if file.endswith(".py"):
                    self._process_python(file_path)
                elif file.endswith((".js", ".ts", ".jsx", ".tsx")):
                    self._process_js(file_path)
        LOG.info(
            "Graph built with %s nodes and %s edges",
            self.graph.number_of_nodes(),
            self.graph.number_of_edges(),
        )

    def _process_python(self, path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            tree = ast.parse(content)
            
            self.graph.add_node(path, type="file")
            
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    func_name = node.name
                    node_id = f"{path}::{func_name}"
                    self.graph.add_node(node_id, type="function")
                    self.graph.add_edge(path, node_id, type="defines")
                elif isinstance(node, ast.ClassDef):
                    class_name = node.name
                    node_id = f"{path}::{class_name}"
                    self.graph.add_node(node_id, type="class")
                    self.graph.add_edge(path, node_id, type="defines")
                elif isinstance(node, ast.Import) or isinstance(node, ast.ImportFrom):
                    # Simplified import handling
                    pass
        except Exception as exc:
            LOG.warning("Failed to parse python file %s: %s", path, exc)

    def _process_js(self, path):
        # Very basic regex based for now
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            
            self.graph.add_node(path, type="file")
            
            # Find functions
            funcs = re.findall(r'function\s+(\w+)', content)
            for func in funcs:
                node_id = f"{path}::{func}"
                self.graph.add_node(node_id, type="function")
                self.graph.add_edge(path, node_id, type="defines")
                
            # Find imports (simplified)
            imports = re.findall(r'import\s+.*?from\s+[\'"](.+?)[\'"]', content)
            for imp in imports:
                # Try to resolve path? For now just add edge if we can guess
                pass
        except Exception as exc:
            LOG.warning("Failed to parse JS file %s: %s", path, exc)

    def get_related(self, file_path: str) -> list:
        if file_path in self.graph:
            return list(self.graph.neighbors(file_path))
        return []
