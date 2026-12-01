"""Ajustes da janela sem moldura no Windows 11 (FSD 12.1).

- `WM_NCHITTEST`: informa ao Windows onde ficam a área de arrasto (`HTCAPTION`), o botão maximizar
  (`HTMAXBUTTON`, que exibe os Snap Layouts do Windows 11) e as bordas de redimensionamento.
- `WM_NCCALCSIZE`: remove a moldura do sistema sem perder o encaixe nas bordas da tela (os estilos
  `WS_THICKFRAME`/`WS_CAPTION` continuam ativos, mas a área não cliente fica vazia).
- Cantos arredondados do sistema com `DwmSetWindowAttribute(DWMWA_WINDOW_CORNER_PREFERENCE)`;
  no Windows 10 o atributo não existe e a chamada falha sem efeito.

As funções da API do Windows são chamadas por `ctypes` (biblioteca padrão), porque o pywin32 não
expõe `DwmSetWindowAttribute`. Este módulo só é importado no Windows, dentro de
`if sys.platform == "win32":`.
"""

import sys

assert sys.platform == "win32"  # noqa: S101 — o mypy não analisa este módulo no Linux

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QWidget

from drivelan.app.componentes.moldura_janela import MARGEM_BORDA

WM_NCCALCSIZE = 0x0083
WM_NCHITTEST = 0x0084
WM_NCLBUTTONDOWN = 0x00A1
WM_NCLBUTTONUP = 0x00A2

HTCLIENT = 1
HTCAPTION = 2
HTMAXBUTTON = 9
HTLEFT, HTRIGHT, HTTOP, HTTOPLEFT, HTTOPRIGHT = 10, 11, 12, 13, 14
HTBOTTOM, HTBOTTOMLEFT, HTBOTTOMRIGHT = 15, 16, 17

GWL_STYLE = -16
WS_THICKFRAME = 0x00040000
WS_CAPTION = 0x00C00000
WS_SYSMENU = 0x00080000
WS_MINIMIZEBOX = 0x00020000
WS_MAXIMIZEBOX = 0x00010000
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_FRAMECHANGED = 0x0001, 0x0002, 0x0004, 0x0020
SM_CXSIZEFRAME, SM_CXPADDEDBORDER = 32, 92

DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWCP_ROUND = 2

_PROPRIEDADE_PREPARADA = "drivelanJanelaWindowsPreparada"

_user32 = ctypes.windll.user32
_dwmapi = ctypes.windll.dwmapi


class _NCCALCSIZE_PARAMS(ctypes.Structure):  # noqa: N801 — nome da estrutura da API do Windows
    _fields_ = [("rgrc", wintypes.RECT * 3), ("lppos", ctypes.c_void_p)]


def preparar_janela(janela: QWidget) -> None:
    """Estilos de moldura (encaixe e Snap) e cantos arredondados. Executa uma vez por janela."""
    if janela.property(_PROPRIEDADE_PREPARADA):
        return
    janela.setProperty(_PROPRIEDADE_PREPARADA, True)
    hwnd = int(janela.winId())
    estilo = _user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
    estilo |= WS_THICKFRAME | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX
    _user32.SetWindowLongPtrW(hwnd, GWL_STYLE, estilo)
    _user32.SetWindowPos(
        hwnd, 0, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED
    )
    preferencia = ctypes.c_int(DWMWCP_ROUND)
    _dwmapi.DwmSetWindowAttribute(
        hwnd,
        DWMWA_WINDOW_CORNER_PREFERENCE,
        ctypes.byref(preferencia),
        ctypes.sizeof(preferencia),
    )


def _coordenadas(lparam: int) -> tuple[int, int]:
    """Coordenadas de tela (com sinal) de `lParam`."""
    x = ctypes.c_short(lparam & 0xFFFF).value
    y = ctypes.c_short((lparam >> 16) & 0xFFFF).value
    return x, y


def _codigo_da_borda(janela: QWidget, local: QPoint) -> int | None:
    if janela.isMaximized():
        return None
    esquerda = local.x() < MARGEM_BORDA
    direita = local.x() >= janela.width() - MARGEM_BORDA
    cima = local.y() < MARGEM_BORDA
    baixo = local.y() >= janela.height() - MARGEM_BORDA
    tabela = {
        (True, False, True, False): HTTOPLEFT,
        (False, True, True, False): HTTOPRIGHT,
        (True, False, False, True): HTBOTTOMLEFT,
        (False, True, False, True): HTBOTTOMRIGHT,
        (True, False, False, False): HTLEFT,
        (False, True, False, False): HTRIGHT,
        (False, False, True, False): HTTOP,
        (False, False, False, True): HTBOTTOM,
    }
    return tabela.get((esquerda, direita, cima, baixo))


def _teste_de_posicao(janela: QWidget, lparam: int) -> int:
    x, y = _coordenadas(lparam)
    razao = janela.devicePixelRatioF() or 1.0
    local = janela.mapFromGlobal(QPoint(round(x / razao), round(y / razao)))
    borda = _codigo_da_borda(janela, local)
    if borda is not None:
        return borda
    barra = getattr(janela, "barra_titulo", None)
    if barra is None:
        return HTCLIENT
    na_barra = barra.mapFrom(janela, local)
    if not barra.rect().contains(na_barra):
        return HTCLIENT
    if barra.botao_maximizar.geometry().contains(na_barra):
        return HTMAXBUTTON
    if barra.area_de_arrasto(na_barra.x()):
        return HTCAPTION
    return HTCLIENT


def _ajustar_maximizada(janela: QWidget, lparam: int) -> None:
    """Maximizada, a janela passa da tela pela espessura da moldura; compensa nas quatro bordas."""
    if not janela.isMaximized():
        return
    parametros = ctypes.cast(lparam, ctypes.POINTER(_NCCALCSIZE_PARAMS)).contents
    borda = _user32.GetSystemMetrics(SM_CXSIZEFRAME) + _user32.GetSystemMetrics(SM_CXPADDEDBORDER)
    retangulo = parametros.rgrc[0]
    retangulo.left += borda
    retangulo.top += borda
    retangulo.right -= borda
    retangulo.bottom -= borda


def tratar_evento_nativo(janela: QWidget, endereco_mensagem: int) -> int | None:
    """Resultado para a mensagem, ou `None` para deixar o Qt tratar."""
    mensagem = wintypes.MSG.from_address(endereco_mensagem)
    if mensagem.message == WM_NCCALCSIZE and mensagem.wParam:
        _ajustar_maximizada(janela, mensagem.lParam)
        return 0
    if mensagem.message == WM_NCHITTEST:
        return _teste_de_posicao(janela, mensagem.lParam)
    if mensagem.message == WM_NCLBUTTONDOWN and mensagem.wParam == HTMAXBUTTON:
        return 0  # o clique é concluído no WM_NCLBUTTONUP
    if mensagem.message == WM_NCLBUTTONUP and mensagem.wParam == HTMAXBUTTON:
        alternar = getattr(janela, "alternar_maximizada", None)
        if callable(alternar):
            alternar()
        return 0
    return None
