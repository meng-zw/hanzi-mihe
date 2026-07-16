import json
import os
import uuid
from datetime import datetime
from pathlib import Path


class Storage:
    def __init__(self, base_dir):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, session_id):
        return self.base_dir / f"{session_id}.json"

    def _write(self, data):
        path = self._path(data["id"])
        tmp = self.base_dir / (data["id"] + ".json.tmp")
        tmp.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(tmp, path)

    def create_session(self):
        now = datetime.now()
        data = {
            "id": uuid.uuid4().hex,
            "name": now.strftime("%Y-%m-%d_%H-%M-%S"),
            "created_at": now.isoformat(),
            "messages": [],
        }
        self._write(data)
        return data

    def get_session(self, session_id):
        path = self._path(session_id)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def list_sessions(self):
        result = []
        for path in self.base_dir.glob("*.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            result.append(
                {
                    "id": data["id"],
                    "name": data["name"],
                    "created_at": data["created_at"],
                }
            )
        result.sort(key=lambda s: s["created_at"], reverse=True)
        return result

    def append_message(self, session_id, role, content):
        data = self.get_session(session_id)
        if data is None:
            raise KeyError(session_id)
        data["messages"].append({"role": role, "content": content})
        self._write(data)
        return data

    def delete_session(self, session_id):
        path = self._path(session_id)
        if path.exists():
            path.unlink()
            return True
        return False
