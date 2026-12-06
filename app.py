"""Streamlit interface for the precinct tie API."""
import hashlib
import os

import altair as alt
import requests
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "").strip().rstrip("/")
COLORS = ["#bc492d", "#326e76", "#a8afbb"]


def call_api(endpoint, upload, fields=None):
    response = requests.post(
        f"{BACKEND_URL}/{endpoint}",
        files={"file": (upload.name, upload.getvalue(), "text/csv")},
        data=fields, timeout=(5, 120),
    )
    if not response.ok:
        detail = response.json().get("detail", response.reason)
        raise ValueError(f"HTTP {response.status_code}　{detail}")
    return response.json()


def plot_distribution(result, zoom):
    counts = {row["difference"]: row["count"] for row in result["histogram"]}
    comparison = {row["difference"] for row in result["neighbors"]}
    differences = range(-100, 101) if zoom else sorted(counts.keys() | {0})
    data = [
        {"difference": d, "count": counts.get(d, 0),
         "category": "同票" if d == 0 else "檢定比較格" if d in comparison else "其他票差"}
        for d in differences
    ]
    scale = alt.Scale(domain=[-100.5, 100.5], nice=False) if zoom else alt.Scale(zero=False)
    chart = alt.Chart(alt.Data(values=data)).mark_bar(size=3).encode(
        x=alt.X("difference:Q", title="票差（A − B）", scale=scale),
        y=alt.Y("count:Q", title="投開票所數", axis=alt.Axis(tickMinStep=1)),
        color=alt.Color(
            "category:N", title=None,
            scale=alt.Scale(domain=["同票", "檢定比較格", "其他票差"], range=COLORS),
        ),
        tooltip=[alt.Tooltip("difference:Q", title="票差"),
                 alt.Tooltip("count:Q", title="所數")],
    ).properties(height=285)
    st.altair_chart(chart, use_container_width=True)
    if zoom:
        outside = sum(count for difference, count in counts.items() if abs(difference) > 100)
        st.caption(f"{outside:,} 所位於顯示範圍外。檢定使用完整資料。")


def display_result(result):
    st.subheader(f"{result['candidate_a']} − {result['candidate_b']}")
    right_tail_reference = result.get("right_tail_reference")
    columns = st.columns(5 if right_tail_reference is not None else 4)
    columns[0].metric("同票所數", len(result["ties"]))
    columns[1].metric("附近每格平均所數", f"{result['neighbor_mean']:.1f}")
    columns[2].metric("0 票差高出所數", f"{result['local_excess']:+.1f}")
    columns[3].metric("右尾 p 值", f"{result['p_value']:.4f}")
    if right_tail_reference is not None:
        columns[4].metric(
            "模擬第 95 百分位",
            f"{right_tail_reference:.1f} 所",
            help="右尾參考值。統計量為同票所數減去附近每格平均所數。顯著性以右尾 p 值是否 ≤ 0.05 判定。",
        )
    status = "在此模型下，0 票差相對附近偏高。" if result["p_value"] <= .05 else "在此模型下，未見 0 票差相對附近顯著偏高。"
    st.info(status)
    view = st.radio("顯示範圍", ["−100 到 +100 票", "全距"], horizontal=True)
    plot_distribution(result, view.startswith("−"))
    st.caption(
        f"{result['simulations']:,} 次模擬中有 {result['exceedances']:,} 次"
        "的統計量達到或超過實際值。"
    )
    with st.expander("檢視同票明細"):
        st.write(f"{result['analyzed_precincts']:,} 所納入分析，同票占 {result['tie_rate']:.2%}。")
        if result["ties"]:
            st.dataframe(result["ties"], hide_index=True, column_config={
                "district": "行政區", "precinct": "投開票所", "a": "A 得票", "b": "B 得票",
            })
        st.write(f"兩人都得 0 票的投開票所共有 {len(result['zero_zero'])} 所，另列且不納入檢定。")
        if result["zero_zero"]:
            st.dataframe(result["zero_zero"], hide_index=True)
    with st.expander("檢定方法"):
        st.write(
            "比較 0 與 ±2、±4、±6、±8、±10 的平均所數。模擬固定各所兩人的合計票數"
            "及各行政區兩人的總票數，並假設同區內選票可交換。先訂定 5% 門檻。"
            "若在看過很多縣市或候選人組合後才挑選個案，請把結果視為探索性分析。"
            "檢定結果須依模型假設解讀，開票疑義仍要核對原始紀錄。"
        )


st.set_page_config(page_title="投開票所同票分析", layout="wide")
st.title("投開票所同票分析")
if not BACKEND_URL:
    st.error("尚未設定 BACKEND_URL，請設定後端 API 位址後重新啟動。")
    st.stop()

upload = st.file_uploader(
    "上傳單一場選舉的得票 CSV", type=["csv"],
    help="UTF-8，必填欄位 district、precinct、candidate、votes。",
)
if upload is None:
    st.stop()

digest = hashlib.sha256(upload.getvalue()).hexdigest()
try:
    record = st.session_state.get("uploaded_contest")
    if record is None or record["digest"] != digest:
        st.session_state.pop("analysis_result", None)
        record = {"digest": digest, **call_api("candidates", upload)}
        st.session_state["uploaded_contest"] = record
    names = record["candidates"]
    st.caption(f"已讀取 {record['precincts']:,} 所投開票所。")
    left, right = st.columns(2)
    a = left.selectbox("候選人 A", names, key=f"a-{digest}")
    others = [name for name in names if name != a]
    b = right.selectbox("候選人 B", others, key=f"b-{digest}-{a}")
    if st.button("執行同票檢定", type="primary"):
        st.session_state.pop("analysis_result", None)
        with st.spinner("正在模擬投開票所同票次數…"):
            st.session_state["analysis_result"] = call_api("predict", upload, {"a": a, "b": b})
    result = st.session_state.get("analysis_result")
    if result and (result["candidate_a"], result["candidate_b"]) == (a, b):
        display_result(result)
except (requests.RequestException, ValueError) as error:
    st.error(str(error))
