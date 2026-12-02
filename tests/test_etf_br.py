from unittest.mock import MagicMock, patch

import pytest

from preco_teto.services.etf_br import (
    EtfBrFetchError,
    _PUSH_RE,
    _concat_t_chunk,
    _find_performance_series_chunk_id,
    _find_series_chunk_id,
    _parse_etfsbrasil_html,
    _parse_latest_spread,
    _parse_quotation_52w,
    fetch_etf_br,
    pl_cota_from_spread,
)


@patch("preco_teto.services.etf_br.requests.get")
def test_fetch_etf_br_extrai_cotacao_vp_e_52w(mock_get, mock_etfsbrasil_divo11_html):
    mock_get.return_value = MagicMock(
        status_code=200,
        text=mock_etfsbrasil_divo11_html,
        raise_for_status=MagicMock(),
    )

    data = fetch_etf_br("divo11")

    assert data.ticker == "DIVO11"
    assert data.nome == "IT NOW IDIV FUNDO DE ÍNDICE"
    assert data.cotacao == pytest.approx(128.24)
    assert data.pl_cota == pytest.approx(128.09, rel=1e-3)
    assert data.premio_desconto_pct == pytest.approx(0.12, abs=0.01)
    assert data.low_52 == pytest.approx(98.74, rel=1e-3)
    assert data.high_52 == pytest.approx(141.84, rel=1e-3)
    assert data.pl_total_mm == pytest.approx(2250.16)
    assert data.taxa_adm_pct == pytest.approx(0.50)
    assert data.cotistas == 48778
    assert data.cnpj == "13.416.245/0001-46"
    assert data.indice == "IDIV"


@patch("preco_teto.services.etf_br.requests.get")
def test_fetch_etf_br_http_erro_levanta(mock_get):
    import requests

    mock_get.side_effect = requests.RequestException("timeout")

    with pytest.raises(EtfBrFetchError):
        fetch_etf_br("DIVO11")


def test_fetch_etf_br_html_sem_spread_levanta(mock_etfsbrasil_divo11_html):
    html = "<html><body><div class=\"quoteValue\">R$ 10,00</div></body></html>"

    with pytest.raises(EtfBrFetchError):
        _parse_etfsbrasil_html("DIVO11", html)


def test_parse_spread_deriva_pl_cota():
    vp = pl_cota_from_spread(128.24, 0.05943717435002327)
    assert vp == pytest.approx(128.16, rel=1e-3)


def test_parse_historico_52w(mock_etfsbrasil_divo11_html):
    pushes = _PUSH_RE.findall(mock_etfsbrasil_divo11_html)
    quot_id = _find_performance_series_chunk_id(pushes)
    blob = _concat_t_chunk(pushes, quot_id)
    low, high = _parse_quotation_52w(blob, 128.24)

    assert low == pytest.approx(98.74, rel=1e-3)
    assert high == pytest.approx(141.84, rel=1e-3)


def test_parse_latest_spread_fixture(mock_etfsbrasil_divo11_html):
    pushes = _PUSH_RE.findall(mock_etfsbrasil_divo11_html)
    spread_id = _find_series_chunk_id(pushes, "Spread entre o Pre")
    blob = _concat_t_chunk(pushes, spread_id)
    spread = _parse_latest_spread(blob)

    assert spread == pytest.approx(0.117, abs=0.001)


def test_fetch_etf_br_formato_push_separado(mock_etfsbrasil_divo11_push_separado_html):
    """Formato atual: o header ``<id>:T<len>,`` fica num push e os dados escapados no seguinte."""
    with patch("preco_teto.services.etf_br.requests.get") as mock_get:
        mock_get.return_value = MagicMock(
            status_code=200,
            text=mock_etfsbrasil_divo11_push_separado_html,
            raise_for_status=MagicMock(),
        )

        data = fetch_etf_br("divo11")

    assert data.ticker == "DIVO11"
    assert data.nome == "IT NOW IDIV FUNDO DE ÍNDICE RESPONSABILIDADE LIMITADA"
    assert data.cotacao == pytest.approx(125.55)
    assert data.pl_cota == pytest.approx(125.67, rel=1e-3)
    assert data.premio_desconto_pct == pytest.approx(-0.10, abs=0.01)
    assert data.low_52 == pytest.approx(113.12, rel=1e-3)
    assert data.high_52 == pytest.approx(148.05, rel=1e-3)
    assert data.pl_total_mm == pytest.approx(3059.4)
    assert data.taxa_adm_pct == pytest.approx(0.50)
    assert data.cotistas == 64496
    assert data.cnpj == "13.416.245/0001-46"
    assert data.indice == "Índice Dividendos BM&FBOVESPA (IDIV)"


def test_fetch_etf_br_formato_inline_lzstring(mock_etfsbrasil_cdib11_html):
    """Formato atual do site: séries LZString+JSON e dados de chunk inline no push do header."""
    from unittest.mock import MagicMock, patch

    with patch("preco_teto.services.etf_br.requests.get") as mock_get:
        mock_get.return_value = MagicMock(
            status_code=200,
            text=mock_etfsbrasil_cdib11_html,
            raise_for_status=MagicMock(),
        )

        data = fetch_etf_br("cdib11")

    assert data.ticker == "CDIB11"
    assert data.cotacao == pytest.approx(51.66)
    assert data.low_52 == pytest.approx(49.74, abs=0.01)
    assert data.high_52 == pytest.approx(51.66, abs=0.01)
    assert data.pl_cota == pytest.approx(51.61, abs=0.01)
    assert data.premio_desconto_pct == pytest.approx(0.0967, abs=0.01)
