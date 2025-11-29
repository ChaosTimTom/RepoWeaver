import os
from typing import List, Dict

import diff_match_patch as dmp_module


class PatchEngine:
    def __init__(self, repo_root: str):
        self.repo_root = os.path.abspath(repo_root)
        self.dmp = dmp_module.diff_match_patch()

    def _is_safe_path(self, path: str) -> bool:
        abs_path = os.path.abspath(path)
        try:
            common = os.path.commonpath([abs_path, self.repo_root])
        except ValueError:
            return False
        return common == self.repo_root

    def apply_patches(self, patches: List[Dict[str, str]]) -> Dict[str, List[Dict[str, str]]]:
        results = []
        for patch in patches:
            path = patch.get("path")
            diff_text = patch.get("unified_diff")

            if not path or not diff_text:
                results.append({"path": path or "", "status": "error", "message": "Missing path or diff"})
                continue

            full_path = os.path.join(self.repo_root, path)

            if not self._is_safe_path(full_path):
                results.append({"path": path, "status": "error", "message": "Path outside repo root"})
                continue

            try:
                if os.path.exists(full_path):
                    with open(full_path, "r", encoding="utf-8") as fh:
                        original_content = fh.read()
                else:
                    original_content = ""

                patches_obj = self.dmp.patch_fromText(diff_text)
                new_content, applied_results = self.dmp.patch_apply(patches_obj, original_content)

                if all(applied_results):
                    with open(full_path, "w", encoding="utf-8") as fh:
                        fh.write(new_content)
                    results.append({"path": path, "status": "success"})
                else:
                    results.append({"path": path, "status": "error", "message": "Failed to apply patch cleanly"})
            except Exception as exc:
                results.append({"path": path, "status": "error", "message": str(exc)})

        return {"results": results}
