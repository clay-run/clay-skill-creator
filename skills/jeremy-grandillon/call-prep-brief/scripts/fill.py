"""Fill a node template with real ids and print the JSON for `clay workflows nodes create --input`.

Usage: python3 "$SKILL/scripts/fill.py" "$SKILL/scripts/templates/1_read_events.json" TRIGGER=wfn_... > "$WORK/step.json"
Placeholders look like <NAME>. A value "<CONTENTS OF file>" is replaced by that file from this folder,
or by your own copy if you pass file=path, for example gather_node.py=$WORK/gather_node.py.
"""
import json
import os
import re
import sys

here = os.path.dirname(os.path.abspath(__file__))
text = open(sys.argv[1]).read()
files = {}
for pair in sys.argv[2:]:
    key, value = pair.split("=", 1)
    if "." in key:  # a file override, e.g. gather_node.py=$WORK/gather_node.py
        files[key] = value
        continue
    if not value:
        sys.exit("empty id for %s: the step that should have returned it failed" % key)
    text = text.replace("<%s>" % key, value)
left = re.findall(r"<[A-Z_]+>", text)
if left:
    sys.exit("missing ids for: " + ", ".join(sorted(set(left))))
spec = json.loads(text)
for key, value in list(spec.items()):
    if isinstance(value, str) and value.startswith("<CONTENTS OF ") and value.endswith(">"):
        name = value[len("<CONTENTS OF "):-1]
        spec[key] = open(files.get(name) or os.path.join(here, name)).read()  # e.g. gather_node.py, next to this script
print(json.dumps(spec, ensure_ascii=False))
