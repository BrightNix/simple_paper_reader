import ollama


# 可选模型列表（选择你已下载的模型）：
# - "qwen2.5:7b" (推荐，中文好)
# - "llama3.2:3b" (轻量)
# - "gemma2:9b" (效果好)
# - "mistral:7b"
# - "phi3:mini"

def translate_word(word: str) -> str:
    if not word or not word.strip():
        return "请输入有效单词"

    try:
        prompt = f"""Translate the following English word into simplified Chinese. 
Only output the Chinese translation, nothing else. Do not add any explanation.

Word: {word}
Translation:"""

        response = ollama.chat(
            model="qwen2.5:7b",  # 改成你已下载的模型名称
            messages=[{"role": "user", "content": prompt}],
            options={
                "temperature": 0.3,
                "num_predict": 50
            }
        )
        translation = response["message"]["content"].strip()
        return translation if translation else f"[翻译失败]"

    except Exception as e:
        return f"翻译出错: {e}"


# 测试代码（可选）
if __name__ == "__main__":
    test_words = ["apple", "hello", "computer"]
    for w in test_words:
        print(f"{w} -> {translate_word(w)}")