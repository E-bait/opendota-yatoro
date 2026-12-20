import altair as alt
import pandas as pd
import streamlit as st

from analytics import HEROES_PATH, MATCHES_PATH, load_matches, streaks, summarize

st.set_page_config(page_title="OpenDota · Yatoro", page_icon="📊", layout="wide")
TEAL = "#42DBBF"
COLORS = [TEAL, "#FFA66B", "#9EA9FF", "#F17AAD", "#8EDF76"]


@st.cache_data(show_spinner=False)
def cached_matches(csv_version, heroes_version):
    return load_matches()


def number(value):
    return f"{value:,}".replace(",", " ")


def metric(value, suffix=""):
    return "—" if pd.isna(value) else f"{value:.2f}{suffix}"


def draw(chart, height=250):
    st.altair_chart(chart.properties(height=height), width="stretch")


def show_table(frame):
    st.dataframe(
        frame,
        hide_index=True,
        width="stretch",
        column_config={
            "hero": "Герой", "games": "Матчи", "known": "Известные исходы",
            "wins": "Победы", "kda": st.column_config.NumberColumn("KDA", format="%.2f"),
            "win_rate": st.column_config.NumberColumn("Винрейт, %", format="%.2f"),
            "year": "Год", "outcome": "Серия", "first_match": "Первый матч",
            "last_match": "Последний матч", "duration": "Длительность",
        },
    )


matches = cached_matches(
    MATCHES_PATH.stat().st_mtime_ns,
    HEROES_PATH.stat().st_mtime_ns,
)

st.title("Yatoro · история матчей")
st.caption("Dota 2 / OpenDota / игрок 321580662")

with st.sidebar:
    st.header("Фильтры")
    mode_counts = matches["mode_label"].value_counts()
    all_modes = "Все режимы и лобби"
    mode = st.selectbox("Режим и лобби", [*mode_counts.index, all_modes])
    mode_matches = matches if mode == all_modes else matches[matches["mode_label"].eq(mode)]
    first_year = int(mode_matches["year"].min())
    last_year = int(mode_matches["year"].max())
    if first_year == last_year:
        years = (first_year, last_year)
        st.caption(f"Год выборки: {first_year}")
    else:
        years = st.slider("Годы (UTC)", first_year, last_year, (first_year, last_year))
    period_matches = mode_matches[mode_matches["year"].between(*years)]
    hero_order = period_matches["hero"].value_counts().index.tolist()
    chosen_heroes = st.multiselect("Герои", hero_order, placeholder="Все герои")
    st.caption(f"В снимке {number(len(matches))} матчей.")

filtered = period_matches if not chosen_heroes else period_matches[period_matches["hero"].isin(chosen_heroes)]
if filtered.empty:
    st.info("В выбранном срезе нет матчей. Измени фильтры в боковой панели.")
    st.stop()

n = len(filtered)
known = int(filtered["won"].count())
wins = int(filtered["won"].sum())
median = filtered.loc[filtered["duration_seconds"].gt(0), "duration_seconds"].median() / 60
kpis = st.columns(4)
kpis[0].metric("Матчи", number(n))
kpis[1].metric("Победы", number(wins))
kpis[2].metric("Винрейт", metric(100 * wins / known if known else float("nan"), "%"))
kpis[3].metric("Медианная длительность", metric(median, " мин"))
st.caption(f"{mode} · {years[0]}–{years[1]} · {number(known)} матчей с известным исходом")

overview, heroes, explore, rows = st.tabs(["Динамика", "Герои", "Серии и длительность", "Матчи"])

with overview:
    st.subheader("Матчи и винрейт по месяцам")
    monthly = (
        filtered.set_index("started_at").resample("MS")
        .agg(games=("match_id", "size"), known=("won", "count"), wins=("won", "sum"))
        .reset_index(names="month")
    )
    monthly["month"] = monthly["month"].dt.tz_localize(None)
    monthly["win_rate"] = monthly["wins"] / monthly["known"].where(monthly["known"] > 0) * 100
    monthly["rolling_rate"] = (
        monthly["wins"].rolling(3).sum()
        / monthly["known"].rolling(3).sum().where(lambda count: count > 0) * 100
    )
    rates = monthly.melt(
        id_vars=["month", "games", "known"], value_vars=["win_rate", "rolling_rate"],
        var_name="series", value_name="rate",
    )
    rates["series"] = rates["series"].map({"win_rate": "За месяц", "rolling_rate": "За 3 месяца"})
    date_axis = alt.X("month:T", title=None)
    trend = alt.Chart(rates).mark_line(point=True).encode(
        x=date_axis,
        y=alt.Y("rate:Q", title="Винрейт, %", scale=alt.Scale(domain=[0, 100])),
        color=alt.Color("series:N", title=None, scale=alt.Scale(
            domain=["За месяц", "За 3 месяца"], range=[TEAL, COLORS[1]],
        )),
        tooltip=[alt.Tooltip("month:T", title="Месяц", format="%m.%Y"),
                 alt.Tooltip("series:N", title="Период"), alt.Tooltip("rate:Q", title="Винрейт, %", format=".2f")],
    )
    baseline = alt.Chart(pd.DataFrame({"rate": [50]})).mark_rule(
        color="#8998AE", strokeDash=[4, 4]
    ).encode(y="rate:Q")
    draw(baseline + trend)
    draw(alt.Chart(monthly).mark_bar(color=TEAL).encode(
        x=date_axis, y=alt.Y("games:Q", title="Матчи"),
        tooltip=[alt.Tooltip("month:T", title="Месяц", format="%m.%Y"),
                 alt.Tooltip("games:Q", title="Матчи"), alt.Tooltip("known:Q", title="Известные исходы")],
    ), 155)
    st.caption("Линия за 3 месяца делит сумму побед на сумму известных исходов за те же 3 месяца.")

with heroes:
    st.subheader("Топ героев по числу игр")
    hero_stats = summarize(filtered, ["hero"]).sort_values(["games", "hero"], ascending=[False, True])
    top = hero_stats.head(10)
    draw(alt.Chart(top).mark_bar(color=TEAL, cornerRadiusEnd=4).encode(
        x=alt.X("win_rate:Q", title="Винрейт, %", scale=alt.Scale(domain=[0, 100])),
        y=alt.Y("hero:N", title=None, sort=top["hero"].tolist()),
        tooltip=[alt.Tooltip("hero:N", title="Герой"), alt.Tooltip("games:Q", title="Матчи"),
                 alt.Tooltip("win_rate:Q", title="Винрейт, %", format=".2f"),
                 alt.Tooltip("kda:Q", title="KDA", format=".2f")],
    ), 290)
    show_table(top)

    st.subheader("Сравнение героев по годам")
    compared = st.multiselect("Герои для сравнения", hero_stats["hero"].tolist(),
                              default=hero_stats["hero"].head(3).tolist(), max_selections=5)
    if compared:
        annual = summarize(filtered[filtered["hero"].isin(compared)], ["year", "hero"])
        grid = pd.MultiIndex.from_product(
            [range(years[0], years[1] + 1), compared], names=["year", "hero"]
        )
        chart_data = annual.set_index(["year", "hero"]).reindex(grid).reset_index()
        measure = st.radio("Показатель", ["Винрейт", "KDA", "Матчи"], horizontal=True)
        field = {"Винрейт": "win_rate", "KDA": "kda", "Матчи": "games"}[measure]
        if field == "games":
            chart_data[field] = chart_data[field].fillna(0)
        draw(alt.Chart(chart_data).mark_line(point=True).encode(
            x=alt.X("year:O", title="Год"),
            y=alt.Y(f"{field}:Q", title="Винрейт, %" if field == "win_rate" else measure),
            color=alt.Color("hero:N", title=None, scale=alt.Scale(domain=compared, range=COLORS[:len(compared)])),
            tooltip=[alt.Tooltip("year:O", title="Год"), alt.Tooltip("hero:N", title="Герой"),
                     alt.Tooltip("games:Q", title="Матчи"), alt.Tooltip("win_rate:Q", title="Винрейт, %", format=".2f"),
                     alt.Tooltip("kda:Q", title="KDA", format=".2f")],
        ))
        show_table(annual.sort_values(["year", "games"], ascending=[False, False]))
    st.caption("KDA = (сумма убийств + сумма ассистов) / сумма смертей по матчам с заполненными K/D/A.")

with explore:
    duration_labels = ["До 20 мин", "20–29 мин", "30–39 мин", "40–49 мин", "50+ мин"]
    duration_data = filtered.loc[filtered["duration_seconds"].gt(0)].assign(
        duration=lambda frame: pd.cut(
            frame["duration_seconds"] / 60, [0, 20, 30, 40, 50, float("inf")],
            labels=duration_labels, right=False,
        )
    )
    st.subheader("Винрейт по длительности")
    show_table(summarize(duration_data, ["duration"]))
    st.subheader("Самые длинные серии")
    st.caption("Серии считаются по режиму и годам без фильтра по герою. Неизвестный исход разрывает серию.")
    show_table(streaks(period_matches))

with rows:
    st.subheader("Матчи в выбранном срезе")
    export = filtered[["started_at", "match_id", "hero", "mode", "lobby",
                       "won", "duration_seconds", "kills", "deaths", "assists"]]
    export = export.sort_values(["started_at", "match_id"], ascending=False)
    st.download_button("Скачать матчи · CSV", export.to_csv(index=False).encode("utf-8-sig"),
                       file_name="opendota_matches.csv", mime="text/csv")
    st.dataframe(export, hide_index=True, width="stretch")
