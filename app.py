"""Interactive website for the YouTube summariser.

Run:  python app.py
Open: http://127.0.0.1:5000
"""

import hmac
import os
from datetime import date
from functools import lru_cache

from flask import Flask, Response, jsonify, request

from youtube_ai_summary import MODEL, ai_summary, build_prompt, load_api_key
from youtube_summary import get_transcript, get_video_id, summarise

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 500_000  # reject very large requests


@app.before_request
def check_password():
    """Online, set APP_PASSWORD so strangers cannot use your AI limit."""
    password = os.environ.get("APP_PASSWORD")
    if not password:
        return None
    auth = request.authorization
    given = (auth.password or "") if auth else ""
    if hmac.compare_digest(given.encode(), password.encode()):
        return None
    return Response("Password needed", 401, {"WWW-Authenticate": 'Basic realm="Summary"'})


@lru_cache(maxsize=20)
def cached_transcript(video_id):
    """Keep captions in memory so the same video is not downloaded twice."""
    return get_transcript(video_id)


usage = {"day": None, "count": 0}


def under_daily_limit():
    """Stop visitors from using up the whole AI limit in one day."""
    if usage["day"] != date.today():
        usage.update(day=date.today(), count=0)
    usage["count"] += 1
    return usage["count"] <= int(os.environ.get("DAILY_LIMIT", "50"))


def video_summary(video_id, add_tamil, api_key):
    """Let Gemini watch the public video when captions cannot be downloaded."""
    from google import genai

    tamil = " Then add a short explanation in simple Tamil." if add_tamil else ""
    prompt = ("Summarise this video in simple English. Use only what is in the video.\n"
              "Write the answer in this format:\n"
              '## Overview\n'
              '2 or 3 lines about what the video is about.\n'
              '## Important points\n'
              '6 to 10 bullets in the order of the video. Start each with a short **title**, then explain it in 1 or 2 sentences. For a very short video, give fewer.\n'
              '## Key takeaways\n'
              'The 3 most important things to remember.\n' + tamil)
    client = genai.Client(api_key=api_key)  # keep it open during the request
    interaction = client.interactions.create(
        model=MODEL,
        input=[
            {"type": "text", "text": prompt},
            {"type": "video", "uri": "https://www.youtube.com/watch?v=" + video_id},
        ],
    )
    return interaction.output_text


def fail(message):
    return jsonify(error=message), 400


@app.post("/api/transcript")
def transcript_step():
    """Step 1: check the link and download the captions."""
    try:
        video_id = get_video_id(request.get_json().get("url", ""))
    except ValueError as error:
        return fail(str(error))
    try:
        words = len(cached_transcript(video_id).split())
    except Exception as error:
        print(error)
        if request.get_json().get("mode") != "ai":
            return fail("Captions are not available. Choose AI summary.")
        words = 0  # Gemini will read the video itself
    return jsonify(video_id=video_id, words=words)


@app.post("/api/summary")
def summary_step():
    """Step 2: write the summary."""
    data = request.get_json()
    try:
        transcript = data.get("transcript", "").strip()  # pasted by the user
        video_id = None
        if not transcript:
            video_id = get_video_id(data.get("url", ""))
            try:
                transcript = cached_transcript(video_id)
            except Exception as error:
                print(error)
                if data.get("mode") == "basic":
                    return fail("Captions are not available. Choose AI summary.")

        if data.get("mode") == "basic":
            sentences, keywords = summarise(transcript)
            text = "\n".join("- " + s for s in sentences)
            return jsonify(summary=text, keywords=keywords)

        api_key = load_api_key()
        if not api_key:
            return fail("No API key. Paste your key into api_key.txt and save it.")
        if not under_daily_limit():
            return fail("Today's limit is reached. Please try tomorrow.")
        add_tamil = bool(data.get("tamil"))
        if transcript:
            text = ai_summary(build_prompt(transcript, add_tamil), api_key)
        else:
            text = video_summary(video_id, add_tamil, api_key)
        return jsonify(summary=text, keywords=[])
    except Exception as error:
        print(error)  # full message appears in the terminal
        return fail(f"Summary failed ({type(error).__name__}). Check the terminal.")


@app.get("/")
def home():
    return PAGE


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>YouTube Summary</title>
<style>
  :root { --bg:#f4f5f7; --card:#fff; --text:#1d2129; --line:#d9dce1; --accent:#c4211c; }
  body.dark { --bg:#121316; --card:#1c1e23; --text:#e8e9ec; --line:#33363d; --accent:#e5484d; }
  * { box-sizing: border-box; }
  body { font-family: system-ui, sans-serif; background: var(--bg); color: var(--text);
         margin: 0; padding: 24px 16px; }
  main { max-width: 720px; margin: auto; }
  header { display: flex; justify-content: space-between; align-items: center; }
  h1 { font-size: 26px; }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 12px;
          padding: 20px; margin-top: 16px; }
  .row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
  input[type=url] { flex: 1; min-width: 200px; padding: 12px; font-size: 16px;
          background: var(--bg); color: var(--text); border: 1px solid var(--line);
          border-radius: 8px; }
  button { padding: 10px 16px; border-radius: 8px; border: 1px solid var(--line);
           background: var(--card); color: var(--text); cursor: pointer; font-size: 15px; }
  button.primary, button.on { background: var(--accent); border-color: var(--accent); color: #fff; }
  button:disabled { opacity: .5; cursor: wait; }
  textarea { width: 100%; margin-top: 8px; padding: 10px; background: var(--bg);
             color: var(--text); border: 1px solid var(--line); border-radius: 8px; }
  summary { cursor: pointer; margin-top: 8px; }
  iframe { width: 100%; aspect-ratio: 16/9; border: 0; border-radius: 8px; }
  .step { opacity: .4; margin: 6px 0; }
  .step.active { opacity: 1; font-weight: 600; }
  .step.done { opacity: 1; }
  .step.done::after { content: " ✓"; color: #1a9d55; }
  .chip { border: 1px solid var(--line); border-radius: 20px; padding: 4px 12px; font-size: 14px; }
  #output { line-height: 1.7; }
  .error { color: var(--accent); }
  [hidden] { display: none !important; }
</style>
</head>
<body>
<main>
  <header>
    <h1>YouTube Video Summary</h1>
    <button id="theme">Dark mode</button>
  </header>

  <form class="card" id="form">
    <div class="row">
      <input type="url" id="url" placeholder="Paste a YouTube link">
      <button type="button" id="paste">Paste</button>
    </div>
    <p class="row">
      <button type="button" class="mode on" data-mode="ai">AI summary</button>
      <button type="button" class="mode" data-mode="basic">Basic summary</button>
      <label id="tamilBox"><input type="checkbox" id="tamil"> Add Tamil</label>
    </p>
    <details>
      <summary>Captions not working? Paste the transcript here</summary>
      <textarea id="transcript" rows="6" placeholder="YouTube: open the description, click Show transcript, copy and paste"></textarea>
    </details>
    <p><button class="primary" id="go">Summarise</button></p>
  </form>

  <div class="card" id="preview" hidden><iframe id="video" allowfullscreen title="Video"></iframe></div>

  <div class="card" id="progress" hidden>
    <div class="step" id="s1">Getting captions</div>
    <div class="step" id="s2">Writing summary</div>
    <div id="time"></div>
  </div>

  <div class="card error" id="error" hidden></div>

  <div class="card" id="result" hidden>
    <div class="row">
      <button id="copy">Copy</button>
      <button id="download">Download</button>
      <button id="listen">Read aloud</button>
      <button id="bigger">Bigger text</button>
    </div>
    <div id="output"></div>
    <p class="row" id="keywords"></p>
  </div>

  <div class="card" id="historyBox" hidden><b>Recent videos</b><div id="history" class="row"></div></div>
</main>

<script>
const $ = id => document.getElementById(id);
let mode = "ai", summaryText = "", size = 16, recent = [];

$("theme").onclick = () => {
  const dark = document.body.classList.toggle("dark");
  $("theme").textContent = dark ? "Light mode" : "Dark mode";
};

$("paste").onclick = async () => {
  try { $("url").value = await navigator.clipboard.readText(); }
  catch { $("url").focus(); }
};

document.querySelectorAll(".mode").forEach(button => button.onclick = () => {
  mode = button.dataset.mode;
  document.querySelectorAll(".mode").forEach(b => b.classList.toggle("on", b === button));
  $("tamilBox").hidden = mode !== "ai";
});

async function post(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function setStep(id, state) { $(id).className = "step " + state; }

// Show headings, bullets and **bold** safely (no raw HTML from the AI)
function show(text) {
  $("output").textContent = "";
  for (const line of text.split("\n")) {
    const heading = /^#+\s/.test(line);
    const bullet = /^\s*[-*]\s+/.test(line);
    const clean = line.replace(/^#+\s/, "").replace(/^\s*[-*]\s+/, "• ");
    const p = document.createElement(heading ? "h3" : "div");
    clean.split("**").forEach((part, i) => {
      const node = document.createElement(i % 2 ? "b" : "span");
      node.textContent = part;
      p.appendChild(node);
    });
    if (bullet) p.style.paddingLeft = "12px";
    if (!clean.trim()) p.style.height = "10px";
    $("output").appendChild(p);
  }
}

$("form").onsubmit = async event => {
  event.preventDefault();
  const url = $("url").value.trim();
  const transcript = $("transcript").value.trim();
  const body = { url, mode, tamil: $("tamil").checked, transcript };
  if (!url && !transcript) {
    $("error").textContent = "Paste a YouTube link or a transcript.";
    $("error").hidden = false;
    return;
  }
  speechSynthesis.cancel();
  $("error").hidden = $("result").hidden = $("preview").hidden = true;
  $("progress").hidden = false;
  $("go").disabled = true;
  setStep("s1", "active"); setStep("s2", "");
  const start = Date.now();
  const timer = setInterval(() =>
    $("time").textContent = Math.round((Date.now() - start) / 1000) + " seconds", 500);

  try {
    let info = null;
    if (!transcript) {
      info = await post("/api/transcript", body);
      $("video").src = "https://www.youtube-nocookie.com/embed/" + info.video_id;
      $("preview").hidden = false;
      $("s1").textContent = info.words
        ? "Getting captions (" + info.words + " words)"
        : "No captions, AI will watch the video (slower)";
    } else {
      $("s1").textContent = "Using your transcript";
    }
    setStep("s1", "done"); setStep("s2", "active");

    const data = await post("/api/summary", body);
    setStep("s2", "done");
    summaryText = data.summary;
    show(summaryText);
    $("keywords").textContent = "";
    for (const word of data.keywords) {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = word;
      $("keywords").appendChild(chip);
    }
    $("result").hidden = false;
    if (info) addHistory(url, info.video_id);
  } catch (error) {
    $("error").textContent = error.message;
    $("error").hidden = false;
  } finally {
    clearInterval(timer);
    $("go").disabled = false;
  }
};

$("url").onfocus = () => $("s1").textContent = "Getting captions";

function addHistory(url, id) {
  recent = [{ url, id }, ...recent.filter(r => r.id !== id)].slice(0, 5);
  $("history").textContent = "";
  for (const item of recent) {
    const button = document.createElement("button");
    button.textContent = item.id;
    button.onclick = () => { $("url").value = item.url; scrollTo(0, 0); };
    $("history").appendChild(button);
  }
  $("historyBox").hidden = false;
}

$("copy").onclick = async () => {
  await navigator.clipboard.writeText(summaryText);
  $("copy").textContent = "Copied ✓";
  setTimeout(() => $("copy").textContent = "Copy", 1500);
};

$("download").onclick = () => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([summaryText], { type: "text/plain" }));
  link.download = "summary.txt";
  link.click();
  URL.revokeObjectURL(link.href);
};

$("listen").onclick = () => {
  if (speechSynthesis.speaking) return speechSynthesis.cancel();
  speechSynthesis.speak(new SpeechSynthesisUtterance(summaryText.replace(/[*#]/g, "")));
};

$("bigger").onclick = () => {
  size = size >= 22 ? 16 : size + 2;
  $("output").style.fontSize = size + "px";
};
</script>
</body>
</html>"""


if __name__ == "__main__":
    # Hosting services give a PORT number. On your computer it stays private.
    port = os.environ.get("PORT")
    app.run(host="0.0.0.0" if port else "127.0.0.1", port=int(port or 5000))
