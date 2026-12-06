"""Cliente do Google (Drive e Planilhas) pela conta de serviço, somente leitura.

A chave da conta de serviço fica só no Render (GOOGLE_SERVICE_ACCOUNT_JSON). Ela nunca aparece em mensagem de erro nem
no registro: os erros dizem só o que fazer (ex.: "compartilhe a pasta com a conta de serviço").
A conta de serviço enxerga só o que foi compartilhado com ela (pastas dos comprovantes e dos prints, planilha do
Inside Sales).
"""
from __future__ import annotations

import base64
import json
import time
from urllib.parse import quote

import httpx2
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

TOKEN_URL = "https://oauth2.googleapis.com/token"
DRIVE = "https://www.googleapis.com/drive/v3"
SHEETS = "https://sheets.googleapis.com/v4/spreadsheets"
# Drive só leitura. Planilhas: leitura e escrita, mas a conta de serviço só escreve na planilha que foi compartilhada
# com ela como editora (a da conferência pelo Claude, 06/12); as demais continuam só leitura.
ESCOPOS = "https://www.googleapis.com/auth/drive.readonly https://www.googleapis.com/auth/spreadsheets"
LIMITE_DOWNLOAD = 20 * 1024 * 1024  # 20 MB: um print tem poucas centenas de KB


class GoogleErro(RuntimeError):
    pass


def _b64(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).rstrip(b"=").decode()


def ler_credencial(texto: str) -> dict:
    """Confere o JSON da conta de serviço sem nunca repetir o conteúdo dele."""
    try:
        c = json.loads(texto or "")
    except ValueError:
        raise GoogleErro("a chave do Google no Render (GOOGLE_SERVICE_ACCOUNT_JSON) não é um JSON válido: "
                         "cole de novo o conteúdo inteiro do arquivo .json") from None
    if not isinstance(c, dict) or c.get("type") != "service_account" or not c.get("private_key") \
            or not c.get("client_email"):
        raise GoogleErro("a chave do Google no Render não é de uma conta de serviço (falta client_email ou private_key)")
    return c


class ClienteGoogle:
    def __init__(self, credencial_json: str, *, http: httpx2.Client | None = None, relogio=time.time):
        self.cred = ler_credencial(credencial_json)
        self.email = self.cred["client_email"]
        self.http = http or httpx2.Client(timeout=120)
        self.relogio = relogio
        self._token: str | None = None
        self._vence = 0.0

    # ------------------------------------------------------------ login da conta de serviço

    def _assinatura(self) -> str:
        agora = int(self.relogio())
        cab = {"alg": "RS256", "typ": "JWT"}
        corpo = {"iss": self.email, "scope": ESCOPOS, "aud": TOKEN_URL, "iat": agora, "exp": agora + 3600}
        base = _b64(json.dumps(cab).encode()) + "." + _b64(json.dumps(corpo).encode())
        try:
            chave = serialization.load_pem_private_key(self.cred["private_key"].encode(), password=None)
        except (ValueError, TypeError):
            raise GoogleErro("a chave privada da conta de serviço está danificada: gere uma chave nova") from None
        return base + "." + _b64(chave.sign(base.encode(), padding.PKCS1v15(), hashes.SHA256()))

    def token(self) -> str:
        if self._token and self.relogio() < self._vence - 60:
            return self._token
        try:
            r = self.http.post(TOKEN_URL, data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                                                "assertion": self._assinatura()})
        except httpx2.HTTPError as e:
            raise GoogleErro(f"o Google não respondeu ao login da conta de serviço ({type(e).__name__})") from None
        if r.status_code in (400, 401):
            raise GoogleErro("o Google recusou a chave da conta de serviço (chave apagada ou de outro projeto): "
                             "gere uma chave nova e cole no Render")
        if not r.is_success:
            raise GoogleErro(f"o Google recusou o login da conta de serviço (código {r.status_code})")
        dados = r.json()
        self._token, self._vence = dados["access_token"], self.relogio() + int(dados.get("expires_in", 3600))
        return self._token

    def _get(self, url: str, params: dict | None = None, o_que: str = "a consulta") -> dict:
        return self._pedir(url, params, o_que).json()

    def _pedir(self, url: str, params: dict | None, o_que: str) -> httpx2.Response:
        try:
            r = self.http.get(url, params=params, headers={"Authorization": "Bearer " + self.token()})
        except httpx2.HTTPError as e:
            raise GoogleErro(f"o Google não respondeu a {o_que} ({type(e).__name__})") from None
        if r.status_code == 404:
            raise GoogleErro(f"{o_que}: não encontrado. Confira se foi compartilhado com {self.email}")
        if r.status_code == 403:
            texto = r.text[:2000]
            if "has not been used" in texto or "is disabled" in texto or "SERVICE_DISABLED" in texto:
                raise GoogleErro(f"{o_que}: a API do Google não está ativada no projeto (Biblioteca de APIs)")
            raise GoogleErro(f"{o_que}: sem permissão. Compartilhe com {self.email}")
        if not r.is_success:
            raise GoogleErro(f"{o_que}: o Google respondeu com erro (código {r.status_code})")
        return r

    # ------------------------------------------------------------ Drive e Planilhas (só leitura)

    def pasta(self, pasta_id: str) -> dict:
        return self._get(f"{DRIVE}/files/{pasta_id}", {"fields": "id,name,mimeType", "supportsAllDrives": "true"},
                         "a pasta do Drive")

    def arquivos(self, consulta: str, campos: str = "id,name,description,createdTime,mimeType,parents,webViewLink",
                 limite: int = 5000) -> list[dict]:
        """Lista arquivos pela consulta do Drive (ex.: "'<pasta>' in parents and trashed = false")."""
        saida, pagina = [], None
        while len(saida) < limite:
            params = {"q": consulta, "fields": f"nextPageToken,files({campos})", "pageSize": 1000,
                      "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}
            if pagina:
                params["pageToken"] = pagina
            dados = self._get(f"{DRIVE}/files", params, "a lista de arquivos do Drive")
            saida += dados.get("files") or []
            pagina = dados.get("nextPageToken")
            if not pagina:
                break
        return saida[:limite]

    def baixar(self, arquivo_id: str, limite: int = LIMITE_DOWNLOAD) -> bytes:
        """O conteúdo de um arquivo do Drive (alt=media; o escopo drive.readonly permite). Só leitura."""
        r = self._pedir(f"{DRIVE}/files/{arquivo_id}", {"alt": "media", "supportsAllDrives": "true"},
                        "o arquivo do Drive")
        if len(r.content) > limite:
            raise GoogleErro("o arquivo do Drive é grande demais para mostrar")
        return r.content

    def baixar_com_tipo(self, arquivo_id: str, limite: int = LIMITE_DOWNLOAD) -> tuple[bytes, str]:
        """O conteúdo e o tipo (Content-Type) do arquivo do Drive. Só leitura."""
        r = self._pedir(f"{DRIVE}/files/{arquivo_id}", {"alt": "media", "supportsAllDrives": "true"},
                        "o arquivo do Drive")
        if len(r.content) > limite:
            raise GoogleErro("o arquivo do Drive é grande demais")
        return r.content, (r.headers.get("content-type") or "").split(";")[0].strip().lower()

    def planilha(self, planilha_id: str) -> dict:
        return self._get(f"{SHEETS}/{planilha_id}", {"fields": "properties.title,sheets.properties.title"},
                         "a planilha")

    def valores(self, planilha_id: str, intervalo: str) -> list[list]:
        dados = self._get(f"{SHEETS}/{planilha_id}/values/{quote(intervalo, safe='!:')}", None, "a aba da planilha")
        return dados.get("values") or []

    def _enviar(self, metodo: str, url: str, params: dict | None, corpo: dict | None, o_que: str) -> dict:
        try:
            r = self.http.request(metodo, url, params=params, json=corpo,
                                  headers={"Authorization": "Bearer " + self.token()})
        except httpx2.HTTPError as e:
            raise GoogleErro(f"o Google não respondeu a {o_que} ({type(e).__name__})") from None
        if r.status_code == 404:
            raise GoogleErro(f"{o_que}: não encontrado. Confira se foi compartilhado com {self.email}")
        if r.status_code == 403:
            raise GoogleErro(f"{o_que}: sem permissão de edição. Compartilhe como editor com {self.email}")
        if not r.is_success:
            raise GoogleErro(f"{o_que}: o Google respondeu com erro (código {r.status_code})")
        return r.json() if r.content else {}

    def escrever(self, planilha_id: str, aba: str, linhas: list[list]) -> None:
        """Troca o conteúdo da aba pelas linhas (a 1ª é o título). Só funciona em planilha compartilhada como editora."""
        intervalo = quote(f"'{aba}'", safe="")
        self._enviar("POST", f"{SHEETS}/{planilha_id}/values/{intervalo}:clear", None, {}, "a aba da planilha")
        self._enviar("PUT", f"{SHEETS}/{planilha_id}/values/{quote(chr(39) + aba + chr(39) + '!A1', safe='!')}",
                     {"valueInputOption": "RAW"}, {"values": linhas}, "a aba da planilha")

    def fechar(self) -> None:
        self.http.close()
