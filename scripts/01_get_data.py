"""Download the raw experiment file and refuse to continue if its contents changed."""
import hashlib
import sys
import urllib.request
from pathlib import Path

URL = ("http://www.minethatdata.com/"
       "Kevin_Hillstrom_MineThatData_E-MailAnalytics_DataMiningChallenge_2008.03.20.csv")
SHA256 = "0e5893329d8b93cefecc571777672028290ab69865718020c78c7284f291aece"
DEST = Path(__file__).resolve().parents[1] / "data" / "raw" / "hillstrom.csv"

if not DEST.exists():
    DEST.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(URL, timeout=60) as response:
        DEST.write_bytes(response.read())

digest = hashlib.sha256(DEST.read_bytes()).hexdigest()
if digest != SHA256:
    sys.exit(f"Checksum mismatch for {DEST.name}: {digest}")
print(f"{DEST.name}: {DEST.stat().st_size:,} bytes, checksum OK")
