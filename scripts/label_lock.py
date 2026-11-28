#!/usr/bin/env python3
"""Exact source-label lock. Uses only explicitly supplied local JSON files."""
import argparse
import json
import sys
from pathlib import Path

FIELDS = ("source", "caption_en", "caption_zh", "labels", "reading_note_zh", "uncertainty_zh")

def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: {!r}".format(key))
        result[key] = value
    return result

def reject_constant(token):
    raise ValueError("non-JSON number: " + token)

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=unique_pairs, parse_constant=reject_constant)

def shape(obj, keys, where):
    if type(obj) is not dict or set(obj) != set(keys):
        raise ValueError(where + " must contain exactly: " + ", ".join(keys))

def string(value, where, required=False):
    if type(value) is not str or (required and not value.strip()):
        raise ValueError(where + (" must be a nonblank string" if required else " must be a string"))
    value.encode("utf-8")  # Reject lone surrogate escapes. No text is rewritten.

def labels(doc, where):
    if type(doc) is not list:
        raise ValueError(where + " must be an array")
    return doc

def parse_manifest(doc):
    shape(doc, ("labels",), "manifest")
    rows = {}
    for row in labels(doc["labels"], "manifest.labels"):
        shape(row, ("id", "source", "mode"), "manifest row")
        key = row["id"]
        string(key, "manifest id", required=True)
        string(row["source"], "manifest source glyph", required=True)
        if row["mode"] not in ("translate", "copy"):
            raise ValueError("manifest mode must be translate or copy")
        if key in rows:
            raise ValueError("duplicate manifest id: {!r}".format(key))
        rows[key] = row
    return rows

def parse_translations(doc, manifest):
    shape(doc, ("labels",), "translations")
    rows = {}
    for row in labels(doc["labels"], "translations.labels"):
        shape(row, ("id", "zh"), "translation row")
        key = row["id"]
        string(key, "translation id", required=True)
        string(row["zh"], "zh", required=key in manifest and manifest[key]["mode"] == "translate")
        if key in rows:
            raise ValueError("duplicate translation id: {!r}".format(key))
        rows[key] = row["zh"]
    missing, extra = set(manifest) - set(rows), set(rows) - set(manifest)
    if missing or extra:
        raise ValueError("unmatched ids: missing={!r}; extra={!r}".format(sorted(missing), sorted(extra)))
    return rows

def parse_payload(obj):
    shape(obj, FIELDS, "payload")
    for key in FIELDS:
        if key != "labels":
            string(obj[key], key)
    for row in labels(obj["labels"], "payload.labels"):
        shape(row, ("en", "zh"), "payload label")
        string(row["en"], "payload en")
        string(row["zh"], "payload zh")
    return obj

def align(payload, manifest):
    if len(payload["labels"]) != len(manifest):
        raise ValueError("payload label count does not match manifest")

def check(payload, manifest):
    align(payload, manifest)
    for row, (key, entry) in zip(payload["labels"], manifest.items()):
        source = entry["source"]
        if row["en"] != source:
            raise ValueError("source glyph mismatch at {!r}: expected {!r}, got {!r}".format(key, source, row["en"]))
        if entry["mode"] == "copy" and row["zh"] != source:
            raise ValueError("copy glyph mismatch at {!r}: expected {!r}, got {!r}".format(key, source, row["zh"]))
        if entry["mode"] == "translate":
            string(row["zh"], "payload zh", required=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    merge = sub.add_parser("merge", help="write repaired six-field payload to UTF-8 stdout")
    test = sub.add_parser("check", help="fail if source labels differ from manifest")
    for command in (merge, test):
        command.add_argument("--manifest", required=True)
        command.add_argument("--payload", required=True)
    merge.add_argument("--translations", required=True)
    args = parser.parse_args()
    try:
        manifest = parse_manifest(read(args.manifest))
        payload = parse_payload(read(args.payload))
        if args.action == "merge":
            rows = parse_translations(read(args.translations), manifest)
            align(payload, manifest)
            payload["labels"] = [
                {"en": item["source"], "zh": item["source"] if item["mode"] == "copy" else rows[key]}
                for key, item in manifest.items()
            ]
            data = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        else:
            data = "Label lock OK ({} labels).\n".format(len(manifest))
        check(payload, manifest)
        sys.stdout.buffer.write(data.encode("utf-8"))
        return 0
    except (OSError, ValueError, UnicodeError) as exc:
        sys.stderr.write("Label lock: " + str(exc) + "\n")
        return 2

if __name__ == "__main__":
    sys.exit(main())
