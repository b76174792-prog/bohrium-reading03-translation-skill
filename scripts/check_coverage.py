"""Read three JSON files: frozen source inventory, target bindings, actual result."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

NUMBER = r"[+\-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+\-]?\d+)?"
CITE = re.compile(r"\[\s*\d+(?:\s*[,;–-]\s*\d+)*\s*\]")
UNIT_ATOM = r"(?:mmol|µmol|nmol|mol|km|cm|mm|µm|nm|kg|mg|µg|ng|mL|µL|mV|kV|mA|µA|kPa|MPa|Pa|GHz|MHz|kHz|Hz|min|ms|µs|°C|°F|mM|nM|µM|rpm|V|A|W|K|L|m|s|h|g|J)"
POWER = r"(?:\^[+\-]?\d+|[⁺⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)?"
UNIT = rf"(?:%|{UNIT_ATOM}{POWER}(?:\s*[/·⋅]\s*{UNIT_ATOM}{POWER})*)(?![a-zA-Z0-9µ/^²³⁰¹⁴⁵⁶⁷⁸⁹⁺⁻]|\s*[/·⋅])"
QUANTITY = re.compile(r"(?<![A-Za-z0-9_.])(" + NUMBER + r")\s*(" + UNIT + ")")
SUPER = str.maketrans("⁺⁻⁰¹²³⁴⁵⁶⁷⁸⁹", "+-0123456789")
MARKS = str.maketrans({"−":"-","μ":"µ","［":"[","］":"]","％":"%","；":";","，":","})
def normalized(text):
    return text.translate(MARKS)
def inventory_tokens(text):
    s = normalized(text)
    refs = Counter(re.sub(r"\s+","",x).replace("–","-") for x in CITE.findall(s))
    s = CITE.sub(" ",s)
    quantities = Counter()
    numbers = Counter()
    def take_quantity(match):
        n, u = match.groups()
        u = re.sub(r"[⁺⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+", lambda x: "^" + x[0].translate(SUPER), u)
        u = re.sub(r"\s+", "", u).replace("⋅", "·")
        quantities[n+" "+u] += 1
        numbers[n] += 1
        return " "
    numbers.update(re.findall(NUMBER, QUANTITY.sub(take_quantity,s)))
    return {"citations":refs, "numbers":numbers, "quantities":quantities}
def pointer_parts(path):
    if not isinstance(path,str) or (path and not path.startswith("/")) or re.search(r"~(?![01])",path):
        raise ValueError("Invalid JSON pointer: "+str(path))
    return [k.replace("~1","/").replace("~0","~") for k in path.split("/")[1:]]
def child(obj,key):
    if isinstance(obj,dict): return obj[key]
    if isinstance(obj,list) and re.fullmatch(r"0|[1-9]\d*",key): return obj[int(key)]
    raise ValueError("No JSON child "+key)
def get(obj,path):
    for key in pointer_parts(path): obj=child(obj,key)
    return obj
def fields(obj,parts,path=""):
    if not parts:
        if not isinstance(obj,str): raise ValueError("Target is not text: "+path)
        yield path,obj
        return
    first,*rest=parts
    if first=="*" and not isinstance(obj,list): raise ValueError("Wildcard requires an array: "+path)
    for k in ([str(i) for i in range(len(obj))] if first=="*" else [first]):
        esc=k.replace("~","~0").replace("/","~1")
        yield from fields(child(obj,k),rest,path+"/"+esc)
def compact(s):
    return re.sub(r"\s+","",s)
def has_literal(text, literal):
    # Remove spacing inside expressions while retaining the boundary at each end.
    chars = [re.escape(c) for c in literal if not c.isspace()]
    pattern = r"\s*".join(chars)
    edge = r"[A-Za-z0-9_α-ωΑ-Ω⁰¹²³⁴⁵⁶⁷⁸⁹₀-₉*/^]"
    return bool(re.search("(?<!"+edge+")"+pattern+"(?!"+edge+")",text))

def has_content(gap):
    # Only layout labels actually left outside mapped strings may be ignored.
    for label in ("原文：","译文：","EN:","ZH:","中："):
        gap=gap.replace(label,"")
    return bool(gap.strip())

def unique_keys(items):
    out={}
    for k,v in items:
        if k in out: raise ValueError("Duplicate JSON key: "+k)
        out[k]=v
    return out
def verify(manifest, mapping, result):
    issues=[]
    def flag(code, unit="", **detail):
        issues.append(dict(code=code,unit=unit,**detail))
    units={}
    for row in manifest["units"]:
        uid=row["id"]
        if not isinstance(uid,str) or not uid or uid in units: raise ValueError("Non-unique or empty inventory ID")
        if not row["parts"] or not all(isinstance(p[k],str) and p[k].strip() for p in row["parts"] for k in ("at","text")):
            raise ValueError("Source text and source anchor required: "+uid)
        units[uid]=row
    if not units or not manifest["targets"]: raise ValueError("Empty inventory or target scope")
    if "case_at" in manifest and get(result,manifest["case_at"])!=manifest["case_id"]: flag("case_id")
    targets={}
    for rule in manifest["targets"]:
        for path,text in fields(result,pointer_parts(rule)):
            if path in targets: raise ValueError("Overlapping target selectors: "+path)
            targets[path]=text
    used=defaultdict(list)
    seen=Counter()
    for role in ("bindings","echoes"):
        for row in mapping.get(role,[]):
            uid=row["id"]
            if uid not in units:
                flag("unknown_unit",uid)
                continue
            if role=="bindings": seen[uid]+=1
            path=row["target"]
            if path not in targets:
                flag("outside_target",uid,path=path)
                continue
            text=targets[path]
            span=row.get("span",[0,len(text)])
            if not (isinstance(span,list) and len(span)==2 and all(type(i) is int for i in span) and 0<=span[0]<span[1]<=len(text)):
                flag("invalid_span",uid,path=path)
                continue
            start,end=span
            frag=text[start:end]
            parts=units[uid]["parts"]
            source=" ".join(p["text"] for p in parts)
            if role=="echoes":
                verified=[source]+[p["text"] for p in parts]+[p["at"] for p in parts]
                if compact(frag) not in [compact(v) for v in verified]:
                    flag("unverified_echo",uid,path=path)
                used[path].append((start,end,uid))
                continue
            used[path].append((start,end,uid))
            if not frag.strip(): flag("empty_target",uid)
            if compact(source)==compact(frag) and re.search(r"[^\W\d_]{3,}",source):
                flag("source_echo",uid)
            if "locator_sibling" in manifest:
                key = manifest["locator_sibling"].replace("~","~0").replace("/","~1")
                required = path.rsplit("/",1)[0]+"/"+key
                if row.get("locator")!=required: flag("locator_binding",uid,expected=required)
            if "locator" in row:
                value=get(result,row["locator"])
                if not isinstance(value,str): raise ValueError("Locator must point at a string")
                for part in parts:
                    token=re.escape(part["at"])
                    if not re.search(r"(?<![A-Za-z0-9_])"+token+r"(?![A-Za-z0-9_])",value):
                        flag("locator",uid,expected=part["at"],path=row["locator"])
            if "source_sibling" in manifest:
                key = manifest["source_sibling"].replace("~","~0").replace("/","~1")
                if row.get("span") is not None or not path or not key:
                    raise ValueError("source_sibling requires one whole translation field per source unit")
                original_path = path.rsplit("/",1)[0]+"/"+key
                if original_path in targets:
                    raise ValueError("Source field cannot also be a target: "+original_path)
                original = get(result,original_path)
                if not isinstance(original,str):
                    raise ValueError("Source sibling must be a text field: "+original_path)
                if " ".join(original.split()) != " ".join(source.split()):
                    flag("source_text",uid,path=original_path)
            expected,observed=inventory_tokens(source),inventory_tokens(frag)
            for kind,want in expected.items():
                got=observed[kind]
                if got!=want:
                    flag(kind,uid,path=path,missing=dict(want-got),extra=dict(got-want))
            for lock in units[uid].get("locks",[]):
                literal=lock["source"]; variants=lock.get("accept",[literal])
                if not literal.strip() or compact(literal) not in compact(source) or not isinstance(variants,list) or not variants or not all(isinstance(v,str) and v.strip() for v in variants):
                    raise ValueError("Invalid source lock: "+uid)
                if not any(has_literal(frag,v) for v in variants):
                    flag("lock",uid,expected=literal,path=path)
            clauses=[compact(x) for x in re.split(r"[。！？!?\n]+|(?<=\w)\.(?=\s|$)",frag) if compact(x)]
            if any(a==b and len(a)>=3 for a,b in zip(clauses,clauses[1:])): flag("repeated_sentence",uid)
    for uid in units:
        if seen[uid]!=1: flag("missing_unit" if not seen[uid] else "duplicate_unit",uid,count=seen[uid])
    for path,text in targets.items():
        pos=0
        for start,end,uid in sorted(used[path]):
            if start<pos: flag("overlap",uid,path=path,span=[start,end])
            if has_content(text[pos:start]): flag("unmapped_text",path=path,span=[pos,start])
            pos=max(pos,end)
        if has_content(text[pos:]): flag("unmapped_text",path=path,span=[pos,len(text)])
    return dict(source_units=len(units),target_fields=len(targets),issues=issues)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--skeleton", action="store_true", help="print editable target bindings for a frozen inventory")
    p.add_argument("inventory",type=Path)
    for key in ("bindings","result"): p.add_argument(key,type=Path,nargs="?")
    a=p.parse_args()
    try:
        if a.skeleton:
            if a.bindings or a.result: p.error("--skeleton takes only the inventory")
            inventory=json.loads(a.inventory.read_text(encoding="utf-8-sig"),object_pairs_hook=unique_keys)
            rows=[{"id":r["id"],"target":None} for r in inventory["units"]]
            print(json.dumps({"bindings":rows},ensure_ascii=False,indent=2))
            return 0
        if not a.bindings or not a.result: p.error("supply inventory, bindings and result")
        docs=[json.loads(path.read_text(encoding="utf-8-sig"),object_pairs_hook=unique_keys) for path in (a.inventory,a.bindings,a.result)]
        report=verify(*docs)
        status=1 if report["issues"] else 0
    except (OSError,KeyError,TypeError,ValueError,IndexError,AttributeError) as e:
        report={"issues":[{"code":"invalid_input","detail":str(e)}]}
        status=2
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return status
if __name__=="__main__": sys.exit(main())
