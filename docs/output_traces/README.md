# Console output traces

Raw, unedited output captured from the application on 2026-12-02 (Python 3.11.9,
Windows). These are the source files for the terminal screenshots in
`docs/screenshots/`.

| File | Command that produced it |
|---|---|
| `main_menu.txt` | `python main.py` (menu, then option `0` to exit) |
| `demo.txt` | `python main.py --demo` |
| `analytics.txt` | `python main.py --analyze` |
| `charts.txt` | `python main.py --charts` |
| `full_run.txt` | `python main.py --all` |
| `pytest.txt` | `python -m pytest -v` |

Regenerate the PNG screenshots with:

```bash
python scripts/make_screenshots.py
```
