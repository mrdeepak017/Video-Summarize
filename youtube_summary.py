"""YouTube video summariser (free, no API key).

Install:  pip install youtube-transcript-api
Run:      python youtube_summary.py
"""

import re
from collections import Counter
from urllib.parse import urlparse, parse_qs

# Common words that do not tell us what the video is about
STOP_WORDS = set("""
a an the and or but if so of to in on at for from with by as is are was were be been
am i you he she it we they them this that these those my your our their its me us
do does did have has had can could will would should just like not no yes also very
really going gonna know get got one what when where which who how why there here
then than now all some about into out up down over okay um uh
""".split())


def get_video_id(url):
    """Take the video ID from a YouTube link."""
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()
    parts = [p for p in parsed.path.split("/") if p]
    video_id = None

    if host.endswith("youtu.be") and parts:
        video_id = parts[0]
    elif host.endswith("youtube.com"):
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [None])[0]
        elif len(parts) >= 2 and parts[0] in ("shorts", "embed", "live"):
            video_id = parts[1]

    if video_id and re.fullmatch(r"[\w-]{11}", video_id):
        return video_id
    raise ValueError("This is not a valid YouTube video link.")


def get_transcript(video_id):
    """Download the captions of the video as one long text."""
    from youtube_transcript_api import YouTubeTranscriptApi

    transcript = YouTubeTranscriptApi().fetch(video_id, languages=["en", "en-IN"])
    return " ".join(snippet.text for snippet in transcript)


def split_sentences(text, max_words=30):
    """Split into sentences. Auto captions often have no full stops,
    so very long pieces are cut into smaller parts."""
    text = re.sub(r"\[.*?\]", " ", text)          # remove [Music], [Applause]
    text = re.sub(r"\s+", " ", text).strip()
    sentences = []
    for piece in re.split(r"(?<=[.!?])\s+", text):
        words = piece.split()
        for i in range(0, len(words), max_words):
            sentences.append(" ".join(words[i:i + max_words]))
    return sentences


def important_words(sentence):
    words = re.findall(r"[a-z']+", sentence.lower())
    return [w for w in words if w not in STOP_WORDS and len(w) > 2]


def summarise(text, count=5):
    """Pick the sentences that use the most frequent important words."""
    sentences = split_sentences(text)
    frequency = Counter(w for s in sentences for w in important_words(s))

    def score(index):
        words = important_words(sentences[index])
        if len(words) < 3:                        # ignore very short lines
            return 0
        return sum(frequency[w] for w in words) / len(words)

    best = sorted(range(len(sentences)), key=score, reverse=True)[:count]
    summary = [sentences[i] for i in sorted(best)]  # keep video order
    keywords = [w for w, _ in frequency.most_common(8)]
    return summary, keywords


def main():
    url = input("Paste YouTube link: ")
    try:
        text = get_transcript(get_video_id(url))
    except ValueError as error:
        print(error)
        return
    except Exception as error:
        print("Could not get captions for this video.")
        print("Reason:", type(error).__name__)
        return

    summary, keywords = summarise(text)

    print("\n--- SUMMARY ---")
    for line in summary:
        print("-", line)
    print("\n--- KEYWORDS ---")
    print(", ".join(keywords))


if __name__ == "__main__":
    main()
