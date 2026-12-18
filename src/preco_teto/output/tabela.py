from __future__ import annotations

from rich.console import Console, Group, RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich import box

from preco_teto.formulas import (
    sinal_cobertura, sinal_p_fcf, sinal_peg, termometro_margem,
)
from preco_teto.output.alavancagem import linhas
from preco_teto.output.fundamentos import linha as linha_fundamentos

console = Console()


def _teto_row(label: str, valor: float | None, cotacao: float | None) -> tuple:
    if valor is None:
        return label, "—", "", ""
    fmt = f"R$ {valor:.2f}" if cotacao and cotacao > 1 else f"$ {valor:.2f}"
    if cotacao:
        pct = (valor - cotacao) / cotacao * 100
        pct_str = f"{pct:+.2f}%"
    else:
        pct_str = ""
    if cotacao and valor >= cotacao:
        return label, f"[green]{fmt}[/green]", f"[green]{pct_str}[/green]", "[green]✓[/green]"
    return label, f"[red]{fmt}[/red]", f"[red]{pct_str}[/red]", "[red]✗[/red]"


def _teto_row_usd(label: str, valor: float | None, cotacao: float | None) -> tuple:
    """Sempre formata em USD — peer _teto_row, sem branch R$."""
    if valor is None:
        return label, "—", "", ""
    fmt = f"$ {valor:.2f}"
    if cotacao:
        pct = (valor - cotacao) / cotacao * 100
        pct_str = f"{pct:+.2f}%"
    else:
        pct_str = ""
    if cotacao and valor >= cotacao:
        return label, f"[green]{fmt}[/green]", f"[green]{pct_str}[/green]", "[green]✓[/green]"
    return label, f"[red]{fmt}[/red]", f"[red]{pct_str}[/red]", "[red]✗[/red]"


def _valuation_table() -> Table:
    compact = console.width < 60
    table = Table(box=box.SIMPLE_HEAVY, expand=True, padding=(0, 1), pad_edge=False)
    table.add_column("Método", style="bold", overflow="fold", ratio=1 if compact else None)
    if not compact:
        table.add_column("Critério", style="dim", overflow="fold")
    table.add_column("Valor", justify="right", no_wrap=True)
    table.add_column("Pot." if compact else "Potencial", justify="right", no_wrap=True)
    table.add_column("Status", justify="center", no_wrap=True)
    return table


def _add_valuation_row(
    table: Table, label: str, value: str, potential: str, status: str,
) -> None:
    method, separator, criterion = label.partition(" (")
    method = method.rstrip()
    criterion = criterion.removesuffix(")")
    if len(table.columns) == 5:
        label_cells = (method, criterion)
    else:
        label_cells = (f"{method}\n[dim]{criterion}[/dim]" if separator else method,)
    if value == "—":
        potential = potential or "—"
        status = status or "—"
    table.add_row(*label_cells, value, potential, status)


def _print_dashboard(
    name: str, quote: str, table: Table,
    *sections: tuple[str, RenderableType], reference: str | None = None,
) -> None:
    header = Table.grid(expand=True, padding=(0, 1))
    header.add_column(ratio=1)
    header.add_column(justify="right", no_wrap=True)
    header.add_row(Text(name, style="bold"), Text(quote, style="bold cyan"))

    heading = Group(header, Text(reference, style="dim")) if reference else header
    valuation = Panel(table, title="Preço-teto", title_align="left", border_style="dim")
    indicators = [
        Panel(content, title=title, title_align="left", border_style="dim")
        for title, content in sections
    ]
    console.print()
    console.print()
    console.print(Panel(heading, border_style="dim"))
    if console.width < 120:
        console.print(Group(valuation, *indicators))
        return

    body = Table.grid(expand=True, padding=(0, 1), pad_edge=False)
    body.add_column(ratio=3)
    body.add_column(ratio=2)
    body.add_row(valuation, Group(*indicators))
    console.print(body)


def render_acao(ticker, cotacao, is_br, tetos: dict, indices, termometro=None, nome=None, dividend_yield=None, dy_medio=None, roe=None, roe_medio_5a=None, roe_tendencia=None, roe_r2=None, roe_ajustado=None, alavancagem=None, ultimo_dividendo=None, mes_ano_dividendo=None, fundamentos=None):
    moeda = "R$" if is_br else "$"
    t = _valuation_table()

    labels = {
        "teto_por_lucro": "Teto por Lucro  (heurística)",
        "teto_por_dy":    "Teto por DY     (DY médio 3a)",
        "teto_bazin":     f"Teto Bazin      ({'CDI dinâmico' if is_br else 'Fed Funds dinâmico'})",
        "teto_graham":    "Teto Graham     (LPA×VPA)",
        "teto_dcf":       "Teto DCF        (FCL/CAPM)",
        "teto_vpa_roe_taxa": "Teto VPA/ROE    (CDI/Fed Funds)",
        "teto_vpa_roe_inflacao": "Teto VPA/ROE    (IPCA/CPI)",
        "teto_margem":    "Teto Margem     (52w high/low)",
    }
    format_row = _teto_row if is_br else _teto_row_usd
    for key, label in labels.items():
        _add_valuation_row(t, *format_row(label, tetos.get(key), cotacao))

    sections = []
    profitability = []
    if roe is not None:
        profitability.append(f"ROE: {roe:.2f}%")
    if roe_medio_5a is not None:
        tendencia = f"{roe_tendencia:+.2f} p.p./ano" if roe_tendencia is not None else "—"
        confianca = f"{roe_r2:.2f}" if roe_r2 is not None else "—"
        ajustado = f"{roe_ajustado:.2f}%" if roe_ajustado is not None else "—"
        profitability.extend([
            f"ROE médio: {roe_medio_5a:.2f}%   Ajustado: {ajustado}",
            f"Tendência: {tendencia}   R²: {confianca}",
        ])
    if profitability:
        sections.append(("Rentabilidade (ROE)", Text("\n".join(profitability))))
    sections.append(("Endividamento", Text("\n".join(linhas(alavancagem, is_br)))))

    if is_br:
        macro = [f"CDI: {indices.cdi}%   IPCA: {indices.ipca}%"]
    else:
        macro = [f"Fed Funds: {indices.fed_funds}%   CPI: {indices.cpi}%"]
    if termometro:
        macro.append(f"Termômetro: {termometro}")
    if ultimo_dividendo is not None and mes_ano_dividendo is not None:
        dy_str = f"   DY: {dividend_yield:.2f}%" if dividend_yield else ""
        macro.append(f"Último div: {moeda} {ultimo_dividendo:.2f} ({mes_ano_dividendo}){dy_str}")
    sections.append(("Macro e dividendos", Text("\n".join(macro))))

    _print_dashboard(
        f"{ticker} • {nome}" if nome else ticker,
        f"Cotação: {moeda} {cotacao:.2f}", t, *sections,
        reference=linha_fundamentos(fundamentos),
    )

def render_fii(ticker, cotacao, tetos: dict, indices, termometro=None, nome=None,
               ultimo_dividendo=None, mes_ano_dividendo=None, dy_mensal=None,
               dividend_yield_12m=None):
    t = _valuation_table()

    for label, key in [
        ("Teto por DY  (heurística)", "teto_por_dy"),
        ("Teto DY 12m     (CDI)", "teto_por_dy_cdi_12m"),
        ("Teto Bazin   (proventos)", "teto_bazin"),
        ("VPA", "vpa"),
        ("Teto Margem  (52w high/low)", "teto_margem"),
    ]:
        _add_valuation_row(t, *_teto_row(label, tetos.get(key), cotacao))
    details = [f"CDI: {indices.cdi}%   IPCA: {indices.ipca}%"]
    if ultimo_dividendo is not None and mes_ano_dividendo is not None:
        dy = f" DY: {dy_mensal:.2f}%" if dy_mensal else ""
        details.append(f"Último div: R$ {ultimo_dividendo:.2f} ({mes_ano_dividendo}){dy}")
    if termometro:
        details.append(f"Termômetro: {termometro}")
    if dividend_yield_12m is not None:
        details.append(f"DY 12m: {dividend_yield_12m:.2f}%")
    _print_dashboard(
        f"{ticker} • {nome}" if nome else ticker,
        f"Cotação: R$ {cotacao:.2f}", t,
        ("Macro e rendimentos", Text("\n".join(details))),
    )


def render_etf(ticker, cotacao, tetos: dict, indices, termometro=None, nome=None,
               p_fcf_agregado=None, peg_agregado=None, cobertura_p_fcf=None, cobertura_peg=None):
    t = _valuation_table()
    _add_valuation_row(t, *_teto_row("Teto PL (-6%)", tetos.get("teto_pl"), cotacao))
    _add_valuation_row(t, *_teto_row("PL por Cota", tetos.get("pl_cota"), cotacao))
    _add_valuation_row(t, *_teto_row("Teto Margem (52w high/low)", tetos.get("teto_margem"), cotacao))
    sections = []
    multiples = _etf_multiplos(p_fcf_agregado, peg_agregado, cobertura_p_fcf, cobertura_peg)
    if multiples is not None:
        sections.append(("Múltiplos (top holdings)", multiples))
    macro = f"CDI: {indices.cdi}%   IPCA: {indices.ipca}%"
    if termometro:
        macro += f"\nTermômetro: {termometro}"
    sections.append(("Macro", Text(macro)))
    _print_dashboard(
        f"{ticker} • {nome}" if nome else ticker,
        f"Cotação: R$ {cotacao:.2f}", t, *sections,
    )


def render_etfbr(data, tetos: dict, indices, termometro=None):
    t = _valuation_table()
    _add_valuation_row(t, *_teto_row("VP/cota", tetos.get("pl_cota"), data.cotacao))
    _add_valuation_row(t, *_teto_row("Teto NAV", tetos.get("teto_nav"), data.cotacao))
    premio = tetos.get("premio_desconto_pct")
    if premio is not None:
        cor = "green" if premio <= 0 else "red"
        _add_valuation_row(t, "Prêmio/desconto", f"[{cor}]{premio:+.2f}%[/{cor}]", "", "")
    _add_valuation_row(t, *_teto_row("Teto Margem (52w)", tetos.get("teto_margem"), data.cotacao))

    sections = []
    fund = []
    if data.indice:
        fund.append(f"Índice: {data.indice}")
    if data.taxa_adm_pct is not None:
        fund.append(f"Taxa adm: {data.taxa_adm_pct:.2f}%")
    if data.cotistas is not None:
        fund.append(f"Cotistas: {data.cotistas:,}".replace(",", "."))
    if data.cnpj:
        fund.append(f"CNPJ: {data.cnpj}")
    if fund:
        sections.append(("Dados do ETF", Text("\n".join(fund))))
    macro = f"CDI: {indices.cdi}%   IPCA: {indices.ipca}%"
    if termometro:
        macro += f"\nTermômetro: {termometro}"
    sections.append(("Macro", Text(macro)))
    _print_dashboard(
        f"{data.ticker} • {data.nome}" if data.nome else data.ticker,
        f"Cotação: R$ {data.cotacao:.2f}", t, *sections,
    )


def _color(texto: str, sinal: str) -> str:
    return f"[{sinal}]{texto}[/{sinal}]"


def _etf_multiplos(p_fcf_agregado, peg_agregado, cobertura_p_fcf, cobertura_peg):
    if p_fcf_agregado is None and peg_agregado is None:
        return

    warning = None
    coberturas = [c for c in (cobertura_p_fcf, cobertura_peg) if c is not None]
    if coberturas and min(coberturas) < 0.70:
        nivel = "baixa" if min(coberturas) < 0.50 else "moderada"
        warning = Text(
            f"Aviso: cobertura {nivel} nos top holdings "
            "— múltiplos são aproximação, não o fundo inteiro.", style="yellow",
        )

    m = Table(box=box.SIMPLE_HEAVY, expand=True)
    m.add_column("Métrica", style="bold")
    m.add_column("Valor", justify="right")
    m.add_column("Cobertura", justify="right")
    m.add_column("")

    if p_fcf_agregado is not None:
        s_val = sinal_p_fcf(p_fcf_agregado)
        cov = cobertura_p_fcf
        s_cov = sinal_cobertura(cov) if cov is not None else None
        cov_str = _color(f"{cov * 100:.1f}%", s_cov) if s_cov is not None else "—"
        mark = {"green": "✓", "yellow": "~", "red": "✗"}[s_val]
        m.add_row(
            "P/FCF",
            _color(f"{p_fcf_agregado:.2f}", s_val),
            cov_str,
            _color(mark, s_val),
        )
    if peg_agregado is not None:
        s_val = sinal_peg(peg_agregado)
        cov = cobertura_peg
        s_cov = sinal_cobertura(cov) if cov is not None else None
        cov_str = _color(f"{cov * 100:.1f}%", s_cov) if s_cov is not None else "—"
        mark = {"green": "✓", "yellow": "~", "red": "✗"}[s_val]
        m.add_row(
            "PEG",
            _color(f"{peg_agregado:.2f}", s_val),
            cov_str,
            _color(mark, s_val),
        )
    return Group(warning, m) if warning is not None else m


def _linhas_usd(data, tetos, r2_dxy, r2_cot):
    """Linhas da tabela de câmbio; o R² acompanha as linhas de relação fraca."""
    linhas = [
        ("Teto Margem  (52w PTAX)", "teto_margem", None),
        ("Teto Carrego (CDI×Fed)", "teto_carrego", None),
        ("Teto EWZ     (fluxo)", "teto_ewz", None),
    ]
    if data.dxy is not None:
        linhas.append((
            "Teto DXY     (hoje)",
            "teto_dxy",
            f"R² {r2_dxy:.2f}" if r2_dxy is not None else None,
        ))
    if data.cot is not None:
        linhas.append((
            "Teto COT     (26 sem)",
            "teto_cot",
            f"R² {r2_cot:.2f}" if r2_cot is not None else None,
        ))
    return linhas


def render_usd(data, tetos: dict, indices, fed=None, r2_dxy=None, r2_cot=None):
    quote = (
        f"Spot comercial: R$ {data.spot_comercial:.4f}"
        if data.spot_comercial is not None
        else f"PTAX: R$ {data.spot:.4f}"
    )
    t = _valuation_table()

    for label, chave, nota in _linhas_usd(data, tetos, r2_dxy, r2_cot):
        rotulo, valor_cell, pct_cell, mark = _teto_row(
            label, tetos.get(chave), data.spot_ref
        )
        if nota:
            mark = f"{mark} [dim]{nota}[/dim]" if mark else f"[dim]{nota}[/dim]"
        _add_valuation_row(t, rotulo, valor_cell, pct_cell, mark)

    posicao = f"{data.margem_52 * 100:.0f}%" if data.margem_52 is not None else "—"
    faixa = (
        f"R$ {data.low_52:.4f}–{data.high_52:.4f}"
        if data.low_52 is not None and data.high_52 is not None
        else "—"
    )
    market = (
        f"Termômetro: {termometro_margem(data.margem_52)}\n"
        f"Posição 52w: {posicao}   Faixa: {faixa}"
    )
    fed_txt = f"{fed}%" if fed is not None else "—"
    if data.spot is not None:
        ptax_dt = (
            f"{data.data_spot.day:02d}/{data.data_spot.month:02d}/{data.data_spot.year}"
            if data.data_spot
            else "—"
        )
        ptax_txt = f"R$ {data.spot:.4f} ({ptax_dt})"
    else:
        ptax_txt = "—"
    macro = f"CDI: {indices.cdi}%   Fed: {fed_txt}\nPTAX: {ptax_txt}"

    flows = []

    if data.dxy is not None:
        pctl = f"   (%il 3a: {data.dxy_pctl:.0f})" if data.dxy_pctl is not None else ""
        flows.append(f"DXY: {data.dxy:.2f}{pctl}")
    if data.cot is not None:
        cot_dt = f"{data.cot.data.day:02d}/{data.cot.data.month:02d}/{data.cot.data.year}"
        flows.append(
            f"COT BRL {cot_dt}: asset_mgr {data.cot.am_net_pct:+.1f}% OI "
            f"(%il {data.cot.am_pctl:.0f})   "
            f"lev_net {data.cot.lev_net_pct:+.1f}% OI (%il {data.cot.lev_pctl:.0f})"
        )
    if data.ewz is not None and data.ibov is not None:
        desvio = f"   Desvio fluxo: z={data.desvio_z:+.2f}" if data.desvio_z is not None else ""
        flows.append(f"EWZ: {data.ewz:.2f}   IBOV: {data.ibov:,.0f}{desvio}".replace(",", "."))
    uup_px, uup_nav = data.uup
    udn_px, udn_nav = data.udn
    if uup_px is not None or udn_px is not None:
        uup_txt = f"{uup_px:.2f} (NAV {uup_nav:.2f})" if uup_px and uup_nav else "—"
        udn_txt = f"{udn_px:.2f} (NAV {udn_nav:.2f})" if udn_px and udn_nav else "—"
        flows.append(f"UUP: {uup_txt}   UDN: {udn_txt}")

    sections = [("Faixa de 52 semanas", Text(market)), ("Juros e PTAX", Text(macro))]
    if flows:
        sections.append(("Fluxo e posicionamento", Text("\n".join(flows))))
    _print_dashboard("USD/BRL", quote, t, *sections)


def render_crypto(data, tetos: dict, termometro=None, r2_btc=None, r2_ouro=None, r2_dxy=None):
    symbol = (data.symbol or data.id or "?").upper()
    name = getattr(data, "name", None)
    quote = f"Cotação: $ {data.cotacao:.2f}" if data.cotacao is not None else "Cotação: —"
    t = _valuation_table()

    linhas = [("Teto Margem (52w)", "teto_margem", None)]
    if data.id != "bitcoin" and tetos.get("teto_vs_btc") is not None:
        linhas.append((
            "Teto vs BTC",
            "teto_vs_btc",
            f"R² {r2_btc:.2f}" if r2_btc is not None else None,
        ))
    if tetos.get("teto_vs_ouro") is not None:
        linhas.append((
            "Teto vs Ouro",
            "teto_vs_ouro",
            f"R² {r2_ouro:.2f}" if r2_ouro is not None else None,
        ))
    if tetos.get("teto_vs_dxy") is not None:
        linhas.append((
            "Teto vs DXY",
            "teto_vs_dxy",
            f"R² {r2_dxy:.2f}" if r2_dxy is not None else None,
        ))
    if tetos.get("teto_por_fees") is not None:
        linhas.append(("Teto por Fees", "teto_por_fees", None))
    if tetos.get("teto_por_tvl") is not None:
        linhas.append(("Teto por TVL", "teto_por_tvl", None))

    for label, chave, nota in linhas:
        rotulo, valor_cell, pct_cell, mark = _teto_row_usd(
            label, tetos.get(chave), data.cotacao
        )
        if nota:
            mark = f"{mark} [dim]{nota}[/dim]" if mark else f"[dim]{nota}[/dim]"
        _add_valuation_row(t, rotulo, valor_cell, pct_cell, mark)

    termo = termometro if termometro is not None else termometro_margem(data.margem_52)
    posicao = f"{data.margem_52 * 100:.0f}%" if data.margem_52 is not None else "—"
    faixa = (
        f"$ {data.low_52:.2f}–{data.high_52:.2f}"
        if data.low_52 is not None and data.high_52 is not None
        else "—"
    )
    trend = f"Termômetro: {termo}\nPosição 52w: {posicao}   Faixa: {faixa}"
    ath_txt = f"$ {data.ath:.2f}" if data.ath is not None else "—"
    ath_dd = f" ({data.ath_change_pct:+.1f}%)" if data.ath_change_pct is not None else ""
    market = [f"ATH: {ath_txt}{ath_dd}"]
    mcap_txt = f"{data.mcap:,.0f}".replace(",", ".") if data.mcap is not None else "—"
    rank_txt = str(data.rank) if data.rank is not None else "—"
    market.append(f"Mcap: $ {mcap_txt}   Rank: {rank_txt}")
    circ = f"{data.circ_supply:,.0f}".replace(",", ".") if data.circ_supply is not None else "—"
    max_s = f"{data.max_supply:,.0f}".replace(",", ".") if data.max_supply is not None else "—"
    market.append(f"Supply circ/max: {circ} / {max_s}")
    vol = f"{data.volume_24h:,.0f}".replace(",", ".") if data.volume_24h is not None else "—"
    d30 = f"{data.change_30d:+.1f}%" if data.change_30d is not None else "—"
    d1y = f"{data.change_1y:+.1f}%" if data.change_1y is not None else "—"
    market.append(f"Vol 24h: $ {vol}   Δ30d: {d30}   Δ1y: {d1y}")
    if data.btc_dominance_pct is not None:
        market.append(f"BTC dominance: {data.btc_dominance_pct:.1f}%")
    onchain_parts = []
    fees_30d = getattr(data, "fees_30d", None)
    if fees_30d is not None:
        onchain_parts.append(f"Fees 30d: $ {fees_30d:,.0f}".replace(",", "."))
    tvl = getattr(data, "tvl", None)
    if tvl is not None:
        onchain_parts.append(f"TVL: $ {tvl:,.0f}".replace(",", "."))
    rwa = getattr(data, "rwa_tvl", None)
    if rwa is not None:
        onchain_parts.append(f"RWA: $ {rwa:,.0f}".replace(",", "."))
    dex = getattr(data, "dex_vol_24h", None)
    if dex is not None:
        onchain_parts.append(f"DEX vol 24h: $ {dex:,.0f}".replace(",", "."))
    sections = [("Faixa de 52 semanas", Text(trend)), ("Mercado", Text("\n".join(market)))]
    if onchain_parts:
        sections.append(("On-chain", Text("\n".join(onchain_parts))))
    _print_dashboard(
        f"{symbol} • {name}" if name else symbol, quote, t, *sections,
        reference=getattr(data, "source", None),
    )


def render_indices(br):
    t = Table(box=box.SIMPLE_HEAVY, expand=True)
    t.add_column("Índice", style="bold")
    t.add_column("Valor", justify="right")
    t.add_row("CDI", f"{br.cdi}%" if br.cdi else "—")
    t.add_row("IPCA (12m)", f"{br.ipca}%" if br.ipca else "—")
    console.print()
    console.print()
    console.print(Panel(t, title="Índices de Referência BR", title_align="left", border_style="dim", expand=False))


def _pct(v):
    return "—" if v is None else f"{v * 100:.2f}%"


def render_backtest(report):
    """Poder preditivo: faixas de ratio × retorno futuro (sem trading)."""
    console.print()
    console.print()
    meta = report.meta
    mode = "cascata PL→DY→VPA/ROE" if getattr(meta, "cascade", False) else "PL"
    title = (
        f"Poder preditivo {mode} — {meta.ticker}  "
        f"semanas_com_teto={meta.n_weeks_with_teto}  cadência=semanal  lag={meta.lag_days}d"
    )
    console.print(f"[bold]{title}[/bold]")
    console.print(
        f"[dim]PIT YE+{meta.lag_days}d · ratio=preço/teto · retorno=Adj futuro · "
        f"sem compra/venda/cruzamento · bench={meta.benchmark}[/dim]"
    )

    ni_rows = getattr(report, "ni_sticky", None) or []
    if ni_rows:
        ni_t = Table(
            title="Net Income anual sticky (YE+90d → não expira)",
            box=box.SIMPLE_HEAVY,
        )
        ni_t.add_column("year_end", style="bold")
        ni_t.add_column("available_date")
        ni_t.add_column("net_income", justify="right")
        ni_t.add_column("usado_de")
        ni_t.add_column("usado_até")
        for r in ni_rows:
            ni_t.add_row(
                str(r.get("year_end")),
                str(r.get("available_date")),
                f"{r.get('net_income'):,.0f}" if r.get("net_income") is not None else "—",
                str(r.get("used_from")),
                str(r.get("used_until")),
            )
        console.print(ni_t)

    horizons = (3, 6, 12, 24)
    for h in horizons:
        t = Table(
            title=f"Horizonte {h}m — retorno futuro por faixa de ratio",
            box=box.SIMPLE_HEAVY,
        )
        t.add_column("Faixa ratio", style="bold")
        t.add_column("N barras", justify="right")
        t.add_column("N episódios", justify="right")
        t.add_column("Mean", justify="right")
        t.add_column("Median", justify="right")
        t.add_column("Win%", justify="right")
        t.add_column("MFE", justify="right")
        t.add_column("MAE", justify="right")
        t.add_column("Exc. Ibov mean", justify="right")
        t.add_column("Exc. Ibov med", justify="right")
        for block in report.buckets or []:
            s = (block.by_horizon or {}).get(h)
            if s is None:
                continue
            t.add_row(
                block.bucket,
                str(s.n_bars),
                str(s.n_episodes),
                _pct(s.mean),
                _pct(s.median),
                _pct(s.win_rate),
                _pct(s.mfe_mean),
                _pct(s.mae_mean),
                _pct(s.excess_ibov_mean),
                _pct(s.excess_ibov_median),
            )
        console.print(t)

    console.print(
        "[dim]Episódios = trechos contíguos na mesma faixa (não são trades). "
        "Exc. Ibov = retorno ativo − retorno índice nas mesmas datas.[/dim]"
    )

    sp = Table(title="Spearman(ratio, retorno futuro)", box=box.SIMPLE_HEAVY)
    sp.add_column("Horizonte", style="bold")
    sp.add_column("N", justify="right")
    sp.add_column("ρ", justify="right")
    sp.add_column("p-value", justify="right")
    for row in report.spearman or []:
        sp.add_row(
            f"{row.horizon_months}m",
            str(row.n),
            f"{row.rho:.3f}" if row.rho is not None else "—",
            f"{row.pvalue:.4g}" if row.pvalue is not None else "—",
        )
    console.print(sp)
    console.print(
        "[dim]ρ negativo ⇒ ratio mais baixo (mais barato vs teto) associado a retorno futuro maior.[/dim]"
    )

    console.print(
        f"Período: {meta.date_start} → {meta.date_end}   "
        f"semanas_com_teto={meta.n_weeks_with_teto}"
        + (
            f"  ratio_min={meta.ratio_min:.3f}  ratio_med={meta.ratio_median:.3f}"
            if meta.ratio_min is not None and meta.ratio_median is not None
            else ""
        )
    )
    for note in getattr(meta, "notes", None) or []:
        console.print(f"[yellow]Nota:[/yellow] {note}")
