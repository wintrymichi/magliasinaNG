"""A copy of a slice zip whose shapes are stored, not deflated (a test: is it the inflating that makes objects slow?).

The game reads a shape's file in the frame that makes the object. In the PC flight over Lugano (2026-12-23) that took about
1.8 ms + 5.1 ms per MB of the file; inflating alone is 2.5 ms per MB (measured in the cloud). Stored, a Lugano slice is
three times the size (1.9 GB -> 6.3 GB).

    python zip_store.py IN.zip OUT.zip
"""
import shutil
import sys
import zipfile

with zipfile.ZipFile(sys.argv[1]) as src, zipfile.ZipFile(sys.argv[2], "w", allowZip64=True) as dst:
    for i in src.infolist():
        o = zipfile.ZipInfo(i.filename, i.date_time)
        o.external_attr = i.external_attr
        o.compress_type = zipfile.ZIP_STORED if i.filename.endswith(".cdae") else zipfile.ZIP_DEFLATED
        o.file_size = i.file_size
        with src.open(i) as a, dst.open(o, "w") as b:
            shutil.copyfileobj(a, b, 1 << 20)
