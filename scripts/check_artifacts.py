from pathlib import Path
import json,zipfile
p=Path("models/rhythm")
for n in ("best_rhythm_cnn.keras","preprocessing.json","test_metrics.csv"):
 q=p/n
 print(n,"OK" if q.exists() else "MISSING",q.stat().st_size if q.exists() else "")
if (p/"preprocessing.json").exists():
 cfg=json.loads((p/"preprocessing.json").read_text());print("Dataset samples:",cfg["n_valid"],"features:",cfg["features"])
