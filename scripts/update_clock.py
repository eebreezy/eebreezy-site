"""Update the saved setting when the Bulletin publishes a verified new value."""

import json
import re
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

SOURCE = "https://thebulletin.org/doomsday-clock/"
DATA = Path(__file__).resolve().parents[1] / "clock.json"
READING = r"(\d+)\s+(seconds?|minutes?)\s+to midnight"
ANNOUNCEMENT = re.compile(
    r"\bOn ([A-Z][a-z]+ \d{1,2}, \d{4}),\s+the Doomsday Clock\s+"
    r"(?:was|has been|is)\s+set\s+(?:at|to)\s+" + READING,
    re.IGNORECASE,
)


class PageText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.ignored = False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.ignored = True

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.ignored = False
        if tag in {"p", "div", "h1", "h2", "h3", "br"}:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(data)


def seconds(quantity, unit):
    return int(quantity) * (60 if unit.lower().startswith("minute") else 1)


def parse_setting(html, today):
    page = PageText()
    page.feed(html)
    content = " ".join("".join(page.parts).split())
    headings = {seconds(*match) for match in re.findall(
        r"\bIt is now\s+" + READING, content, re.IGNORECASE
    )}
    readings = {
        (datetime.strptime(day, "%B %d, %Y").date(), seconds(amount, unit))
        for day, amount, unit in ANNOUNCEMENT.findall(content)
    }
    if len(headings) != 1 or not readings:
        raise ValueError("Could not identify both the current headline and a dated announcement.")
    newest = max(day for day, _ in readings)
    values = {value for day, value in readings if day == newest}
    if values != headings or not 0 < next(iter(values)) < 3600 or newest > today:
        raise ValueError("The headline and newest dated announcement disagree or are invalid.")
    return {"date": newest.isoformat(), "seconds": next(iter(values))}


def main():
    request = Request(SOURCE, headers={"User-Agent": "Eebreezy Doomsday Clock source check/1.0"})
    with urlopen(request, timeout=25) as response:
        html = response.read().decode(response.headers.get_content_charset() or "utf-8")
    setting = parse_setting(html, datetime.now(timezone.utc).date())
    history = json.loads(DATA.read_text(encoding="utf-8"))
    previous = max(history, key=lambda entry: entry["date"])
    if date.fromisoformat(setting["date"]) <= date.fromisoformat(previous["date"]):
        print("No newer dated announcement.")
        return
    history.append(setting)
    next_file = DATA.with_suffix(".tmp")
    next_file.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    next_file.replace(DATA)
    print(f'Saved {setting["seconds"]} seconds for {setting["date"]}.')


if __name__ == "__main__":
    main()
