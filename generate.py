"""Generate the data files from installed Minecraft versions.

    python generate.py 26.3 26.4.1

Needs Java (as new as the game requires) and versions that the launcher has started at least once.
A patch release updates its main version: 26.4.1 writes 26.4_data.json. Also updates the attribute
and recipe files, version_list.json and index.json.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from datetime import date
from pathlib import Path

if sys.platform == "win32":
    MINECRAFT = Path(os.environ["APPDATA"]) / ".minecraft"
elif sys.platform == "darwin":
    MINECRAFT = Path.home() / "Library/Application Support/minecraft"
else:
    MINECRAFT = Path.home() / ".minecraft"
DATA = Path(__file__).parent / "data"

# our key -> game registry, from the data generator's registries.json
REGISTRIES = {
    "blocks": "block",
    "items": "item",
    "effects": "mob_effect",
    "sound_events": "sound_event",
    "entities": "entity_type",
    "game_events": "game_event",
    "attributes": "attribute",
}
# our key -> folder in the jar's built-in datapack
FOLDERS = {
    "biomes": "worldgen/biome",
    "enchantments": "enchantment",
    "damage_types": "damage_type",
    # Tags are listed without their #.
    "block_tags": "tags/block",
    "item_tags": "tags/item",
    "biome_tags": "tags/worldgen/biome",
}
ORDER = ["blocks", "items", "biomes", "enchantments", "effects", "damage_types", "sound_events",
         "entities", "game_events", "attributes", "block_tags", "item_tags", "biome_tags"]


def classpath(version: str) -> str:
    folder = MINECRAFT / "versions" / version
    info = json.loads((folder / f"{version}.json").read_text())
    libraries = [
        MINECRAFT / "libraries" / library["downloads"]["artifact"]["path"]
        for library in info["libraries"] if "artifact" in library.get("downloads", {})
    ]
    return os.pathsep.join(map(str, [folder / f"{version}.jar", *(p for p in libraries if p.exists())]))


def read_game(version: str) -> tuple[dict, dict, dict]:
    """Return the lists, the recipes and the pack formats."""
    jar = MINECRAFT / "versions" / version / f"{version}.jar"
    if not jar.exists():
        sys.exit(f"{jar} is missing. Start {version} once in the launcher.")

    with tempfile.TemporaryDirectory() as temp:
        subprocess.run(
            ["java", "-cp", classpath(version), "net.minecraft.data.Main", "--reports", "--output", temp],
            cwd=temp, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        registries = json.loads((Path(temp) / "reports/registries.json").read_text())

    data = {
        key: sorted(name.removeprefix("minecraft:") for name in registries[f"minecraft:{registry}"]["entries"])
        for key, registry in REGISTRIES.items()
    }
    with zipfile.ZipFile(jar) as files:
        for key, folder in FOLDERS.items():
            prefix = f"data/minecraft/{folder}/"
            data[key] = sorted(
                name[len(prefix):-5] for name in files.namelist()
                if name.startswith(prefix) and name.endswith(".json")
            )
        recipes = read_recipes(files)
        formats = json.loads(files.read("version.json"))["pack_version"]
    return {key: data[key] for key in ORDER}, recipes, formats


def read_recipes(files: zipfile.ZipFile) -> dict:
    """Every recipe as the game stores it, and the items in each item tag (without nested tags)."""
    def read(folder: str) -> dict:
        prefix = f"data/minecraft/{folder}/"
        return {
            name[len(prefix):-5]: json.loads(files.read(name)) for name in sorted(files.namelist())
            if name.startswith(prefix) and name.endswith(".json")
        }

    tags = {name: tag["values"] for name, tag in read("tags/item").items()}

    def items(name: str) -> set[str]:
        found = set()
        for value in tags[name]:
            found |= items(value.removeprefix("#minecraft:")) if value.startswith("#") else {value}
        return found

    return {
        "recipes": read("recipe"),
        "item_tags": {name: sorted(item.removeprefix("minecraft:") for item in items(name)) for name in tags},
    }


def write(path: Path, value, indent: int = 4) -> None:
    text = json.dumps(value, indent=indent)
    # Keep the tags in index.json on one line.
    text = re.sub(r'"tags": \[[^]]*\]', lambda m: re.sub(r"\s*\n\s*", " ", m[0]).replace("[ ", "[").replace(" ]", "]"), text)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def write_recipes(path: Path, recipes: dict) -> None:
    """One recipe or tag per line, because the file is large."""
    parts = [
        f'    {json.dumps(key)}: {{\n'
        + ",\n".join(f"        {json.dumps(name)}: {json.dumps(value)}" for name, value in entries.items())
        + "\n    }"
        for key, entries in recipes.items()
    ]
    path.write_text("{\n" + ",\n".join(parts) + "\n}\n", encoding="utf-8", newline="\n")


def update_version_list(main: str, version: str, formats: dict) -> None:
    path = DATA / "version_list.json"
    versions = json.loads(path.read_text(encoding="utf-8"))
    entry = versions["versions"].setdefault(main, {"aliases": [main]})
    if version not in entry["aliases"]:
        entry["aliases"].append(version)
    for kind in ("data", "resource"):
        entry[f"{kind}_format"] = float(f"{formats[f'{kind}_major']}.{formats[f'{kind}_minor']}")
    write(path, versions)


def update_index(main: str) -> None:
    path = DATA / "index.json"
    index = json.loads(path.read_text(encoding="utf-8"))
    entries = [
        {
            "id": f"{main}-data",
            "name": f"{main} Data",
            "description": f"Data for Minecraft {main}",
            "path": f"data/{main}_data.json",
            "category": "Reference",
            "tags": ["blocks", "items", "biomes"],
        },
        {
            "id": f"{main}-attributes",
            "name": f"{main} Attributes",
            "description": f"A list of every Attribute in Minecraft {main}",
            "path": f"data/{main}_attributes.json",
            "tags": ["attributes"],
        },
        {
            "id": f"{main}-recipes",
            "name": f"{main} Recipes",
            "description": f"Every recipe in Minecraft {main}, and the items in each item tag",
            "path": f"data/{main}_recipes.json",
            "tags": ["recipes"],
        },
    ]
    known = {file["id"]: file for file in index["files"]}
    for entry in entries:
        if entry["id"] not in known:
            known[entry["id"]] = entry
            index["files"].append(entry)
    for file_id in (f"{main}-data", f"{main}-attributes", f"{main}-recipes", "version-list"):
        if file_id in known:
            known[file_id]["updated"] = date.today().isoformat()
    write(path, index, indent=2)


def main() -> None:
    versions = sys.argv[1:]
    if not versions or any(not re.fullmatch(r"\d+\.\d+(\.\d+)?", version) for version in versions):
        sys.exit(__doc__)
    for version in versions:
        data, recipes, formats = read_game(version)
        main_version = ".".join(version.split(".")[:2])
        write(DATA / f"{main_version}_data.json", data)
        write(DATA / f"{main_version}_attributes.json", {"attributes": data["attributes"]})
        write_recipes(DATA / f"{main_version}_recipes.json", recipes)
        update_version_list(main_version, version, formats)
        update_index(main_version)
        print(f"{version} -> {main_version}: data format {formats['data_major']}.{formats['data_minor']}, "
              f"resource format {formats['resource_major']}.{formats['resource_minor']}")
        print("  " + ", ".join(f"{len(values)} {key}" for key, values in data.items())
              + f", {len(recipes['recipes'])} recipes")


if __name__ == "__main__":
    main()
