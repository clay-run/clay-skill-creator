import html
import re

# Turn the HubSpot notes (object 0-46) into plain text, newest first, for the writer agent (free).
# Input notes is wired from the HubSpot lookup step's $.result.results.
MAX_CHARS = 3000


def _clean(body):
    text = re.sub(r"</p>\s*", "\n", body or "", flags=re.I)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def handler(context):
    try:
        found = context.get_input("notes")
    except Exception:
        found = None
    found = found or []
    if isinstance(found, dict):
        found = found.get("results") or []
    notes = []
    for item in found:
        props = (item or {}).get("properties") or {}
        body = _clean(props.get("hs_note_body"))
        if body:
            notes.append(((props.get("hs_timestamp") or "")[:10], body))
    notes.sort(key=lambda n: n[0], reverse=True)
    text = "\n\n".join(f"{day}\n{body}" for day, body in notes)
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS].rsplit("\n", 1)[0]
    return {"hubspot_notes": text or "No notes in HubSpot for this company.", "note_count": len(notes)}
