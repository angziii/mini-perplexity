import streamlit as st
from openai import OpenAI
import requests
import os
from dotenv import load_dotenv

load_dotenv()

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")

if not DEEPSEEK_API_KEY or not TAVILY_API_KEY:
    raise RuntimeError("Missing DEEPSEEK_API_KEY or TAVILY_API_KEY in .env")

# DeepSeek 客户端
client = OpenAI(
    api_key=DEEPSEEK_API_KEY,
    base_url="https://api.deepseek.com"
)

# Tavily 搜索（去 tavily.com 免费注册拿key）
def search(query):
    # 先让LLM把问题翻译成英文
    translation = client.chat.completions.create(
        model="deepseek-chat",
        messages=[{
            "role": "user",
            "content": f"把以下问题翻译成英文，只输出翻译结果，不要任何解释：{query}"
        }]
    )
    english_query = translation.choices[0].message.content.strip()

    # 双语并行搜索
    results_original = requests.post("https://api.tavily.com/search", json={
        "api_key": TAVILY_API_KEY,
        "query": query,
        "max_results": 4
    }).json()["results"]

    results_english = requests.post("https://api.tavily.com/search", json={
        "api_key": TAVILY_API_KEY,
        "query": english_query,
        "max_results": 4
    }).json()["results"]

    # 合并去重（按url去重）
    seen = set()
    merged = []
    for r in results_original + results_english:
        if r["url"] not in seen:
            seen.add(r["url"])
            merged.append(r)

    return merged

# 主流程
def ask(query):
    results = search(query)
    context = "\n\n".join([f"[{i+1}] {r['title']}\n{r['content']}" for i, r in enumerate(results)])
    
    stream = client.chat.completions.create(
        model="deepseek-chat",
        stream=True,  # 加这个
        messages=[{
            "role": "user",
            "content": f"根据以下搜索结果回答问题，回答时标注来源编号。\n\n{context}\n\n问题：{query}"
        }]
    )
    return stream, results

# Streamlit UI
st.title("🔍 Mini Perplexity")
query = st.text_input("输入你的问题")
if query:
    with st.spinner("搜索中..."):
        try:
            stream, sources = ask(query)
        except Exception as e:
            st.error(f"出错了，请重试：{e}")
            st.stop()
    
    # 流式输出，字一个个出来
    st.write_stream(stream)
    
    st.subheader("来源")
    for i, s in enumerate(sources):
        st.write(f"[{i+1}] [{s['title']}]({s['url']})")
