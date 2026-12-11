"""Alertas ao analista responsável (M6): e-mail e WhatsApp, por provedor configurável.

Todo alerta fica gravado em `alertas` e aparece no painel. Se houver canal configurado, é
também enviado; a falha de um canal não impede o registro nem os outros canais.

O texto de um alerta nunca traz dado pessoal: só cliente, órgão, contrato e prazo.

WhatsApp: não há um provedor fixo. O adaptador abaixo faz um POST JSON
`{"para": "<número>", "mensagem": "<texto>"}` com `Authorization: Bearer <token>` no endereço
configurado — o formato de um webhook próprio ou de um intermediário. Para falar direto com a
API de um provedor específico, troque `CanalWhatsapp.enviar`.
"""

from __future__ import annotations

import smtplib
import ssl
from collections.abc import Sequence
from email.message import EmailMessage
from typing import Protocol

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Alerta, Caso, Cliente, Contrato, Usuario
from app.dominio.enums import StatusAlerta, TipoAlerta


class ErroDeEnvio(Exception):
    pass


class Canal(Protocol):
    nome: str

    def enviar(self, destinatario: Usuario, assunto: str, mensagem: str) -> None:
        """Envia ou levanta ErroDeEnvio."""


class CanalEmail:
    nome = "email"

    def __init__(self, host: str, porta: int, usuario: str, senha: str, remetente: str, tls: bool = True) -> None:
        self._host, self._porta, self._usuario, self._senha = host, porta, usuario, senha
        self._remetente, self._tls = remetente, tls

    def enviar(self, destinatario: Usuario, assunto: str, mensagem: str) -> None:
        email = EmailMessage()
        email["From"], email["To"], email["Subject"] = self._remetente, destinatario.email, f"[EQUILIBRA] {assunto}"
        email.set_content(mensagem)
        try:
            with smtplib.SMTP(self._host, self._porta, timeout=30) as servidor:
                if self._tls:
                    servidor.starttls(context=ssl.create_default_context())
                if self._usuario:
                    servidor.login(self._usuario, self._senha)
                servidor.send_message(email)
        except (OSError, smtplib.SMTPException) as erro:
            raise ErroDeEnvio(f"e-mail: {type(erro).__name__}") from erro


class CanalWhatsapp:
    nome = "whatsapp"

    def __init__(self, url: str, token: str, transporte: httpx.BaseTransport | None = None) -> None:
        self._url, self._token, self._transporte = url, token, transporte

    def enviar(self, destinatario: Usuario, assunto: str, mensagem: str) -> None:
        if not destinatario.whatsapp:
            raise ErroDeEnvio("whatsapp: o destinatário não tem número cadastrado")
        try:
            with httpx.Client(timeout=30, transport=self._transporte) as http:
                resposta = http.post(
                    self._url,
                    json={"para": destinatario.whatsapp, "mensagem": f"{assunto}\n\n{mensagem}"},
                    headers={"Authorization": f"Bearer {self._token}"} if self._token else {},
                )
        except httpx.HTTPError as erro:
            raise ErroDeEnvio(f"whatsapp: {type(erro).__name__}") from erro
        if resposta.status_code >= 300:
            raise ErroDeEnvio(f"whatsapp: o provedor respondeu {resposta.status_code}")


def canais_da_config(config: Config) -> list[Canal]:
    canais: list[Canal] = []
    if config.smtp_host and config.smtp_remetente:
        canais.append(
            CanalEmail(config.smtp_host, config.smtp_porta, config.smtp_usuario, config.smtp_senha, config.smtp_remetente, config.smtp_tls)
        )
    if config.whatsapp_url:
        canais.append(CanalWhatsapp(config.whatsapp_url, config.whatsapp_token))
    return canais


def emitir(
    db: Session,
    *,
    chave: str,
    tipo: TipoAlerta,
    assunto: str,
    mensagem: str,
    destinatario: Usuario | None,
    cliente: Cliente | None = None,
    contrato: Contrato | None = None,
    caso: Caso | None = None,
    canais: Sequence[Canal] = (),
) -> Alerta | None:
    """Registra o alerta e tenta os canais. Devolve None se o mesmo alerta (mesma chave) já
    foi emitido. Quem chama faz o commit."""
    if db.scalar(select(Alerta.id).where(Alerta.chave == chave)):
        return None
    alerta = Alerta(
        chave=chave[:120],
        tipo=tipo,
        assunto=assunto[:200],
        mensagem=mensagem,
        destinatario_id=destinatario.id if destinatario else None,
        cliente_id=cliente.id if cliente else None,
        contrato_id=contrato.id if contrato else None,
        caso_id=caso.id if caso else None,
    )
    enviados, erros = [], []
    if destinatario is not None and destinatario.ativo:
        for canal in canais:
            try:
                canal.enviar(destinatario, assunto, mensagem)
                enviados.append(canal.nome)
            except ErroDeEnvio as erro:
                erros.append(str(erro))
    alerta.canais = ", ".join(enviados) or None
    alerta.erro = "; ".join(erros) or None
    alerta.status = StatusAlerta.FALHOU if erros else (StatusAlerta.ENVIADO if enviados else StatusAlerta.REGISTRADO)
    db.add(alerta)
    db.flush()
    return alerta
