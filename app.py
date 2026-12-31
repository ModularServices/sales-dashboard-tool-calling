"""Data Pilot: painel de vendas + conversa com os dados.

Rode com:  streamlit run app.py   (não com "python app.py")
"""
import plotly.express as px
import streamlit as st

from src import chat, metrics, tools
from src.data_prep import (
    ARQUIVO_BRUTO,
    ARQUIVO_LIMPO,
    COLUNAS as C,
    carregar_bruto,
    carregar_limpo,
    limpar,
    salvar_limpo,
)

ROXO = "#660099"
CORES_STATUS = {
    "Concluído": "#2E7D32",
    "Pendente": "#ED6C02",
    "Cancelado": "#C62828",
}
ROTULO_STATUS = {
    "concluido": "Concluído",
    "pendente": "Pendente",
    "cancelado": "Cancelado",
}

st.set_page_config(page_title="Data Pilot — Painel de vendas", page_icon=":material/analytics:", layout="wide")


def brl(valor: float) -> str:
    """Formata em reais no padrão brasileiro: R$ 1.234,56."""
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def inteiro(valor: int) -> str:
    return f"{valor:,}".replace(",", ".")


def pct(fracao: float) -> str:
    return f"{fracao * 100:.1f}%".replace(".", ",")


@st.cache_data(show_spinner="Carregando dados...")
def carregar_dados():
    if not ARQUIVO_LIMPO.exists():  # primeira execução: gera o arquivo limpo
        limpo, _ = limpar(carregar_bruto(ARQUIVO_BRUTO))
        salvar_limpo(limpo)
    return carregar_limpo()


df = carregar_dados()
data_min = df[C["data"]].min().date()
data_max = df[C["data"]].max().date()

# ------------------------------------------------------------------ menu
st.sidebar.title(":material/analytics: Data Pilot")
menu = st.sidebar.radio("Menu", ["Painel", "Conversa com os dados"], label_visibility="collapsed")
st.sidebar.caption("O Python calcula; a IA só explica.")


# ------------------------------------------------------------------ painel
def _resetar_filtros() -> None:
    st.session_state["filtro_categoria"] = "Todas"
    st.session_state["filtro_periodo"] = (data_min, data_max)


def pagina_painel():
    st.title("Painel de vendas", anchor=False)

    categorias = ["Todas"] + tools.categorias_disponiveis(df)
    st.session_state.setdefault("filtro_categoria", "Todas")
    st.session_state.setdefault("filtro_periodo", (data_min, data_max))

    with st.container(horizontal=True, vertical_alignment="bottom"):
        escolha = st.selectbox("Categoria", categorias, key="filtro_categoria")
        periodo = st.date_input(
            "Período",
            min_value=data_min,
            max_value=data_max,
            format="DD/MM/YYYY",
            key="filtro_periodo",
        )
        st.button("Limpar filtros", icon=":material/restart_alt:", on_click=_resetar_filtros)

    # date_input devolve 1 data enquanto o usuário escolhe o intervalo
    if isinstance(periodo, (tuple, list)) and len(periodo) == 2:
        data_inicio, data_fim = periodo
    elif isinstance(periodo, (tuple, list)) and len(periodo) == 1:
        data_inicio = data_fim = periodo[0]
    else:
        data_inicio, data_fim = data_min, data_max

    filtro = {
        "categoria": None if escolha == "Todas" else escolha,
        "data_inicio": data_inicio.isoformat(),
        "data_fim": data_fim.isoformat(),
    }

    st.caption(
        f"Categoria: **{escolha}** · Período: **{data_inicio.strftime('%d/%m/%Y')}** a "
        f"**{data_fim.strftime('%d/%m/%Y')}** · Métricas de receita e clientes usam apenas pedidos concluídos."
    )

    serie = metrics.resumo_mensal(df, **filtro)
    status_df = metrics.resumo_status(df, **filtro)

    if status_df.empty:
        st.info("Nenhum pedido encontrado para os filtros selecionados.", icon=":material/info:")
        return

    # Linha 1: KPIs principais com sparkline mensal
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        "Receita total",
        brl(metrics.receita_total(df, **filtro)),
        border=True,
        chart_data=serie["receita"].tolist(),
        chart_type="area",
    )
    c2.metric(
        "Pedidos concluídos",
        inteiro(metrics.total_pedidos(df, **filtro)),
        border=True,
        chart_data=serie["pedidos"].tolist(),
        chart_type="area",
    )
    c3.metric(
        "Ticket médio",
        brl(metrics.ticket_medio(df, **filtro)),
        border=True,
        chart_data=serie["ticket_medio"].tolist(),
        chart_type="line",
    )
    c4.metric(
        "Receita média por cliente",
        brl(metrics.receita_media_por_cliente(df, **filtro)),
        border=True,
        chart_data=serie["receita_media_por_cliente"].tolist(),
        chart_type="line",
    )

    # Linha 2: Clientes e saúde operacional
    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Clientes únicos", inteiro(metrics.clientes_unicos(df, **filtro)), border=True)
    c6.metric(
        "Taxa de recompra",
        pct(metrics.taxa_recompra(df, **filtro)),
        border=True,
        help="Percentual de clientes com 2 ou mais pedidos concluídos no filtro.",
    )
    c7.metric(
        "Taxa de cancelamento",
        pct(metrics.taxa_cancelamento(df, **filtro)),
        border=True,
        help="Percentual de pedidos cancelados sobre todos os pedidos do filtro.",
    )
    c8.metric(
        "Receita cancelada",
        brl(metrics.receita_cancelada(df, **filtro)),
        border=True,
        help="Valor total dos pedidos cancelados no filtro.",
    )

    # Linha 3: Evolução mensal + status dos pedidos
    esq, dir_ = st.columns([3, 2])
    with esq:
        with st.card("Receita por mês", icon=":material/calendar_month:", caption="Com linha de média mensal"):
            if serie.empty:
                st.info("Sem pedidos concluídos no período.")
            else:
                media_mensal = float(serie["receita"].mean())
                serie_vis = serie.copy()
                serie_vis["receita_fmt"] = serie_vis["receita"].map(brl)
                fig = px.bar(
                    serie_vis,
                    x="mes",
                    y="receita",
                    labels={"mes": "Mês", "receita": "Receita (R$)"},
                    color_discrete_sequence=[ROXO],
                    custom_data=["receita_fmt"],
                )
                fig.update_traces(
                    hovertemplate="<b>%{x}</b><br>Receita: %{customdata[0]}<extra></extra>"
                )
                fig.add_hline(
                    y=media_mensal,
                    line_dash="dash",
                    line_color="#555555",
                    annotation_text=f"Média: {brl(media_mensal)}",
                    annotation_position="top right",
                )
                fig.update_xaxes(type="category")
                fig.update_layout(margin=dict(t=25, b=10, l=10, r=10), yaxis_tickprefix="R$ ", height=320)
                st.plotly_chart(
                    fig,
                    width="stretch",
                    alt="Receita mensal dos pedidos concluídos comparada à média mensal",
                )

    with dir_:
        with st.card("Pedidos por status", icon=":material/pie_chart:", caption="Todos os pedidos do filtro"):
            status_vis = status_df.copy()
            status_vis["rotulo"] = status_vis["status"].map(lambda s: ROTULO_STATUS.get(s, s.title()))
            status_vis["receita_fmt"] = status_vis["receita"].map(brl)
            fig_status = px.pie(
                status_vis,
                names="rotulo",
                values="pedidos",
                hole=0.52,
                color="rotulo",
                color_discrete_map=CORES_STATUS,
                custom_data=["receita_fmt"],
            )
            fig_status.update_traces(
                textposition="inside",
                textinfo="label+percent",
                hovertemplate="<b>%{label}</b><br>Pedidos: %{value}<br>Receita: %{customdata[0]}<extra></extra>",
            )
            fig_status.update_layout(margin=dict(t=20, b=10, l=10, r=10), showlegend=False, height=320)
            st.plotly_chart(
                fig_status,
                width="stretch",
                alt="Distribuição dos pedidos entre concluídos, pendentes e cancelados",
            )

    # Linha 4: Rankings de produtos e cidades
    r1, r2 = st.columns(2)
    with r1:
        with st.card("Top 8 produtos por receita", icon=":material/inventory_2:", caption="Pedidos concluídos"):
            produtos = metrics.top_produtos(df, n=8, **filtro).sort_values("receita")
            if produtos.empty:
                st.info("Sem pedidos concluídos no período.")
            else:
                produtos = produtos.copy()
                produtos["receita_fmt"] = produtos["receita"].map(brl)
                fig_prod = px.bar(
                    produtos,
                    x="receita",
                    y="produto",
                    orientation="h",
                    labels={"produto": "", "receita": "Receita (R$)"},
                    color_discrete_sequence=[ROXO],
                    custom_data=["receita_fmt"],
                )
                fig_prod.update_traces(
                    hovertemplate="<b>%{y}</b><br>Receita: %{customdata[0]}<extra></extra>"
                )
                fig_prod.update_layout(margin=dict(t=15, b=10, l=10, r=10), xaxis_tickprefix="R$ ", height=320)
                st.plotly_chart(
                    fig_prod,
                    width="stretch",
                    alt="Ranking dos oito produtos com maior receita concluída",
                )

    with r2:
        with st.card("Top 5 cidades que mais vendem", icon=":material/location_on:", caption="Pedidos concluídos"):
            top = metrics.top_cidades(df, n=5, **filtro).sort_values("receita")
            if top.empty:
                st.info("Sem pedidos concluídos no período.")
            else:
                top = top.copy()
                top["receita_fmt"] = top["receita"].map(brl)
                fig_cid = px.bar(
                    top,
                    x="receita",
                    y="cidade",
                    orientation="h",
                    labels={"cidade": "", "receita": "Receita (R$)"},
                    color_discrete_sequence=["#9933CC"],
                    custom_data=["receita_fmt"],
                )
                fig_cid.update_traces(
                    hovertemplate="<b>%{y}</b><br>Receita: %{customdata[0]}<extra></extra>"
                )
                fig_cid.update_layout(margin=dict(t=15, b=10, l=10, r=10), xaxis_tickprefix="R$ ", height=320)
                st.plotly_chart(
                    fig_cid,
                    width="stretch",
                    alt="Ranking das cinco cidades com maior receita concluída",
                )


# ------------------------------------------------------------------ conversa
def pagina_chat():
    st.title("Conversa com os dados", anchor=False)
    st.caption(f"Modelo: `{chat.modelo_configurado()}` · O modelo escolhe uma ferramenta e o Python calcula o número.")

    if not chat.chave_configurada():
        st.warning(
            "Copie `.env.example` para `.env`, preencha `OPENROUTER_API_KEY` e reinicie o app.",
            title="Chave do OpenRouter não configurada",
        )

    with st.expander("Perguntas para testar"):
        st.markdown(
            "- Qual foi a receita total?\n"
            "- Qual o ticket médio da categoria Moda?\n"
            "- Quantos pedidos tivemos em março?\n"
            "- Qual a taxa de recompra?\n"
            "- Quais os 5 produtos mais vendidos?\n"
            "- Quantos pedidos estão pendentes e quanto perdemos em cancelamentos?\n"
            "- Quais as 3 cidades que mais vendem?\n"
            "- Quanto vendemos entre 2025-10-01 e 2025-12-15?"
        )

    if "mensagens" not in st.session_state:
        st.session_state["mensagens"] = []
    if st.sidebar.button("Limpar conversa", icon=":material/delete_sweep:"):
        st.session_state["mensagens"] = []

    for m in st.session_state["mensagens"]:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if m.get("chamadas"):
                with st.expander("Ferramentas chamadas"):
                    for c in m["chamadas"]:
                        st.code(f"{c['ferramenta']}({c['argumentos']})\n→ {c['resultado']}", language="python")

    pergunta = st.chat_input("Pergunte algo sobre as vendas...")
    if not pergunta:
        return

    historico = [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state["mensagens"]
        if not m.get("erro")
    ]
    st.session_state["mensagens"].append({"role": "user", "content": pergunta})
    with st.chat_message("user"):
        st.markdown(pergunta)

    with st.chat_message("assistant"):
        with st.spinner("Pensando..."):
            erro = False
            try:
                texto, chamadas = chat.responder(pergunta, historico, df)
            except chat.ErroChat as e:
                texto, chamadas, erro = f"⚠️ {e}", [], True
        st.markdown(texto)
        if chamadas:
            with st.expander("Ferramentas chamadas"):
                for c in chamadas:
                    st.code(f"{c['ferramenta']}({c['argumentos']})\n→ {c['resultado']}", language="python")
    st.session_state["mensagens"].append(
        {"role": "assistant", "content": texto, "chamadas": chamadas, "erro": erro}
    )


if menu == "Painel":
    pagina_painel()
else:
    pagina_chat()
