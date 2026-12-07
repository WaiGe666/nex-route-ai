import requests


class LocalApi:
    def __init__(self, base: str = "http://127.0.0.1:10101", token: str = "") -> None:
        self.base = base.rstrip("/")
        self.token = token

    def _headers(self) -> dict:
        return {"X-Local-Token": self.token}

    def status(self) -> dict:
        return requests.get(f"{self.base}/status", headers=self._headers(), timeout=5).json()

    def config(self) -> dict:
        return requests.get(f"{self.base}/config", headers=self._headers(), timeout=5).json()

    def save_config(self, cfg: dict) -> dict:
        return requests.put(f"{self.base}/config", json=cfg, headers=self._headers(), timeout=5).json()

    def whitelist(self) -> dict:
        return requests.get(f"{self.base}/whitelist", headers=self._headers(), timeout=5).json()

    def add_whitelist(self, client_id: str, name: str = "") -> dict:
        body = {"clientId": client_id, "name": name, "enable": True}
        return requests.post(f"{self.base}/whitelist", json=body, headers=self._headers(), timeout=5).json()

    def del_whitelist(self, client_id: str) -> dict:
        return requests.delete(f"{self.base}/whitelist/{client_id}", headers=self._headers(), timeout=5).json()

    def tasks(self) -> dict:
        return requests.get(f"{self.base}/tasks", headers=self._headers(), timeout=5).json()

    def kill(self, task_id: str) -> dict:
        return requests.post(f"{self.base}/tasks/{task_id}/kill", headers=self._headers(), timeout=5).json()

    def logs(self, lines: int = 200) -> dict:
        return requests.get(f"{self.base}/logs?lines={lines}", headers=self._headers(), timeout=5).json()

    def selfcheck(self) -> dict:
        return requests.post(f"{self.base}/selfcheck", headers=self._headers(), timeout=5).json()
