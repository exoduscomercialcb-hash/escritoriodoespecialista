"""Cliente do Power CRM, somente leitura (relatório de cotações)."""
from __future__ import annotations

import logging
import time

import httpx2

log = logging.getLogger("escritorio")

URL = "https://api.powercrm.com.br/api/report/db/paginated"


class PowerCRMErro(RuntimeError):
    pass


class ClientePowerCRM:
    def __init__(self, token: str, *, http: httpx2.Client | None = None, espera=time.sleep):
        self.http = http or httpx2.Client(timeout=300)
        self.cabecalho = {"Authorization": f"Bearer {token}"}
        self.espera = espera

    # 03/12: com 3 tentativas (5 e 10 s entre elas) a busca perdeu o Power CRM em 6 de 14 horários; uma página que falha
    # derruba os descontos da busca toda. Agora são 6 tentativas, esperando cada vez mais (no máximo uns 4 minutos).
    ESPERAS = (10, 20, 40, 60, 90)

    def pagina(self, de: str, ate: str, numero: int) -> list[dict]:
        """Uma página de cotações entre duas datas (AAAA-MM-DD)."""
        tentativas = len(self.ESPERAS) + 1
        for tentativa in range(tentativas):
            try:
                r = self.http.post(URL, headers=self.cabecalho,
                                   json={"from": de, "to": ate, "page": numero, "stringFilterTypeDate": 1})
            except httpx2.HTTPError as e:
                motivo = type(e).__name__
            else:
                if r.status_code in (401, 403):
                    raise PowerCRMErro(f"o Power CRM recusou o token (código {r.status_code})")
                if r.is_success:
                    try:
                        dados = r.json()
                    except ValueError:
                        dados = None
                    if isinstance(dados, dict):  # sem "items": fim das páginas (igual ao script atual)
                        return dados["items"] if isinstance(dados.get("items"), list) else []
                    motivo = "resposta sem JSON"
                else:
                    motivo = f"código {r.status_code}"
            # só o motivo (código ou tipo do erro): nunca o corpo da resposta, que tem dados de associados
            log.info("Power CRM: tentativa %d de %d falhou (%s)", tentativa + 1, tentativas, motivo)
            if tentativa < len(self.ESPERAS):
                self.espera(self.ESPERAS[tentativa])
        raise PowerCRMErro(f"o Power CRM não respondeu depois de {tentativas} tentativas")

    def fechar(self) -> None:
        self.http.close()
