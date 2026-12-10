"""Lettore FITS minimo (solo numpy) per i file GBM: intestazioni e tabelle binarie.
Serve a provare il motore qui, dove astropy non c'e'. © 2026 Edoardo Battistel"""
import re
import numpy as np

_TIPI = {"L": ("i1", 1), "B": ("u1", 1), "I": (">i2", 2), "J": (">i4", 4), "K": (">i8", 8),
         "E": (">f4", 4), "D": (">f8", 8), "A": ("S1", 1)}


def _intestazione(b, pos):
    h = {}
    while True:
        blocco = b[pos:pos + 2880].decode("ascii", "replace")
        pos += 2880
        fine = False
        for i in range(0, 2880, 80):
            r = blocco[i:i + 80]
            k = r[:8].strip()
            if k == "END":
                fine = True
                break
            if r[8:10] == "= ":
                v = r[10:]
                if v.strip().startswith("'"):
                    m = re.match(r"\s*'((?:[^']|'')*)'", v)
                    h[k] = m.group(1).replace("''", "'").rstrip() if m else v.strip()
                else:
                    v = v.split("/")[0].strip()
                    try:
                        h[k] = int(v)
                    except ValueError:
                        try:
                            h[k] = float(v.replace("D", "E"))
                        except ValueError:
                            h[k] = v == "T" if v in ("T", "F") else v
        if fine:
            return h, pos


def leggi(percorso):
    """Lista di (intestazione, dati) per ogni HDU; dati = dict colonna -> array."""
    b = open(percorso, "rb").read()
    pos, out = 0, []
    while pos < len(b):
        h, pos = _intestazione(b, pos)
        naxis = h.get("NAXIS", 0)
        n = abs(h.get("BITPIX", 8)) // 8
        for i in range(1, naxis + 1):
            n *= h.get(f"NAXIS{i}", 0)
        n = n * h.get("GCOUNT", 1) + h.get("PCOUNT", 0) if naxis else 0
        dati = None
        if h.get("XTENSION") == "BINTABLE":
            campi = []
            for i in range(1, h["TFIELDS"] + 1):
                m = re.match(r"(\d*)([A-Z])", h[f"TFORM{i}"])
                rip = int(m.group(1) or 1)
                tipo, _ = _TIPI[m.group(2)]
                if m.group(2) == "A":
                    campi.append((h[f"TTYPE{i}"], f"S{rip}"))
                else:
                    campi.append((h[f"TTYPE{i}"], tipo, (rip,)) if rip > 1 else (h[f"TTYPE{i}"], tipo))
            righe = np.frombuffer(b, dtype=np.dtype(campi), count=h["NAXIS2"], offset=pos)
            dati = {}
            for i, c in enumerate(righe.dtype.names, 1):
                v = righe[c].astype(righe[c].dtype.newbyteorder("="))
                z, sc = h.get(f"TZERO{i}", 0), h.get(f"TSCAL{i}", 1)
                if v.dtype.kind in "iuf" and (z != 0 or sc != 1):
                    v = v.astype("f8") * sc + z if (v.dtype.kind == "f" or sc != 1 or z != int(z)) \
                        else v.astype("i8") + int(z)
                dati[c] = v
        out.append((h, dati))
        pos += -(-n // 2880) * 2880
    return out


def estensione(hdus, nome):
    for h, d in hdus:
        if h.get("EXTNAME") == nome:
            return h, d
    raise KeyError(nome)
