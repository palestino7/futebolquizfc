"""Publicacao oficial (Graph API da Meta): Reel no Instagram e na Pagina do Facebook, comentarios e metricas.

O video sobe direto do runner (upload resumivel da Meta): nao precisa hospedar o arquivo em lugar nenhum.
O token vai sempre no cabecalho Authorization (nunca no endereco, para nao vazar em log).
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import httpx

from fqfc.config import GRAPH_VERSION

GRAPH = f"https://graph.facebook.com/{GRAPH_VERSION}"


class MetaError(RuntimeError):
    def __init__(self, msg: str, code: int | None = None, status: int | None = None) -> None:
        super().__init__(msg)
        self.code = code
        self.status = status


class Meta:
    def __init__(self, token: str, ig_user_id: str, page_id: str, disclose_ai: bool = True) -> None:
        self.token = token
        self.ig = ig_user_id
        self.page = page_id
        self.disclose_ai = disclose_ai
        self.http = httpx.Client(timeout=120)
        self._page_token: str | None = None

    # ------------------------------------------------------------------ base
    def _call(self, method: str, path: str, token: str | None = None, **kw: Any) -> dict[str, Any]:
        last: Exception | None = None
        for attempt in range(4):
            try:
                r = self.http.request(method, f"{GRAPH}/{path.lstrip('/')}",
                                      headers={"Authorization": f"Bearer {token or self.token}"}, **kw)
                data = r.json() if r.content else {}
                if r.status_code < 400 and "error" not in data:
                    return data
                err = data.get("error", {}) if isinstance(data, dict) else {}
                code = err.get("code")
                exc = MetaError(f"Graph {r.status_code} code={code}: {err.get('message', r.text[:200])}", code,
                                r.status_code)
                if r.status_code in (429, 500, 502, 503, 504) or code in (1, 2, 4, 17, 32, 613):
                    last = exc
                    time.sleep(10 * (attempt + 1))
                    continue
                raise exc
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last = exc
                time.sleep(10 * (attempt + 1))
        raise MetaError(f"falhou apos tentativas: {last}")

    def page_token(self) -> str:
        if not self._page_token:
            self._page_token = self._call("GET", self.page, params={"fields": "access_token"})["access_token"]
        return self._page_token

    def _upload(self, url: str, token: str, path: Path) -> None:
        data = path.read_bytes()
        for attempt in range(3):
            r = self.http.post(url, content=data, headers={"Authorization": f"OAuth {token}", "offset": "0",
                                                           "file_size": str(len(data))}, timeout=600)
            if r.status_code < 300:
                return
            time.sleep(15 * (attempt + 1))
        raise MetaError(f"upload falhou ({r.status_code}): {r.text[:200]}")

    # ------------------------------------------------------------------ Instagram
    def recent_media(self, limit: int = 15) -> list[dict]:
        return self._call("GET", f"{self.ig}/media",
                          params={"fields": "id,caption,permalink,timestamp,media_type", "limit": limit}).get("data", [])

    def find_by_caption(self, caption: str) -> dict | None:
        head = caption.strip()[:80]
        for m in self.recent_media():
            if (m.get("caption") or "").strip()[:80] == head:
                return m
        return None

    def ig_publish_reel(self, video: Path, caption: str) -> dict:
        """Cria o container, sobe o video, espera processar e publica. Nunca publica duas vezes."""
        already = self.find_by_caption(caption)
        if already:
            return already
        body = {"media_type": "REELS", "upload_type": "resumable", "caption": caption, "share_to_feed": "true"}
        if self.disclose_ai:
            body["is_ai_generated"] = "true"  # narracao por voz sintetica: rotulo nao reduz alcance (Meta, dez/2026)
        c = self._call("POST", f"{self.ig}/media", data=body)
        cid = c["id"]
        self._upload(c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{GRAPH_VERSION}/{cid}", self.token,
                     video)
        for _ in range(60):
            st = self._call("GET", cid, params={"fields": "status_code,status"})
            code = str(st.get("status_code", "")).upper()
            if code == "FINISHED":
                break
            if code in ("ERROR", "EXPIRED"):
                raise MetaError(f"container {cid} {code}: {st.get('status')}")
            if code == "PUBLISHED":
                return self.find_by_caption(caption) or {"id": cid}
            time.sleep(10)
        else:
            raise MetaError(f"container {cid} nao terminou de processar")
        try:
            mid = self._call("POST", f"{self.ig}/media_publish", data={"creation_id": cid})["id"]
        except MetaError:
            time.sleep(20)  # pode ter publicado mesmo com erro de rede: confere antes de qualquer coisa
            found = self.find_by_caption(caption)
            if found:
                return found
            raise
        return self._call("GET", mid, params={"fields": "id,permalink,timestamp"})

    def ig_comments(self, media_id: str) -> list[dict]:
        out, after = [], None
        for _ in range(10):
            params = {"fields": "id,text,username,timestamp,hidden", "limit": 50}
            if after:
                params["after"] = after
            r = self._call("GET", f"{media_id}/comments", params=params)
            out += r.get("data", [])
            after = r.get("paging", {}).get("cursors", {}).get("after") if r.get("paging", {}).get("next") else None
            if not after:
                break
        return out

    def ig_reply(self, comment_id: str, message: str) -> str:
        return self._call("POST", f"{comment_id}/replies", data={"message": message})["id"]

    def ig_hide(self, comment_id: str) -> None:
        self._call("POST", comment_id, data={"hide": "true"})

    def ig_insights(self, media_id: str) -> dict[str, float]:
        metrics = ["reach", "views", "saved", "shares", "likes", "comments", "total_interactions",
                   "ig_reels_avg_watch_time", "ig_reels_video_view_total_time"]
        out: dict[str, float] = {}
        try:
            r = self._call("GET", f"{media_id}/insights", params={"metric": ",".join(metrics)})
            for d in r.get("data", []):
                out[d["name"]] = float(d.get("values", [{}])[0].get("value", 0) or 0)
            return out
        except MetaError:
            pass
        for m in metrics:  # alguma metrica indisponivel: pega uma a uma
            try:
                r = self._call("GET", f"{media_id}/insights", params={"metric": m})
                if r.get("data"):
                    out[m] = float(r["data"][0].get("values", [{}])[0].get("value", 0) or 0)
            except MetaError:
                continue
        return out

    def ig_account(self) -> dict:
        return self._call("GET", self.ig, params={"fields": "username,followers_count,media_count"})

    # ------------------------------------------------------------------ Facebook (Pagina)
    def fb_find_by_caption(self, caption: str) -> str | None:
        r = self._call("GET", f"{self.page}/video_reels", token=self.page_token(),
                       params={"fields": "id,description", "limit": 15})
        head = caption.strip()[:80]
        for v in r.get("data", []):
            if (v.get("description") or "").strip()[:80] == head:
                return v["id"]
        return None

    def fb_publish_reel(self, video: Path, caption: str) -> str:
        found = self.fb_find_by_caption(caption)
        if found:
            return found
        token = self.page_token()
        start = self._call("POST", f"{self.page}/video_reels", token=token, data={"upload_phase": "start"})
        vid = start["video_id"]
        self._upload(start.get("upload_url") or f"https://rupload.facebook.com/video-upload/{GRAPH_VERSION}/{vid}",
                     token, video)
        self._call("POST", f"{self.page}/video_reels", token=token,
                   data={"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                         "description": caption})
        return vid
