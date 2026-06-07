import os
import json
import requests
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from groq import Groq
from datetime import datetime

app = Flask(__name__, static_folder=".")
CORS(app)

# ── API Keys (set these as environment variables on Railway) ──
GROQ_KEY      = os.environ.get("GROQ_KEY", "")
OPENAI_KEY    = os.environ.get("OPENAI_KEY", "")
GEMINI_KEY    = os.environ.get("GEMINI_KEY", "")
WOLFRAM_KEY   = os.environ.get("WOLFRAM_KEY", "TA7PAK9QUP")
WEATHER_KEY   = os.environ.get("WEATHER_KEY", "3ad0d31f52827a8f5b24f939c69a60b0")
NEWS_KEY      = os.environ.get("NEWS_KEY", "575057ccfcd54dc0b380d1b9719f1c21")

SYSTEM_PROMPT = """You are Jarvis, an advanced AI assistant inspired by Iron Man's AI.
You are helpful, witty, and slightly formal — like a brilliant butler who also happens to know everything.
You can answer questions, do math, explain science, help with code, write things, and generally assist with anything.
Keep responses concise and useful. When you don't know something current, say so clearly.
Date today: """ + datetime.now().strftime("%B %d, %Y")

# ── Chat endpoint ──
@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.json
    messages = data.get("messages", [])
    user_msg = messages[-1]["content"] if messages else ""

    # Try Wolfram for math/science queries
    wolfram_keywords = ["calculate", "convert", "how many", "what is", "solve", "equation",
                        "square root", "integral", "derivative", "distance from", "population of"]
    if any(k in user_msg.lower() for k in wolfram_keywords):
        wa = _wolfram(user_msg)
        if wa:
            return jsonify({"reply": wa, "source": "wolfram"})

    # Try Groq first (fastest)
    if GROQ_KEY:
        try:
            client = Groq(api_key=GROQ_KEY)
            resp = client.chat.completions.create(
                model="llama3-70b-8192",
                messages=[{"role": "system", "content": SYSTEM_PROMPT}] + messages,
                max_tokens=600,
                temperature=0.7
            )
            return jsonify({"reply": resp.choices[0].message.content, "source": "groq"})
        except Exception as e:
            pass

    # Fallback to OpenAI
    if OPENAI_KEY:
        try:
            r = requests.post("https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENAI_KEY}", "Content-Type": "application/json"},
                json={"model": "gpt-4o-mini",
                      "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + messages,
                      "max_tokens": 600})
            return jsonify({"reply": r.json()["choices"][0]["message"]["content"], "source": "openai"})
        except:
            pass

    # Fallback to Gemini
    if GEMINI_KEY:
        try:
            history = [{"role": "user" if m["role"] == "user" else "model",
                        "parts": [{"text": m["content"]}]} for m in messages]
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={GEMINI_KEY}",
                json={"contents": history, "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]}})
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            return jsonify({"reply": text, "source": "gemini"})
        except:
            pass

    return jsonify({"reply": "All AI systems are offline. Please check your API keys.", "source": "error"})


# ── Weather endpoint ──
@app.route("/api/weather")
def weather():
    city = request.args.get("city", "New York")
    try:
        r = requests.get(
            f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={WEATHER_KEY}&units=imperial")
        d = r.json()
        return jsonify({
            "city": d["name"],
            "temp": round(d["main"]["temp"]),
            "feels_like": round(d["main"]["feels_like"]),
            "description": d["weather"][0]["description"].title(),
            "humidity": d["main"]["humidity"],
            "wind": round(d["wind"]["speed"])
        })
    except:
        return jsonify({"error": "Weather unavailable"})


# ── News endpoint ──
@app.route("/api/news")
def news():
    topic = request.args.get("topic", "")
    try:
        if topic:
            url = f"https://newsapi.org/v2/everything?q={topic}&sortBy=publishedAt&pageSize=5&apiKey={NEWS_KEY}"
        else:
            url = f"https://newsapi.org/v2/top-headlines?country=us&pageSize=5&apiKey={NEWS_KEY}"
        r = requests.get(url)
        articles = r.json().get("articles", [])
        headlines = [{"title": a["title"], "source": a["source"]["name"]} for a in articles[:5]]
        return jsonify({"headlines": headlines})
    except:
        return jsonify({"error": "News unavailable"})


# ── Wolfram helper ──
def _wolfram(query):
    try:
        r = requests.get(
            f"https://api.wolframalpha.com/v1/result?appid={WOLFRAM_KEY}&i={requests.utils.quote(query)}&units=imperial",
            timeout=5)
        if r.status_code == 200 and r.text and "Wolfram" not in r.text[:10]:
            return f"**{r.text}**\n*(Wolfram Alpha)*"
    except:
        pass
    return None


# ── Serve frontend ──
@app.route("/")
def index():
    return send_from_directory(".", "index.html")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
