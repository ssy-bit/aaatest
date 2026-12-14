import streamlit as st
import jieba
import pandas as pd
import re

st.set_page_config(
    page_title="國教院 TBCL 教材詞彙分級比對系統",
    page_icon="📊",
    layout="wide"
)

# 內建「臺灣華語文能力基準（TBCL）」代表性分級詞庫（涵蓋第 1～7 級核心詞彙）
# 亦支援教師上傳完整國教院 CSV 詞表進行擴充比對
BUILTIN_TBCL = {
    # 第 1 級（基礎入門）
    "我": 1, "你": 1, "他": 1, "我們": 1, "是": 1, "的": 1, "了": 1, "在": 1,
    "有": 1, "去": 1, "來": 1, "吃": 1, "喝": 1, "買": 1, "看": 1, "聽": 1,
    "說": 1, "寫": 1, "好": 1, "大": 1, "小": 1, "多": 1, "少": 1, "很": 1,
    "今天": 1, "明天": 1, "昨天": 1, "現在": 1, "台灣": 1, "臺灣": 1, "老師": 1,
    "學生": 1, "朋友": 1, "喜歡": 1, "想": 1, "要": 1, "可以": 1, "因為": 1, "所以": 1,
    # 第 2 級（基礎進階）
    "覺得": 2, "知道": 2, "認識": 2, "幫助": 2, "準備": 2, "開始": 2, "結束": 2,
    "方便": 2, "熱鬧": 2, "便宜": 2, "好吃": 2, "好玩": 2, "天氣": 2, "運動": 2,
    "旅行": 2, "交通": 2, "捷運": 2, "夜市": 2, "文化": 2, "生活": 2, "習慣": 2,
    "如果": 2, "雖然": 2, "但是": 2, "已經": 2, "正在": 2, "一起": 2, "非常": 2,
    # 第 3 級（進階基礎）
    "環境": 3, "影響": 3, "發展": 3, "經驗": 3, "機會": 3, "選擇": 3, "決定": 3,
    "比較": 3, "特別": 3, "普通": 3, "安全": 3, "危險": 3, "健康": 3, "壓力": 3,
    "解決": 3, "討論": 3, "分享": 3, "表達": 3, "態度": 3, "傳統": 3, "現代": 3,
    "不僅": 3, "而且": 3, "然而": 3, "因此": 3, "畢竟": 3, "難怪": 3, "甚至": 3,
    # 第 4 級（進階高階）
    "現象": 4, "觀念": 4, "價值": 4, "趨勢": 4, "效率": 4, "品質": 4, "資源": 4,
    "競爭": 4, "合作": 4, "溝通": 4, "分析": 4, "評估": 4, "維持": 4, "改善": 4,
    "缺乏": 4, "豐富": 4, "密切": 4, "顯然": 4, "總而言之": 4, "換句話說": 4,
    # 第 5 級（流利基礎）
    "議題": 5, "政策": 5, "制度": 5, "結構": 5, "核心": 5, "層面": 5, "衝擊": 5,
    "轉型": 5, "永續": 5, "多元": 5, "包容": 5, "妥協": 5, "衡量": 5, "探討": 5,
    # 第 6-7 級（流利精通）
    "剖析": 6, "涵養": 6, "底蘊": 6, "契機": 6, "瓶頸": 6, "脈絡": 6, "相輔相成": 7,
    "潛移默化": 7, "首當其衝": 7, "與日俱增": 7
}

LEVEL_COLORS = {
    1: "#10b981",  # 翠綠
    2: "#3b82f6",  # 亮藍
    3: "#6366f1",  # 靛紫
    4: "#8b5cf6",  # 紫羅蘭
    5: "#f59e0b",  # 琥珀橘
    6: "#ef4444",  # 珊瑚紅
    7: "#dc2626",  # 深紅
    0: "#64748b"   # 灰（超綱／專有名詞）
}

LEVEL_LABELS = {
    1: "第 1 級", 2: "第 2 級", 3: "第 3 級", 4: "第 4 級",
    5: "第 5 級", 6: "第 6 級", 7: "第 7 級", 0: "未收錄/超綱"
}

SAMPLE_TEXT = """臺灣的夜市文化非常豐富，也是許多外籍學生認識在地生活的重要窗口。雖然夜市環境有時候比較熱鬧、擁擠，但是交通方便，食物既便宜又好吃。近年來，許多傳統夜市也開始轉型，不僅重視環境衛生與品質，更結合多元支付，讓觀光客體驗到現代與傳統相輔相成的魅力。"""

st.title("📊 國教院 TBCL 教材詞彙分級與 $i+1$ 適配度比對系統")
st.caption("依據《臺灣華語文能力基準（TBCL）》詞表進行文本斷詞、等級標註與可理解輸入（Comprehensible Input）分析")

with st.sidebar:
    st.header("⚙️ 教學參數設定")
    target_level = st.slider("設定目標學生華語等級（TBCL）", min_value=1, max_value=7, value=2)
    st.info(f"系統將以 **TBCL 第 {target_level} 級** 作為基準，檢驗文本是否落在 Krashen **$i+1$ 最佳學習區（熟悉詞彙達 90%～98%）**。")
    
    st.markdown("---")
    uploaded_csv = st.file_uploader("選填：上傳完整 TBCL 詞表 CSV（需含 word, level 欄位）", type=["csv"])
    vocab_dict = BUILTIN_TBCL.copy()
    if uploaded_csv:
        try:
            df_custom = pd.read_csv(uploaded_csv)
            for _, r in df_custom.iterrows():
                vocab_dict[str(r['word']).strip()] = int(r['level'])
            st.success(f"已成功載入自訂詞庫，共 {len(vocab_dict)} 筆詞彙！")
        except Exception as e:
            st.error(f"CSV 格式讀取失敗：{e}")

# 將詞庫加入 jieba 自訂詞典以提升斷詞準確率
for w in vocab_dict.keys():
    jieba.add_word(w)

col1, col2 = st.columns([3, 1])
with col1:
    if st.button("✨ 載入範例課文（臺灣夜市文化）"):
        st.session_state["input_text"] = SAMPLE_TEXT

text_input = st.text_area(
    "請貼上欲分析的華語課文、新聞或閱讀材料：",
    value=st.session_state.get("input_text", SAMPLE_TEXT),
    height=150
)

if st.button("🚀 執行 TBCL 等級比對分析", type="primary"):
    if not text_input.strip():
        st.warning("請先輸入文本內容！")
    else:
        tokens = list(jieba.cut(text_input))
        records = []
        html_tokens = []

        for tok in tokens:
            clean_tok = tok.strip()
            # 過濾純標點符號與空白
            if not clean_tok or re.match(r'^[\W_]+$', clean_tok):
                html_tokens.append(tok)
                continue

            lvl = vocab_dict.get(clean_tok, 0)
            is_within_target = (lvl != 0 and lvl <= target_level)
            is_i_plus_1 = (lvl == target_level + 1)

            records.append({
                "詞彙": clean_tok,
                "TBCL等級": LEVEL_LABELS[lvl],
                "等級數值": lvl if lvl > 0 else 99,
                "教學定位": "✅ 已學基準詞" if is_within_target else ("🎯 i+1 目標生詞" if is_i_plus_1 else "⚠️ 超綱/進階詞")
            })

            color = LEVEL_COLORS[lvl]
            badge_text = f"L{lvl}" if lvl > 0 else "外"
            html_tokens.append(
                f"<span style='display:inline-block; margin:2px; padding:2px 6px; border-radius:6px; "
                f"background-color:{color}18; border:1px solid {color}; color:#1e293b;'>"
                f"{clean_tok}<sup style='color:{color}; font-weight:bold; margin-left:2px;'>{badge_text}</sup></span>"
            )

        df_res = pd.DataFrame(records)
        total_words = len(df_res)
        known_count = len(df_res[df_res["等級數值"] <= target_level])
        coverage = (known_count / total_words * 100) if total_words > 0 else 0

        # 指標卡片
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("有效總詞次", f"{total_words} 詞")
        m2.metric("不重複詞彙數", f"{df_res['詞彙'].nunique()} 詞")
        m3.metric(f"第 {target_level} 級以下覆蓋率", f"{coverage:.1f}%")
        
        if coverage >= 85:
            m4.metric("適配度診斷", "適合教學 (i+1)")
        else:
            m4.metric("適配度診斷", "偏難（建議改寫）")

        st.subheader("🎨 文本詞彙等級視覺化標註")
        st.markdown(f"<div style='line-height:2.4; padding:16px; background:#f8fafc; border-radius:12px; border:1px solid #e2e8f0;'>{''.join(html_tokens)}</div>", unsafe_allow_html=True)

        st.subheader("📋 詞彙分級明細與備課生詞表")
        df_unique = df_res.drop_duplicates(subset=["詞彙"]).sort_values(by="等級數值")
        st.dataframe(df_unique[["詞彙", "TBCL等級", "教學定位"]], use_container_width=True, hide_index=True)

        csv_export = df_unique.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="📥 匯出本課生詞分級表 (CSV)",
            data=csv_export,
            file_name=f"TBCL_Level{target_level}_Analysis.csv",
            mime="text/csv"
        )