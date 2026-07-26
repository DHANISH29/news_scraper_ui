import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET
from datetime import datetime

HEADERS = {"User-Agent": "Mozilla/5.0 (SkimNewsApp/1.0)"}

SOURCE_META = {
    "Hacker News":         {"color": "#E3A857", "icon": "🟠"},
    "BBC News":            {"color": "#C0392B", "icon": "🔴"},
    "TechCrunch":          {"color": "#1B8A47", "icon": "🟢"},
    "The Guardian":        {"color": "#1B4D6D", "icon": "🔵"},
    "Reddit r/technology": {"color": "#FF5700", "icon": "🟠"},
}

# ---------- Fetchers ----------


def fetch_hacker_news():
    response = requests.get(
        "https://news.ycombinator.com/", headers=HEADERS, timeout=10)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    headlines = []
    rows = soup.select("tr.athing")
    for row in rows:
        link_tag = row.select_one(".titleline > a")
        if not link_tag:
            continue
        title = link_tag.get_text(strip=True)
        link = link_tag.get("href")

        subtext_row = row.find_next_sibling("tr")
        points, comments = "—", "—"
        if subtext_row:
            score_tag = subtext_row.select_one(".score")
            if score_tag:
                points = score_tag.get_text(strip=True).split(" ")[0]
            comment_links = subtext_row.select("a")
            if comment_links and "comment" in comment_links[-1].get_text(strip=True):
                comments = comment_links[-1].get_text(strip=True).split(" ")[0]

        headlines.append({
            "title": title,
            "link": link if link and link.startswith("http") else f"https://news.ycombinator.com/{link}",
            "source": "Hacker News",
            "meta": f"▲ {points} points · 💬 {comments} comments",
        })
    return headlines


def search_hacker_news(query):
    url = "https://hn.algolia.com/api/v1/search"
    response = requests.get(
        url, params={"query": query, "tags": "story"}, timeout=10)
    response.raise_for_status()
    data = response.json()

    headlines = []
    for hit in data.get("hits", []):
        headlines.append({
            "title": hit.get("title") or "(no title)",
            "link": hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}",
            "source": "Hacker News",
            "meta": f"▲ {hit.get('points', '—')} points · 💬 {hit.get('num_comments', '—')} comments",
        })
    return headlines


def search_google_news(query, limit=15):
    # Google News' public RSS search feed — aggregates matching articles from hundreds of outlets
    url = "https://news.google.com/rss/search"
    params = {"q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"}
    response = requests.get(url, params=params, headers=HEADERS, timeout=10)
    response.raise_for_status()
    root = ET.fromstring(response.content)
    items = root.findall(".//item")[:limit]

    headlines = []
    for item in items:
        title = (item.findtext("title") or "(no title)").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        source_el = item.find("source")
        source_name = source_el.text.strip(
        ) if source_el is not None and source_el.text else "Google News"
        headlines.append({
            "title": title,
            "link": link,
            "source": source_name,
            "meta": f"🗓️ {pub_date[5:16]}" if pub_date else source_name,
        })
    return headlines


def search_reddit(query, limit=10):
    url = "https://www.reddit.com/search.json"
    response = requests.get(url, params={
                            "q": query, "sort": "relevance", "limit": limit}, headers=HEADERS, timeout=10)
    response.raise_for_status()
    data = response.json()

    headlines = []
    for child in data.get("data", {}).get("children", []):
        post = child.get("data", {})
        headlines.append({
            "title": post.get("title", "(no title)"),
            "link": f"https://reddit.com{post.get('permalink', '')}",
            "source": "Reddit",
            "meta": f"▲ {post.get('ups', '—')} upvotes · 💬 {post.get('num_comments', '—')} comments",
        })
    return headlines


def fetch_rss(url, source_name, limit=15):
    response = requests.get(url, headers=HEADERS, timeout=10)
    response.raise_for_status()
    root = ET.fromstring(response.content)
    items = root.findall(".//item")[:limit]

    headlines = []
    for item in items:
        title = (item.findtext("title") or "(no title)").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        headlines.append({
            "title": title,
            "link": link,
            "source": source_name,
            "meta": f"🗓️ {pub_date[5:16]}" if pub_date else source_name,
        })
    return headlines


def fetch_bbc():
    return fetch_rss("http://feeds.bbci.co.uk/news/rss.xml", "BBC News")


def fetch_techcrunch():
    return fetch_rss("https://techcrunch.com/feed/", "TechCrunch")


def fetch_guardian():
    return fetch_rss("https://www.theguardian.com/world/rss", "The Guardian")


def fetch_reddit_technology(limit=15):
    url = "https://www.reddit.com/r/technology/hot.json"
    response = requests.get(
        url, params={"limit": limit}, headers=HEADERS, timeout=10)
    response.raise_for_status()
    data = response.json()

    headlines = []
    for child in data.get("data", {}).get("children", []):
        post = child.get("data", {})
        headlines.append({
            "title": post.get("title", "(no title)"),
            "link": f"https://reddit.com{post.get('permalink', '')}",
            "source": "Reddit r/technology",
            "meta": f"▲ {post.get('ups', '—')} upvotes · 💬 {post.get('num_comments', '—')} comments",
        })
    return headlines


FETCHERS = {
    "Hacker News": fetch_hacker_news,
    "BBC News": fetch_bbc,
    "TechCrunch": fetch_techcrunch,
    "The Guardian": fetch_guardian,
    "Reddit r/technology": fetch_reddit_technology,
}

# ---------- Page config ----------
st.set_page_config(page_title="Skim", page_icon="📰", layout="wide")

# ---------- CSS ----------
st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Sora:wght@600;700;800&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>
    html, body, [class*="css"]  { font-family: 'Inter', sans-serif; }
    .stApp { background-color: #F2F7F4; }
    h1, h2, h3 { font-family: 'Sora', sans-serif !important; color: #1B4D3E; }
    .app-title {
        font-family: 'Sora', sans-serif; font-weight: 800; font-size: 2.4rem;
        color: #1B4D3E; margin-bottom: 0;
    }
    .app-subtitle {
        font-family: 'Inter', sans-serif; color: #6B8F82; font-size: 1rem;
        margin-top: 0.2rem; margin-bottom: 1.5rem;
    }
    .stat-card {
        background: white; border-radius: 16px; padding: 1.1rem 1.4rem;
        box-shadow: 0 2px 10px rgba(27, 77, 62, 0.08); border-left: 5px solid #1B4D3E;
    }
    .stat-label { font-size: 0.75rem; color: #6B8F82; text-transform: uppercase; letter-spacing: 0.05em; font-weight: 600; }
    .stat-value { font-family: 'JetBrains Mono', monospace; font-size: 1.6rem; font-weight: 700; color: #1B4D3E; margin-top: 0.2rem; }
    .headline-card {
        background: white; border-radius: 14px; padding: 1rem 1.3rem; margin-bottom: 0.7rem;
        box-shadow: 0 2px 8px rgba(27, 77, 62, 0.06);
        display: flex; justify-content: space-between; align-items: center;
    }
    .headline-title { font-weight: 600; color: #1A1A1A; font-size: 0.98rem; text-decoration: none; }
    .headline-title:hover { color: #1B4D3E; }
    .headline-meta { font-size: 0.78rem; color: #6B8F82; margin-top: 0.25rem; font-family: 'JetBrains Mono', monospace; }
    .rank-badge {
        background: #1B4D3E; color: white; font-family: 'JetBrains Mono', monospace;
        font-weight: 700; font-size: 0.8rem; border-radius: 8px;
        width: 30px; height: 30px; display: flex; align-items: center; justify-content: center;
        margin-right: 0.9rem; flex-shrink: 0;
    }
    .source-pill {
        display: inline-block; padding: 0.1rem 0.55rem; border-radius: 999px;
        font-size: 0.68rem; font-weight: 600; color: white; margin-left: 0.5rem;
    }
    .stButton button { background-color: #1B4D3E; color: white; border-radius: 10px; font-weight: 600; border: none; padding: 0.5rem 1.5rem; }
    .stButton button:hover { background-color: #16382C; color: white; }
</style>
""", unsafe_allow_html=True)

# ---------- Header ----------
st.markdown('<div class="app-title">📰 Skim</div>', unsafe_allow_html=True)
st.markdown('<div class="app-subtitle">Search any topic for top latest news, or browse 5 sources directly.</div>', unsafe_allow_html=True)

# ---------- Session state ----------
if "headlines" not in st.session_state:
    st.session_state.headlines = []
    st.session_state.fetched_at = None
    st.session_state.mode = None

# ---------- Source selection + fetch ----------
selected_sources = st.multiselect(
    "Choose sources",
    options=list(FETCHERS.keys()),
    default=["Hacker News", "BBC News"],
)

col_fetch, col_filter = st.columns([1, 2])
with col_fetch:
    fetch_clicked = st.button("🔄 Fetch latest from selected sources")
with col_filter:
    live_filter = st.text_input(
        "Filter fetched headlines", placeholder="e.g. AI, climate, startup", label_visibility="collapsed")

if fetch_clicked:
    if not selected_sources:
        st.warning("Select at least one source first.")
    else:
        all_headlines = []
        errors = []
        with st.spinner(f"Fetching from {len(selected_sources)} source(s)..."):
            for source in selected_sources:
                try:
                    all_headlines.extend(FETCHERS[source]())
                except requests.RequestException as e:
                    errors.append(f"{source}: {e}")
        st.session_state.headlines = all_headlines
        st.session_state.fetched_at = datetime.now().strftime("%I:%M %p")
        st.session_state.mode = "latest"
        for err in errors:
            st.warning(f"Couldn't fetch {err}")

st.markdown("###### 🔍 Search top latest news on any topic")
col_search, col_search_btn = st.columns([2.5, 1])
with col_search:
    search_query = st.text_input(
        "Search any topic",
        placeholder='e.g. "5G Mobile", "Automobiles", "AI regulation"',
        label_visibility="collapsed",
    )
with col_search_btn:
    search_clicked = st.button("Search topic")

if search_clicked and search_query:
    with st.spinner(f"Searching for '{search_query}' across news sources..."):
        combined = []
        errors = []
        try:
            combined.extend(search_google_news(search_query))
        except requests.RequestException as e:
            errors.append(f"Google News: {e}")
        try:
            combined.extend(search_hacker_news(search_query))
        except requests.RequestException as e:
            errors.append(f"Hacker News: {e}")
        try:
            combined.extend(search_reddit(search_query))
        except requests.RequestException as e:
            errors.append(f"Reddit: {e}")

        st.session_state.headlines = combined
        st.session_state.fetched_at = datetime.now().strftime("%I:%M %p")
        st.session_state.mode = "search"
        for err in errors:
            st.warning(f"Couldn't search {err}")

st.write("")

headlines = st.session_state.headlines
if live_filter:
    headlines = [h for h in headlines if live_filter.lower()
                 in h["title"].lower()]

# ---------- Stats ----------
if st.session_state.headlines:
    mode_label = f'"{search_query}" Results' if st.session_state.mode == "search" and search_query else "Latest Fetch"
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(f"""<div class="stat-card"><div class="stat-label">Showing</div>
        <div class="stat-value">{mode_label}</div></div>""", unsafe_allow_html=True)
    with col2:
        st.markdown(f"""<div class="stat-card"><div class="stat-label">Headlines</div>
        <div class="stat-value">{len(headlines)}</div></div>""", unsafe_allow_html=True)
    with col3:
        st.markdown(f"""<div class="stat-card"><div class="stat-label">Last Updated</div>
        <div class="stat-value">{st.session_state.fetched_at}</div></div>""", unsafe_allow_html=True)
    st.write("")

# ---------- Headline list ----------
if headlines:
    for i, h in enumerate(headlines, start=1):
        meta = SOURCE_META.get(h["source"], {"color": "#A3A3A3", "icon": "⚪"})
        st.markdown(f"""
        <div class="headline-card">
            <div style="display:flex; align-items:center;">
                <div class="rank-badge">{i}</div>
                <div>
                    <a class="headline-title" href="{h['link']}" target="_blank">{h['title']}</a>
                    <span class="source-pill" style="background-color:{meta['color']}">{h['source']}</span>
                    <div class="headline-meta">{h['meta']}</div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.write("")
    df = pd.DataFrame(headlines)
    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Download as CSV", csv, "headlines.csv", "text/csv")

elif st.session_state.mode == "search" and search_query:
    st.info(
        f"No news found for '{search_query}'. Try a broader or different phrase.")
elif st.session_state.headlines and live_filter:
    st.info(f"None of your fetched headlines match '{live_filter}'.")
else:
    st.info("Type a topic above and click **Search topic** for top latest news on it, or pick sources and click **Fetch latest** to browse by outlet.")
