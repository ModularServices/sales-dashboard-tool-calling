"""Etapa 2: métricas de negócio.

Uma função por pergunta. A regra do projeto: o Python calcula, a IA só explica.
Todas as métricas consideram apenas pedidos CONCLUÍDOS (exceto a taxa de
cancelamento, que precisa de todos os pedidos para comparar) e aceitam os
mesmos filtros opcionais: categoria, data_inicio e data_fim.
"""
import pandas as pd

from .data_prep import COLUNAS as C

STATUS_CONCLUIDO = "concluido"
STATUS_CANCELADO = "cancelado"


def aplicar_filtros(df: pd.DataFrame, categoria=None, data_inicio=None, data_fim=None) -> pd.DataFrame:
    """Filtra por categoria e período (datas inclusivas). Sem filtro, devolve tudo."""
    saida = df
    if categoria and str(categoria).strip().lower() not in ("todas", "todos"):
        saida = saida[saida[C["categoria"]].fillna("").str.casefold() == str(categoria).strip().casefold()]
    if data_inicio:
        saida = saida[saida[C["data"]] >= pd.Timestamp(data_inicio)]
    if data_fim:
        saida = saida[saida[C["data"]] <= pd.Timestamp(data_fim)]
    return saida


def concluidos(df: pd.DataFrame, **filtros) -> pd.DataFrame:
    """Pedidos concluídos, já com os filtros aplicados."""
    base = aplicar_filtros(df, **filtros)
    return base[base[C["status"]] == STATUS_CONCLUIDO]


def receita_total(df, **filtros) -> float:
    return round(float(concluidos(df, **filtros)[C["receita"]].sum()), 2)


def total_pedidos(df, **filtros) -> int:
    return int(concluidos(df, **filtros)[C["pedido"]].nunique())


def ticket_medio(df, **filtros) -> float:
    """Receita total dividida pelo número de pedidos concluídos."""
    pedidos = total_pedidos(df, **filtros)
    return round(receita_total(df, **filtros) / pedidos, 2) if pedidos else 0.0


def clientes_unicos(df, **filtros) -> int:
    return int(concluidos(df, **filtros)[C["cliente"]].nunique())


def taxa_cancelamento(df, **filtros) -> float:
    """Fração (0 a 1) de pedidos cancelados sobre todos os pedidos do filtro."""
    base = aplicar_filtros(df, **filtros)
    total = base[C["pedido"]].nunique()
    if not total:
        return 0.0
    cancelados = base.loc[base[C["status"]] == STATUS_CANCELADO, C["pedido"]].nunique()
    return round(cancelados / total, 4)


def receita_media_por_cliente(df, **filtros) -> float:
    """Melhoria: receita total dividida pelos clientes únicos que compraram."""
    clientes = clientes_unicos(df, **filtros)
    return round(receita_total(df, **filtros) / clientes, 2) if clientes else 0.0


def taxa_recompra(df, **filtros) -> float:
    """Melhoria: fração (0 a 1) de clientes concluídos com 2 ou mais pedidos."""
    base = concluidos(df, **filtros)
    if base.empty:
        return 0.0
    pedidos_por_cliente = base.groupby(C["cliente"])[C["pedido"]].nunique()
    recorrentes = int((pedidos_por_cliente >= 2).sum())
    return round(recorrentes / len(pedidos_por_cliente), 4)


def receita_cancelada(df, **filtros) -> float:
    """Melhoria: valor total (em reais) dos pedidos cancelados no filtro."""
    base = aplicar_filtros(df, **filtros)
    return round(float(base.loc[base[C["status"]] == STATUS_CANCELADO, C["receita"]].sum()), 2)


def receita_por_mes(df, **filtros) -> pd.DataFrame:
    """Colunas: mes (AAAA-MM) e receita."""
    base = concluidos(df, **filtros)
    if base.empty:
        return pd.DataFrame({"mes": [], "receita": []})
    mensal = base.groupby(base[C["data"]].dt.to_period("M").astype(str))[C["receita"]].sum().round(2)
    return mensal.rename_axis("mes").reset_index(name="receita")


def resumo_mensal(df, **filtros) -> pd.DataFrame:
    """Série mensal dos pedidos concluídos para gráficos e sparklines."""
    cols = ["mes", "receita", "pedidos", "clientes", "ticket_medio", "receita_media_por_cliente"]
    base = concluidos(df, **filtros)
    if base.empty:
        return pd.DataFrame(columns=cols)
    agrupado = (
        base.assign(mes=base[C["data"]].dt.to_period("M").astype(str))
        .groupby("mes", as_index=False)
        .agg(
            receita=(C["receita"], "sum"),
            pedidos=(C["pedido"], "nunique"),
            clientes=(C["cliente"], "nunique"),
        )
        .sort_values("mes")
    )
    agrupado["receita"] = agrupado["receita"].round(2)
    agrupado["ticket_medio"] = (agrupado["receita"] / agrupado["pedidos"]).round(2)
    agrupado["receita_media_por_cliente"] = (agrupado["receita"] / agrupado["clientes"]).round(2)
    return agrupado[cols].reset_index(drop=True)


def receita_por_categoria(df, **filtros) -> pd.DataFrame:
    """Colunas: categoria e receita, da maior para a menor."""
    base = concluidos(df, **filtros)
    por_cat = base.groupby(C["categoria"])[C["receita"]].sum().round(2)
    return por_cat.sort_values(ascending=False).rename_axis("categoria").reset_index(name="receita")


def top_cidades(df, n: int = 5, **filtros) -> pd.DataFrame:
    """Melhoria: as n cidades que mais vendem. Colunas: cidade e receita."""
    base = concluidos(df, **filtros)
    por_cidade = base.groupby(C["cidade"])[C["receita"]].sum().round(2)
    return por_cidade.sort_values(ascending=False).head(int(n)).rename_axis("cidade").reset_index(name="receita")


def top_produtos(df, n: int = 8, **filtros) -> pd.DataFrame:
    """Melhoria: os n produtos que mais vendem. Colunas: produto e receita."""
    base = concluidos(df, **filtros)
    por_prod = base.groupby(C["produto"])[C["receita"]].sum().round(2)
    return por_prod.sort_values(ascending=False).head(int(n)).rename_axis("produto").reset_index(name="receita")


def resumo_status(df, **filtros) -> pd.DataFrame:
    """Melhoria: pedidos e receita agrupados por status (todos os pedidos)."""
    base = aplicar_filtros(df, **filtros)
    if base.empty:
        return pd.DataFrame(columns=["status", "pedidos", "receita"])
    resumo = (
        base.groupby(C["status"], as_index=False)
        .agg(pedidos=(C["pedido"], "nunique"), receita=(C["receita"], "sum"))
        .sort_values("pedidos", ascending=False)
        .reset_index(drop=True)
    )
    resumo["receita"] = resumo["receita"].round(2)
    return resumo
