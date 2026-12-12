"""Generează generated/schema.json și generated/types.ts din modelele Pydantic.

Rulare, din rădăcina repo-ului:
    python packages/contracts/scripts/generate.py
"""

import json
import subprocess
import sys
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel
from pydantic.json_schema import models_json_schema

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import multivers_contracts as mc  # noqa: E402

OUT = ROOT / "generated"


def contract_models() -> list[type[BaseModel]]:
    skip = {"Model", "BaseModel"}
    return [
        obj
        for name, obj in vars(mc.models).items()
        if isinstance(obj, type) and issubclass(obj, BaseModel) and name not in skip
    ]


def contract_enums() -> list[type[StrEnum]]:
    return [obj for obj in vars(mc.enums).values() if isinstance(obj, type) and issubclass(obj, StrEnum) and obj is not StrEnum]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    models = contract_models()
    # intrările (ce trimite interfața) au câmpuri opționale; răspunsurile le au pe toate
    inputs = ("Create", "Request", "Update", "In", "Submit")
    mode = lambda m: "validation" if m.__name__.endswith(inputs) else "serialization"  # noqa: E731
    _, schema = models_json_schema([(m, mode(m)) for m in models], ref_template="#/$defs/{model}")
    # un model folosit și la intrare și la ieșire apare de două ori: X (răspuns) și XInput
    text = json.dumps(schema, ensure_ascii=False)
    for name in [k for k in schema["$defs"] if k.endswith("-Output")]:
        base = name.removesuffix("-Output")
        text = text.replace(f'"{name}"', f'"{base}"').replace(f"/{name}\"", f"/{base}\"")
        text = text.replace(f'"{base}-Input"', f'"{base}Input"').replace(f"/{base}-Input\"", f"/{base}Input\"")
    schema = json.loads(text)
    schema["title"] = "Multivers"
    schema["description"] = "Contractul Multivers. Generat din packages/contracts/multivers_contracts; nu edita de mână."
    (OUT / "schema.json").write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # tipurile TypeScript, cu json-schema-to-typescript. Fără titlurile câmpurilor,
    # altfel apare câte un tip separat pentru fiecare câmp.
    def strip_titles(node: object, inside_properties: bool = False) -> object:
        if isinstance(node, dict):
            return {
                k: strip_titles(v, k == "properties")
                for k, v in node.items()
                if not (k == "title" and not inside_properties and "type" in node and "properties" not in node and "enum" not in node)
            }
        if isinstance(node, list):
            return [strip_titles(v) for v in node]
        return node

    ts_input = strip_titles(json.loads(json.dumps(schema)))
    for name, d in ts_input["$defs"].items():
        d["title"] = name  # numele tipului TS = numele din contract
        for prop in d.get("properties", {}).values():
            prop.pop("title", None)
            if "$ref" in prop:  # un $ref cu alte chei ar crea un tip nou (ApprovalDecision1, 2…)
                for k in [k for k in prop if k != "$ref"]:
                    prop.pop(k)
            for alt in prop.get("anyOf", []):
                alt.pop("title", None)
    ts_input["type"] = "object"
    ts_input["properties"] = {name: {"$ref": f"#/$defs/{name}"} for name in schema["$defs"]}
    ts_input["additionalProperties"] = False
    tmp = OUT / ".schema-ts.json"
    tmp.write_text(json.dumps(ts_input, ensure_ascii=False), encoding="utf-8")
    try:
        ts = subprocess.run(
            ["npx", "-y", "json-schema-to-typescript@15.0.4", "-i", str(tmp), "--unreachableDefinitions", "--no-additionalProperties", "--bannerComment", ""],
            check=True, capture_output=True, text=True,
        ).stdout
    finally:
        tmp.unlink(missing_ok=True)

    enums = "\n".join(
        f"export const {e.__name__}Values = {json.dumps([v.value for v in e])} as const;" for e in contract_enums()
    )
    header = "/* Contractul Multivers. Generat din packages/contracts; nu edita de mână. */\n\n"
    (OUT / "types.ts").write_text(header + ts.rstrip() + "\n\n" + enums + "\n", encoding="utf-8")
    print(f"{len(models)} modele, {len(contract_enums())} enumerări → {OUT}")


if __name__ == "__main__":
    main()
