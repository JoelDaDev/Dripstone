# Dripstone

A static JSON data API serving Minecraft reference data, primarily used by [mDirt](https://github.com/JoelDaDev/mDirt). Hosted as a GitHub Pages site with a built-in terminal-style data browser.

## API

All data is served as static JSON files. Fetch them directly by path:

| File | Path | Description |
|------|------|-------------|
| Index | `data/index.json` | Manifest of all available data files |
| Version List | `data/version_list.json` | Supported Minecraft versions with format numbers |
| 26.1 Data | `data/26.1_data.json` | Blocks, items, and more for Minecraft 26.1 |
| 26.2 Data | `data/26.2_data.json` | Blocks, items, and more for Minecraft 26.2 |
| 26.3 Data | `data/26.3_data.json` | Blocks, items, and more for Minecraft 26.3 |
| 26.4 Data | `data/26.4_data.json` | Blocks, items, and more for Minecraft 26.4 |
| Attributes | `data/{version}_attributes.json` | Only the attributes of a version |
| Recipes | `data/{version}_recipes.json` | Every recipe as the game stores it, and the items in each item tag |

### Usage

Deep-linking to a specific file via the browser: append `#data/<file>.json` to the URL.

## Data Browser

The repo includes a terminal-style web UI (`index.html`) for browsing and inspecting the JSON files. It supports collapsible tree view, search/filter, and one-click copy of URLs or raw JSON.

## Updating the Data

All files in `data/` are generated from the game. Start the version once in the Minecraft launcher,
then run:

```bash
python generate.py 26.4.1
```

Needs Python 3.10+ and the Java version that the game requires. New versions are added to the
version list and the index automatically.
