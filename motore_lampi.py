#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
motore_lampi.py – calcoli di «Il cielo dei lampi gamma» 1.2 (senza finestra)
© 2026 Edoardo Battistel · licenza BSD-3

Dati:
  * Fermi GBM Burst Catalog (HEASARC, tabella fermigbrst; von Kienlin et al. 2020, ApJ 893, 46;
    Gruber et al. 2014, ApJS 211, 12) – letto dalla VOTable binaria senza astropy
  * file pubblici dei lampi GBM (CTIME/TTE) dall'archivio HEASARC (Meegan et al. 2009, ApJ 702, 791)
  * redshift dalla tabella dei lampi localizzati di J. Greiner (MPE)

Funzioni principali:
  carica_tutto(cartella, avvisa, rete)  -> Dati (catalogo, redshift, lampi famosi)
  due_famiglie(dati)                    -> miscela di due gaussiane in log10 T90
  isotropia(dati)                       -> dipolo e quadrupolo (equatoriali e galattici) contro il caso
  energie(dati)                         -> energia isotropa per i lampi con redshift
  suono_lampo(dati, chiave, cartella)   -> WAV + curva di luce per la pagina
  prepara_pagina(dati, ris, cartella)   -> dati_lampi.js + cielo.html + suoni
  salva_scheda(dati, ris, cartella)     -> scheda PDF/PNG e CSV (in inglese)
"""
import base64
import csv
import html as htmlmod
import json
import math
import re
import shutil
import struct
import time
import urllib.parse
import urllib.request
import wave
from pathlib import Path

import numpy as np

import fits_mini

VERSIONE = "1.2"
FIRMA = "© 2026 Edoardo Battistel"
DATI = Path.home() / "Scrivania" / "Astronomia" / "Lampi_gamma"
RISULTATI = DATI / "Risultati"
UA = "Astropy-LampiGamma/1.2 (programma personale)"
TAP = "https://heasarc.gsfc.nasa.gov/xamin/vo/tap/sync"
FTP = "https://heasarc.gsfc.nasa.gov/FTP/fermi/data/gbm"
GREINER = "https://www.mpe.mpg.de/~jcg/grbgen.html"
RIVELATORI = ["n0", "n1", "n2", "n3", "n4", "n5", "n6", "n7", "n8", "n9", "na", "nb", "b0", "b1"]
MJD_UNIX = 40587.0
MSUN_C2 = 1.7871e54          # erg
MPC_CM = 3.0857e24
GIORNI_AGGIORNA = 7          # catalogo piu' vecchio di cosi' -> si riscarica (se c'e' rete)

COLONNE = ["name", "ra", "dec", "lii", "bii", "error_radius", "trigger_time", "t90", "t90_error", "t90_start",
           "t50", "fluence", "fluence_error", "flux_64", "flux_1024", "bcat_detector_mask", "scat_detector_mask",
           "flnc_best_fitting_model", "flnc_band_epeak", "flnc_band_alpha", "flnc_band_beta",
           "flnc_comp_epeak", "flnc_comp_index", "flnc_plaw_index", "flnc_sbpl_brken"]

# lampi famosi: (nome GBM, nome, finestra in s dal trigger, durata del suono in s, testo)
FAMOSI = [
    ("bn221009553", "GRB 221009A", (-20.0, 620.0), 64.0,
     "Il «BOAT», il più luminoso mai visto (9 ottobre 2022). Così forte da accecare i rivelatori di Fermi: "
     "le cime piatte sono gli strumenti saturati, non il lampo."),
    ("bn130427324", "GRB 130427A", (-5.0, 70.0), 30.0,
     "Il lampo più luminoso fino al 2022 (27 aprile 2013), vicino per essere un lampo lungo. "
     "Anche qui il picco satura i rivelatori."),
    ("bn080916009", "GRB 080916C", (-5.0, 100.0), 26.0,
     "Uno dei più energetici in assoluto (16 settembre 2008): la sua luce è partita quando l'universo aveva "
     "poco più di un decimo dell'età di oggi."),
    ("bn090510016", "GRB 090510", (-0.6, 2.4), 12.0,
     "Un lampo corto: due stelle di neutroni che si fondono. In meno di un secondo; qui rallentato 4 volte. Il piccolo "
     "colpo iniziale è un precursore."),
    ("bn170817529", "GRB 170817A", (-2.0, 4.0), 18.0,
     "Il primo lampo visto insieme a un'onda gravitazionale (GW170817): due stelle di neutroni nella galassia "
     "NGC 4993. Debole perché lo vediamo di lato; arrivato 1,7 s dopo l'onda. Rallentato 3 volte."),
]

# lampi deboli: passo della curva di luce e lisciatura minima (s)
PASSO_LISCIA = {"bn170817529": (0.064, 0.25)}

FONTI = [
    "Fermi GBM Burst Catalog (HEASARC fermigbrst): von Kienlin et al. 2020, ApJ 893, 46; Gruber et al. 2014, ApJS 211, 12",
    "Fermi GBM instrument: Meegan et al. 2009, ApJ 702, 791 – data from HEASARC / Fermi Science Support Center",
    "GRB redshifts: J. Greiner, table of localized GRBs, www.mpe.mpg.de/~jcg/grbgen.html",
    "Cosmology: flat ΛCDM, H0 = 67.7 km/s/Mpc, Ωm = 0.31 (Planck 2018)",
]

# valori pubblicati per i confronti (energia isotropa 1 keV – 10 MeV nel sistema della sorgente, erg)
EISO_PUBBLICATE = {
    "GRB 221009A": (1.0e55, "Burns et al. 2023, ApJL 952, L31 (~1e55 erg)"),
    "GRB 130427A": (8.1e53, "Maselli et al. 2014, Science 343, 48"),
    "GRB 080916C": (8.8e54, "Abdo et al. 2009, Science 323, 1688 (10 keV–10 GeV)"),
    "GRB 090510": (1.1e53, "Ackermann et al. 2010, ApJ 716, 1178 (10 keV–30 GeV)"),
    "GRB 170817A": (5.35e46, "Goldstein et al. 2017, ApJL 848, L14"),
}


# ================================================================ rete
def _richiesta(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _scarica(url, dest, avvisa, timeout=180):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    avvisa(f"scarico {dest.name}…")
    dati = _richiesta(url, timeout)
    tmp = dest.with_name(dest.name + ".parziale")
    tmp.write_bytes(dati)
    tmp.replace(dest)
    return dest


# ================================================================ VOTable binaria (senza astropy)
_VOT_TIPI = {"double": (">d", 8), "float": (">f", 4), "int": (">i", 4), "short": (">h", 2), "long": (">q", 8),
             "unsignedByte": (">B", 1), "boolean": ("c", 1)}


def leggi_votable(percorso_o_byte, colonne=None):
    """VOTable con <BINARY> o <BINARY2> in base64 -> dict colonna -> lista. Testi come str, numeri come float."""
    b = percorso_o_byte if isinstance(percorso_o_byte, (bytes, bytearray)) else Path(percorso_o_byte).read_bytes()
    testo = b.decode("utf-8", "replace")
    if 'value="ERROR"' in testo[:3000]:
        m = re.search(r'<INFO[^>]*value="ERROR"[^>]*>(.*?)</INFO>', testo, re.S)
        raise ValueError("TAP: " + (m.group(1).strip() if m else "errore"))
    campi = []
    for m in re.finditer(r"<FIELD\b([^>]*)>", testo):
        a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        campi.append((a.get("name"), a.get("datatype"), a.get("arraysize")))
    m = re.search(r"<(BINARY2?)>\s*<STREAM[^>]*>(.*?)</STREAM>", testo, re.S)
    if not m:
        righe = re.findall(r"<TR>(.*?)</TR>", testo, re.S)        # TABLEDATA (riserva)
        out = {c[0]: [] for c in campi}
        for r in righe:
            celle = [htmlmod.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<TD[^>]*>(.*?)</TD>|<TD/>", r, re.S)]
            for (n, tipo, _), v in zip(campi, celle):
                out[n].append(v if tipo == "char" else _num(v))
        return {k: v for k, v in out.items() if colonne is None or k in colonne}
    binario2 = m.group(1) == "BINARY2"
    raw = base64.b64decode(re.sub(r"\s+", "", m.group(2)))
    voglio = set(colonne) if colonne else None
    out = {c[0]: [] for c in campi if voglio is None or c[0] in voglio}
    pos, n = 0, len(raw)
    nmask = (len(campi) + 7) // 8
    while pos < n:
        if binario2:
            pos += nmask       # i valori nulli dei double sono comunque NaN
        for nome, tipo, arr in campi:
            if tipo == "char" or tipo == "unicodeChar":
                larg = 2 if tipo == "unicodeChar" else 1
                if arr is None:
                    k = 1
                elif arr.endswith("*"):
                    k = struct.unpack_from(">i", raw, pos)[0]
                    pos += 4
                else:
                    k = int(arr.split("x")[0])
                v = raw[pos:pos + k * larg]
                pos += k * larg
                if nome in out:
                    out[nome].append(v.decode("utf-16-be" if larg == 2 else "latin-1").rstrip("\x00").strip())
            else:
                fmt, dim = _VOT_TIPI[tipo]
                k = 1
                if arr:
                    if arr.endswith("*"):
                        k = struct.unpack_from(">i", raw, pos)[0]
                        pos += 4
                    else:
                        k = int(arr.split("x")[0])
                vals = struct.unpack_from(">" + fmt[-1] * k, raw, pos) if k else ()
                pos += dim * k
                if nome in out:
                    out[nome].append(float(vals[0]) if k == 1 and fmt != "c" else vals)
    return out


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return math.nan


# ================================================================ dati
class Dati:
    def __init__(self):
        self.cartella = None
        self.cat = None          # dict colonna -> array numpy (numeri) o lista (testi)
        self.n = 0
        self.t_unix = None
        self.z = None            # redshift abbinati (NaN se mancano)
        self.z_nota = None       # testo originale di Greiner ("0.151", "4.35ph", ...)
        self.z_nome = None       # nome Greiner (es. 221009A)
        self.greiner = []        # lista di dict
        self.famosi = {}         # chiave GBM -> dict con file
        self.fonti_mancanti = []
        self.data_catalogo = None
        self.esposizione = None  # mappa dell'esposizione di Fermi GBM (dalla 1.2)

    def riassunto(self):
        r = [f"{self.n} lampi GBM"]
        if self.z is not None:
            r.append(f"{int(np.isfinite(self.z).sum())} con redshift")
        r.append(f"{len(self.famosi)} lampi famosi con curva di luce")
        return ", ".join(r)

    def indice(self, nome_gbm):
        """Indice nel catalogo da 'bn221009553' o 'GRB221009553'."""
        n = "GRB" + nome_gbm[2:] if nome_gbm.startswith("bn") else nome_gbm
        try:
            return self.cat["name"].index(n)
        except ValueError:
            return None


def catalogo_da_votable(p):
    raw = leggi_votable(p, COLONNE)
    cat = {}
    for k in COLONNE:
        v = raw.get(k)
        if v is None:
            cat[k] = [""] * len(raw["name"]) if k.endswith(("mask", "model")) else np.full(len(raw["name"]), np.nan)
        elif v and isinstance(v[0], str):
            cat[k] = list(v)
        else:
            cat[k] = np.array(v, float)
    return cat


def catalogo_da_csv(p):
    with open(p, newline="", encoding="utf-8") as f:
        righe = list(csv.DictReader(f))
    cat = {}
    for k in COLONNE:
        if k in ("name", "bcat_detector_mask", "scat_detector_mask", "flnc_best_fitting_model"):
            cat[k] = [r.get(k, "").strip() for r in righe]
        else:
            cat[k] = np.array([_num(r.get(k)) for r in righe], float)
    return cat


def scarica_catalogo(cartella, avvisa):
    q = "SELECT " + ", ".join(COLONNE) + " FROM fermigbrst"
    url = TAP + "?" + urllib.parse.urlencode({"REQUEST": "doQuery", "LANG": "ADQL", "QUERY": q, "MAXREC": "100000"})
    avvisa("scarico il catalogo Fermi GBM da HEASARC…")
    dati = _richiesta(url, timeout=300)
    cat = leggi_votable(dati, COLONNE)          # prova a leggerlo prima di sostituire quello vecchio
    if len(cat.get("name", [])) < 1000:
        raise ValueError(f"catalogo troppo corto: {len(cat.get('name', []))} righe")
    dest = Path(cartella) / "catalogo" / "fermigbrst.xml"
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".parziale")
    tmp.write_bytes(dati)
    tmp.replace(dest)
    return dest


def leggi_greiner(testo):
    """Tabella di Greiner -> lista di dict (nome, data AAMMGG, ra, dec, z, nota, corto)."""
    out = []
    for r in re.findall(r'<TR VALIGN="TOP">(.*?)(?=<TR VALIGN|</TABLE)', testo, re.S):
        tds = [htmlmod.unescape(re.sub(r"<[^>]+>", "", x)).replace("\xa0", " ").strip()
               for x in re.findall(r"<TD[^>]*>(.*?)</TD>", r, re.S)]
        if len(tds) < 3 or not re.match(r"\d{6}", tds[0]):
            continue
        nome = tds[0].replace(" ", "")
        zt = tds[-1].replace(" ", "")
        m = re.match(r"^(\d+(?:\.\d+)?)([a-z]*)$", zt)
        if not m:
            continue
        pos = re.sub(r"\s+", "", tds[1])
        mp = re.match(r"(\d+)h(\d+)m([\d.]+)s([+-−])(\d+)°(\d+(?:\.\d+)?)?'?", pos)
        if not mp:
            continue
        ra = 15 * (int(mp.group(1)) + int(mp.group(2)) / 60 + float(mp.group(3)) / 3600)
        dec = (int(mp.group(5)) + float(mp.group(6) or 0) / 60) * (-1 if mp.group(4) in "-−" else 1)
        out.append(dict(nome=nome, data=nome[:6], ra=ra, dec=dec, z=float(m.group(1)), nota=zt,
                        fotometrico="p" in m.group(2), corto="S" in nome[6:]))
    return out


def abbina_redshift(d):
    n = d.n
    d.z = np.full(n, np.nan)
    d.z_nota = [""] * n
    d.z_nome = [""] * n
    if not d.greiner:
        return 0
    per_data = {}
    for g in d.greiner:
        per_data.setdefault(g["data"], []).append(g)
    v = vettore(d.cat["ra"], d.cat["dec"])
    k = 0
    for i, nome in enumerate(d.cat["name"]):
        cand = per_data.get(nome[3:9], [])
        if not cand:
            continue
        err = d.cat["error_radius"][i]
        err = err if np.isfinite(err) else 5.0
        lim = 3 * math.hypot(err, 3.7) + 1.0          # 3 sigma con l'errore sistematico di GBM (3,7 gradi)
        best, bd = None, 1e9
        for g in cand:
            dd = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(v[i], vettore(g["ra"], g["dec"])))))))
            if dd < bd:
                best, bd = g, dd
        if best is not None and bd <= lim:
            d.z[i], d.z_nota[i], d.z_nome[i] = best["z"], best["nota"], best["nome"]
            k += 1
    # secondo passaggio: Greiner a volte ha solo la prima posizione grossolana (GRB 170817A: 20 gradi da NGC 4993).
    # Un lampo di Greiner rimasto solo va al lampo GBM piu' vicino dello stesso giorno, entro 25 gradi, se e' libero.
    usati = set(d.z_nome)
    nomi = d.cat["name"]
    for g in d.greiner:
        if g["nome"] in usati:
            continue
        idx = [i for i, nome in enumerate(nomi) if nome[3:9] == g["data"] and not np.isfinite(d.z[i])]
        if not idx:
            continue
        vg = vettore(g["ra"], g["dec"])
        dist = [math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(v[i], vg)))))) for i in idx]
        j = int(np.argmin(dist))
        if dist[j] <= 25.0:
            i = idx[j]
            d.z[i], d.z_nota[i], d.z_nome[i] = g["z"], g["nota"], g["nome"]
            k += 1
    return k


def carica_tutto(cartella=None, avvisa=print, rete=True, aggiorna=False):
    c = Path(cartella or DATI)
    d = Dati()
    d.cartella = c
    # ---------- catalogo
    xml_nuovo = c / "catalogo" / "fermigbrst.xml"
    xml_prova = c / "catalogo" / "fermigbrst_completo.xml"
    csv_prova = c / "catalogo" / "fermigbrst.csv"
    esistente = next((p for p in (xml_nuovo, xml_prova, csv_prova) if p.exists()), None)
    vecchio = esistente is None or (time.time() - esistente.stat().st_mtime) > GIORNI_AGGIORNA * 86400
    if rete and (aggiorna or vecchio):
        try:
            esistente = scarica_catalogo(c, avvisa)
        except Exception as e:  # noqa: BLE001
            avvisa(f"catalogo non aggiornato ({type(e).__name__}: {str(e)[:120]}): uso quello che c'è")
    if esistente is None:
        d.fonti_mancanti.append("catalogo GBM")
        raise FileNotFoundError(f"manca il catalogo GBM in {c / 'catalogo'} (lancia la prova di rete o collegati)")
    avvisa(f"leggo il catalogo ({esistente.name})…")
    cat = catalogo_da_csv(esistente) if esistente.suffix == ".csv" else catalogo_da_votable(esistente)
    ordine = np.argsort(cat["trigger_time"])
    for k in cat:
        cat[k] = cat[k][ordine] if isinstance(cat[k], np.ndarray) else [cat[k][i] for i in ordine]
    d.cat = cat
    d.n = len(cat["name"])
    d.t_unix = (cat["trigger_time"] - MJD_UNIX) * 86400.0
    d.data_catalogo = time.strftime("%Y-%m-%d", time.gmtime(np.nanmax(d.t_unix)))
    avvisa(f"catalogo: {d.n} lampi dal {time.strftime('%d/%m/%Y', time.gmtime(np.nanmin(d.t_unix)))} "
           f"al {time.strftime('%d/%m/%Y', time.gmtime(np.nanmax(d.t_unix)))}")
    # ---------- redshift (Greiner)
    gp = c / "redshift" / "greiner_grbgen.html"
    if rete and (aggiorna or not gp.exists() or time.time() - gp.stat().st_mtime > 30 * 86400):
        try:
            _scarica(GREINER, gp, avvisa, timeout=90)
        except Exception as e:  # noqa: BLE001
            avvisa(f"tabella di Greiner non scaricata ({type(e).__name__})")
    if not gp.exists():
        alt = Path(__file__).resolve().parent / "greiner_grbgen.html"
        gp = alt if alt.exists() else gp
    if gp.exists():
        d.greiner = leggi_greiner(gp.read_text("latin-1"))
        k = abbina_redshift(d)
        avvisa(f"redshift: {len(d.greiner)} nella tabella di Greiner, {k} abbinati a lampi GBM")
    else:
        d.fonti_mancanti.append("redshift (Greiner)")
        abbina_redshift(d)
    # ---------- lampi famosi
    for chiave, nome, finestra, durata, testo in FAMOSI:
        try:
            f = file_famoso(d, chiave, avvisa, rete)
        except Exception as e:  # noqa: BLE001
            avvisa(f"{nome}: file non scaricati ({type(e).__name__}: {str(e)[:100]})")
            f = None
        if f:
            d.famosi[chiave] = dict(nome=nome, finestra=finestra, durata=durata, testo=testo, **f)
        else:
            d.fonti_mancanti.append(nome)
    # ---------- esposizione di Fermi (dalla 1.2)
    try:
        d.esposizione = carica_esposizione(c, avvisa, rete=rete)
    except Exception as e:  # noqa: BLE001
        avvisa(f"esposizione non calcolata ({type(e).__name__}: {str(e)[:100]})")
    if d.esposizione is None:
        d.fonti_mancanti.append("esposizione di Fermi")
    else:
        avvisa(f"esposizione di Fermi: {len(d.esposizione['giorni'])} giorni campione, GBM acceso il "
               f"{100 * d.esposizione['acceso']:.1f} % del tempo")
    return d


def _rivelatori(d, chiave):
    i = d.indice(chiave)
    mk = ""
    if i is not None:
        mk = d.cat["bcat_detector_mask"][i] or ""
        if not mk or set(mk) <= {"0"}:
            mk = d.cat["scat_detector_mask"][i] or ""
    riv = [RIVELATORI[k] for k, ch in enumerate(mk[:14]) if ch == "1"]
    return [r for r in riv if r.startswith("n")] or ["n0", "n1", "n2"]


def file_famoso(d, chiave, avvisa=print, rete=True):
    """File di un lampo famoso nella cartella; se mancano e c'e' rete, li scarica come la prova di rete 0.2."""
    cart = d.cartella / "lampi" / chiave
    nai = _rivelatori(d, chiave)
    tte = sorted(cart.glob("glg_tte_n*_" + chiave + "_v*.fit"))
    ctime = sorted(cart.glob("glg_ctime_n*_" + chiave + "_v*.pha"))
    if not (tte or ctime) and rete:
        anno = "20" + chiave[2:4]
        url = f"{FTP}/bursts/{anno}/{chiave}/current/"
        elenco = _richiesta(url, 60).decode("utf-8", "replace")
        nomi = set(re.findall(r'href="(glg_[^"]+)"', elenco))
        for r in nai[:3]:
            cand = sorted(x for x in nomi if x.startswith(f"glg_ctime_{r}_{chiave}_v") and x.endswith(".pha"))
            if cand:
                _scarica(url + cand[-1], cart / cand[-1], avvisa)
        if chiave != "bn221009553":           # il TTE del BOAT pesa 50 MB per rivelatore: basta il CTIME
            for r in nai[:2]:
                cand = sorted(x for x in nomi if x.startswith(f"glg_tte_{r}_{chiave}_v") and x.endswith(".fit"))
                if cand:
                    _scarica(url + cand[-1], cart / cand[-1], avvisa)
        tte = sorted(cart.glob("glg_tte_n*_" + chiave + "_v*.fit"))
        ctime = sorted(cart.glob("glg_ctime_n*_" + chiave + "_v*.pha"))
    if not (tte or ctime):
        return None
    return dict(tte=[str(p) for p in tte], ctime=[str(p) for p in ctime])


# ================================================================ geometria
def vettore(ra, dec):
    ra, dec = np.radians(ra), np.radians(dec)
    return np.stack([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)], axis=-1)


RG = np.array([[-0.0548755604, -0.8734370902, -0.4838350155],
               [0.4941094279, -0.4448296300, 0.7469822445],
               [-0.8676661490, -0.1980763734, 0.4559837762]])


def eq_gal(ra, dec):
    g = vettore(ra, dec) @ RG.T
    return np.degrees(np.arctan2(g[..., 1], g[..., 0])) % 360, np.degrees(np.arcsin(np.clip(g[..., 2], -1, 1)))


# ================================================================ le due famiglie (T90)
def due_famiglie(d, iterazioni=500):
    """Miscela di due gaussiane in log10 T90 (massima verosimiglianza, EM)."""
    t = d.cat["t90"]
    x = np.log10(t[np.isfinite(t) & (t > 0)])
    w, mu, sg = np.array([0.2, 0.8]), np.array([-0.3, 1.4]), np.array([0.4, 0.5])
    for _ in range(iterazioni):
        p = w / (sg * math.sqrt(2 * math.pi)) * np.exp(-0.5 * ((x[:, None] - mu) / sg) ** 2)
        r = p / p.sum(1, keepdims=True)
        nk = r.sum(0)
        w_n = nk / len(x)
        mu_n = (r * x[:, None]).sum(0) / nk
        sg_n = np.sqrt((r * (x[:, None] - mu_n) ** 2).sum(0) / nk)
        fermo = np.max(np.abs(mu_n - mu)) < 1e-8
        w, mu, sg = w_n, mu_n, sg_n
        if fermo:
            break
    lnL2 = float(np.log(p.sum(1)).sum())
    m1, s1 = x.mean(), x.std()
    lnL1 = float((-0.5 * ((x - m1) / s1) ** 2 - math.log(s1 * math.sqrt(2 * math.pi))).sum())
    # errori dei centri: sigma / sqrt(N_k)
    err_mu = sg / np.sqrt(nk)
    # dove le due famiglie si equivalgono
    xs = np.linspace(mu[0], mu[1], 2001)
    pa = w[0] / sg[0] * np.exp(-0.5 * ((xs - mu[0]) / sg[0]) ** 2)
    pb = w[1] / sg[1] * np.exp(-0.5 * ((xs - mu[1]) / sg[1]) ** 2)
    confine = 10 ** xs[np.argmin(np.abs(pa - pb))]
    return dict(N=len(x), w=w.tolist(), mu=mu.tolist(), sigma=sg.tolist(), err_mu=err_mu.tolist(),
                centri_s=(10 ** mu).tolist(), confine_s=float(confine), dBIC=float(2 * (lnL2 - lnL1) - 3 * math.log(len(x))),
                corti_2s=int((x < math.log10(2)).sum()), x=x)


# ================================================================ isotropia
def _cieli_casuali(n, rng, esposizione=None):
    """n direzioni casuali: uniformi, oppure distribuite secondo la mappa di esposizione (griglia di 2 gradi)."""
    if esposizione is None:
        z = rng.uniform(-1, 1, n)
        phi = rng.uniform(0, 2 * math.pi, n)
    else:
        m = esposizione["mappa"]
        dec_c, ra_c = esposizione["dec"], esposizione["ra"]
        area = np.cos(np.radians(dec_c))[:, None] * np.ones_like(m)
        p = (m * area).ravel()
        k = rng.choice(p.size, size=n, p=p / p.sum())
        i, j = np.unravel_index(k, m.shape)
        z0 = np.sin(np.radians(dec_c[i] - 1)); z1 = np.sin(np.radians(dec_c[i] + 1))
        z = rng.uniform(np.minimum(z0, z1), np.maximum(z0, z1))
        phi = np.radians(ra_c[j] + rng.uniform(-1, 1, n))
    s = np.sqrt(1 - z * z)
    return np.stack([s * np.cos(phi), s * np.sin(phi), z], 1)


def _statistiche(v):
    g = v @ RG.T
    return dict(dipolo=float(np.linalg.norm(v.mean(0))),
                cos_gc=float(g[:, 0].mean()),                          # verso il centro della Galassia
                sin2b=float((g[:, 2] ** 2).mean() - 1 / 3),             # concentrazione sul piano (negativo) o ai poli
                sin2dec=float((v[:, 2] ** 2).mean() - 1 / 3))           # poli celesti contro equatore (effetto dell'esposizione)


def isotropia(d, prove=2000, seme=7, esposizione="auto"):
    """Dipolo |<n>| e quadrupoli (<sin²b> − 1/3, <sin²δ> − 1/3, <cos θ> dal centro galattico) contro cieli simulati
    con lo stesso numero di lampi. Dalla 1.2 i cieli simulati seguono l'ESPOSIZIONE VERA di Fermi GBM (Terra che copre
    il cielo + spegnimenti nell'Anomalia del Sud Atlantico, da giorni campione della posizione del satellite) se c'è;
    si calcola anche il confronto con un cielo uniforme."""
    if esposizione == "auto":
        esposizione = getattr(d, "esposizione", None)
    ra, de = d.cat["ra"], d.cat["dec"]
    ok = np.isfinite(ra) & np.isfinite(de)
    v = vettore(ra[ok], de[ok])
    n = len(v)
    stat = _statistiche(v)
    out = dict(N=n, prove=prove, con_esposizione=esposizione is not None)
    for nome, esp in (("uniforme", None), ("esposizione", esposizione)):
        if nome == "esposizione" and esp is None:
            continue
        rng = np.random.default_rng(seme)
        sim = {k: [] for k in stat}
        for _ in range(prove):
            st = _statistiche(_cieli_casuali(n, rng, esp))
            for k in stat:
                sim[k].append(st[k])
        ris = {}
        for k, val in stat.items():
            a = np.array(sim[k])
            attesa, dev = float(a.mean()), float(a.std())
            sig = (val - attesa) / dev if dev > 0 else 0.0
            p = float((a >= val).mean()) if k == "dipolo" else float((np.abs(a - attesa) >= abs(val - attesa)).mean())
            ris[k] = dict(valore=val, atteso=attesa, dev=dev, sigma=float(sig), p=p)
        out[nome] = ris
    # l'esposizione diventa il confronto principale solo con abbastanza giorni campione (con pochi giorni la mappa
    # conserva la forma dell'orbita di quei giorni e simula un dipolo che non c'è)
    giorni = len(esposizione.get("giorni", [])) if esposizione is not None else 0
    out["esposizione_affidabile"] = esposizione is not None and (giorni >= GIORNI_MINIMI or "giorni" not in esposizione)
    base = out["esposizione"] if out["esposizione_affidabile"] else out["uniforme"]
    for k in stat:                       # chiavi di primo livello come nella 1.0/1.1 (confronto principale)
        out[k] = dict(base[k])
    m = v.mean(0)
    out["dipolo"]["ra"] = float(math.degrees(math.atan2(m[1], m[0])) % 360)
    out["dipolo"]["dec"] = float(math.degrees(math.asin(m[2] / max(np.linalg.norm(m), 1e-12))))
    return out


# ================================================================ esposizione di Fermi GBM
GIORNI_MINIMI = 8                        # giorni campione per usare l'esposizione nel confronto principale
R_TERRA = 6378.137e3                     # m (l'atmosfera assorbe fino a ~100 km: GBM usa ~67 gradi di raggio)
ESP_DEC = np.arange(-89.0, 90.0, 2.0)
ESP_RA = np.arange(1.0, 360.0, 2.0)


def giorni_campione(anno0=2008, anno1=None):
    """Due giorni all'anno (15 gennaio e 15 luglio) dal 15/07/2008 all'anno del catalogo."""
    anno1 = anno1 or time.gmtime().tm_year
    out = []
    for a in range(anno0, anno1 + 1):
        for m in (1, 7):
            if (a, m) < (2008, 7):
                continue
            t = time.mktime((a, m, 15, 12, 0, 0, 0, 0, 0)) - time.timezone
            if t < time.time() - 5 * 86400:
                out.append(f"{a:04d}-{m:02d}-15")
    return out


def esposizione_giorno(percorso, passo=30):
    """Mappa di esposizione di un giorno (frazione del tempo in cui ogni punto del cielo è visibile e GBM è acceso)."""
    _, d = fits_mini.estensione(fits_mini.leggi(percorso), "GLAST POS HIST")
    idx = np.arange(0, len(d["SCLK_UTC"]), passo)
    pos = np.stack([d["POS_X"][idx], d["POS_Y"][idx], d["POS_Z"][idx]], 1).astype(float)
    r = np.linalg.norm(pos, axis=1)
    acceso = (d["FLAGS"][idx].astype(int) & 2) == 0                   # bit 1 = Anomalia del Sud Atlantico
    terra = -pos / r[:, None]
    coseno_bordo = np.cos(np.arcsin(np.clip((R_TERRA + 100e3) / r, 0, 1)))   # bordo della Terra + 100 km di atmosfera
    RA, DE = np.meshgrid(np.radians(ESP_RA), np.radians(ESP_DEC))
    cielo = np.stack([np.cos(DE) * np.cos(RA), np.cos(DE) * np.sin(RA), np.sin(DE)], -1).reshape(-1, 3)
    visibile = np.zeros(len(cielo))
    for k in range(0, len(idx), 500):                                  # a blocchi (memoria)
        c = cielo @ terra[k:k + 500].T
        visibile += ((c < coseno_bordo[k:k + 500][None, :]) & acceso[k:k + 500][None, :]).sum(1)
    return (visibile / len(idx)).reshape(len(ESP_DEC), len(ESP_RA)), float(acceso.mean())


def carica_esposizione(cartella, avvisa=print, rete=True, massimo=None):
    """Esposizione media di tutta la missione dai giorni campione. Ogni giorno: scarica il poshist (9 MB), lo riduce
    a una mappa salvata in esposizione/mappa_AAMMGG.npz e cancella il file grande. Senza rete usa le mappe già fatte
    (e i poshist che ci sono, anche quello della prova di rete)."""
    c = Path(cartella)
    cart = c / "esposizione"
    cart.mkdir(parents=True, exist_ok=True)
    # poshist già presenti (prova di rete): si trasformano in mappe
    for p in sorted((c / "poshist").glob("glg_poshist_all_*.fit")) + sorted(cart.glob("glg_poshist_all_*.fit")):
        aammgg = p.name.split("_")[3]
        dest = cart / f"mappa_{aammgg}.npz"
        if not dest.exists():
            try:
                m, f = esposizione_giorno(p)
                np.savez_compressed(dest, mappa=m.astype(np.float32), acceso=f)
            except Exception as e:  # noqa: BLE001
                avvisa(f"poshist {p.name} non letto ({type(e).__name__})")
    if rete:
        giorni = giorni_campione()
        mancanti = [g for g in giorni if not (cart / f"mappa_{g[2:4]}{g[5:7]}{g[8:10]}.npz").exists()]
        if massimo is not None:
            mancanti = mancanti[:massimo]
        for k, g in enumerate(mancanti):
            a, m, gg = g.split("-")
            url = f"{FTP}/daily/{a}/{m}/{gg}/current/"
            try:
                elenco = _richiesta(url, 60).decode("utf-8", "replace")
                nomi = sorted(set(re.findall(r'href="(glg_poshist_all_[^"]+\.fit)"', elenco)))
                if not nomi:
                    avvisa(f"esposizione {g}: nessun poshist")
                    continue
                avvisa(f"esposizione: giorno {k + 1} di {len(mancanti)} ({g})…")
                p = _scarica(url + nomi[-1], cart / nomi[-1], lambda *_: None, timeout=240)
                mm, f = esposizione_giorno(p)
                np.savez_compressed(cart / f"mappa_{a[2:]}{m}{gg}.npz", mappa=mm.astype(np.float32), acceso=f)
                p.unlink()
            except Exception as e:  # noqa: BLE001
                avvisa(f"esposizione {g}: non scaricata ({type(e).__name__}: {str(e)[:80]})")
    mappe = sorted(cart.glob("mappa_*.npz"))
    if not mappe:
        return None
    tot = None
    acceso = []
    for p in mappe:
        with np.load(p) as z:
            tot = z["mappa"].astype(float) if tot is None else tot + z["mappa"]
            acceso.append(float(z["acceso"]))
    media = tot / len(mappe)
    return dict(mappa=media, dec=ESP_DEC, ra=ESP_RA, giorni=[p.stem[6:] for p in mappe], acceso=float(np.mean(acceso)))


# ================================================================ energia
def distanza_luminosita(z, H0=67.7, Om=0.31):
    """Distanza di luminosità in cm (ΛCDM piatto)."""
    zz = np.linspace(0, z, 2001)
    E = np.sqrt(Om * (1 + zz) ** 3 + (1 - Om))
    dc = 299792.458 / H0 * np.trapezoid(1 / E, zz)             # Mpc
    return (1 + z) * dc * MPC_CM


def _spettro(i, d):
    """Funzione N(E) (forma, senza ampiezza) del miglior modello del catalogo per il lampo i."""
    c = d.cat
    mod = (c["flnc_best_fitting_model"][i] or "").replace("flnc_", "")
    def val(k, predef):
        x = c[k][i]
        return float(x) if np.isfinite(x) else predef
    if mod == "band" and np.isfinite(c["flnc_band_epeak"][i]):
        a, bb, ep = val("flnc_band_alpha", -1.0), val("flnc_band_beta", -2.3), val("flnc_band_epeak", 300)
    elif np.isfinite(c["flnc_comp_epeak"][i]):
        a, bb, ep = val("flnc_comp_index", -1.0), None, val("flnc_comp_epeak", 300)
    else:
        a, bb, ep = -1.0, -2.3, 300.0           # forma tipica (nessun picco misurato)
    a = min(a, -0.05) if a > -2 else -1.0
    if bb is None:
        return lambda E: E ** a * np.exp(-(2 + a) * E / ep)
    e0 = ep / (2 + a)
    eb = (a - bb) * e0
    def band(E):
        return np.where(E < eb, E ** a * np.exp(-E / e0), eb ** (a - bb) * math.exp(bb - a) * E ** bb)
    return band


def k_correzione(i, d, z):
    """Fluenza 10–1000 keV osservata -> 1–10^4 keV nel sistema della sorgente."""
    N = _spettro(i, d)
    def integ(e1, e2):
        E = np.logspace(math.log10(e1), math.log10(e2), 4000)
        return np.trapezoid(E * N(E), E)
    return float(integ(1 / (1 + z), 1e4 / (1 + z)) / integ(10, 1000))


def energie(d):
    """Energia isotropa (erg) per i lampi con redshift."""
    out = []
    for i in np.where(np.isfinite(d.z) & (d.z > 0))[0]:
        S = d.cat["fluence"][i]
        if not np.isfinite(S) or S <= 0:
            continue
        z = float(d.z[i])
        dl = distanza_luminosita(z)
        k = k_correzione(i, d, z)
        e = 4 * math.pi * dl ** 2 * S * k / (1 + z)
        out.append(dict(i=int(i), nome=d.cat["name"][i], greiner=d.z_nome[i], z=z, nota=d.z_nota[i],
                        t90=float(d.cat["t90"][i]), fluenza=float(S), k=k, Eiso=e, msun=e / MSUN_C2,
                        dl_gly=dl / 9.4607e26, lookback_gyr=tempo_luce(z)))
    return out


def tempo_luce(z, H0=67.7, Om=0.31):
    """Tempo che la luce ha viaggiato (miliardi di anni)."""
    zz = np.linspace(0, z, 2001)
    E = np.sqrt(Om * (1 + zz) ** 3 + (1 - Om))
    th = 977.8 / H0                                            # 1/H0 in Gyr
    return float(th * np.trapezoid(1 / ((1 + zz) * E), zz))


# ================================================================ curve di luce e suono
BANDE = [(8, 20), (20, 40), (40, 70), (70, 120), (120, 200), (200, 350), (350, 600), (600, 1000)]   # keV


def curva_di_luce(d, chiave, passo=None, con_prima=False):
    """Curva di luce del lampo famoso: (t, conteggi/s per banda di energia [nt x 8], fondo [8]).
    Usa il TTE (fotoni uno per uno) se c'e', se no il CTIME (64 ms)."""
    info = d.famosi[chiave]
    t0, t1 = info["finestra"]
    if passo is None:
        passo = max(0.016, (t1 - t0) / 2400)
    if info.get("tte"):
        bordi = np.arange(t0 - 60, t1 + passo, passo)
        tot = None
        for p in info["tte"]:
            hd = fits_mini.leggi(p)
            trig = hd[0][0]["TRIGTIME"]
            _, eb = fits_mini.estensione(hd, "EBOUNDS")
            _, ev = fits_mini.estensione(hd, "EVENTS")
            emed = np.sqrt(eb["E_MIN"] * eb["E_MAX"])[ev["PHA"].astype(int).clip(0, len(eb["E_MIN"]) - 1)]
            banda = np.digitize(emed, [b[0] for b in BANDE[1:]])
            t = ev["TIME"] - trig
            ok = (emed >= BANDE[0][0]) & (emed < BANDE[-1][1])
            h = np.stack([np.histogram(t[ok & (banda == k)], bordi)[0] for k in range(len(BANDE))], 1) / passo
            tot = h if tot is None else tot + h
        tc = bordi[:-1] + passo / 2
        fonte = f"TTE ({len(info['tte'])} rivelatori)"
    else:
        tot, tc = None, None
        for p in info["ctime"]:
            hd = fits_mini.leggi(p)
            trig = hd[0][0]["TRIGTIME"]
            _, eb = fits_mini.estensione(hd, "EBOUNDS")
            _, sp = fits_mini.estensione(hd, "SPECTRUM")
            t = sp["TIME"] - trig
            ok = (sp["EXPOSURE"] > 0) & (t > -990)
            tt = t[ok]
            r = sp["COUNTS"][ok] / sp["EXPOSURE"][ok, None]
            # gli 8 canali CTIME vanno gia' bene come bande; si riportano sulla griglia comune
            griglia = np.arange(t0 - 60, t1 + passo, passo)
            ri = np.stack([np.interp(griglia, tt, r[:, k]) for k in range(r.shape[1])], 1)
            tot = ri if tot is None else tot + ri
            tc = griglia
        fonte = f"CTIME ({len(info['ctime'])} rivelatori)"
    prima = (tc < t0 - 5) & (tc > t0 - 60)
    fondo = np.median(tot[prima], 0) if prima.sum() > 10 else np.percentile(tot, 10, axis=0)
    dentro = (tc >= t0) & (tc <= t1)
    if con_prima:
        return dict(t=tc, conti=tot, fondo=fondo, passo=passo, fonte=fonte, prima=prima, dentro=dentro)
    return dict(t=tc[dentro], conti=tot[dentro], fondo=fondo, passo=passo, fonte=fonte)


def suono_lampo(d, chiave, cartella, frequenza=44100):
    """Trasforma la curva di luce in suono: ogni banda di energia è una nota (basse energie = note basse),
    il volume segue i fotoni in più rispetto al fondo; un leggero fruscio segue il totale.
    Salva <chiave>.wav e restituisce la curva (ridotta) per la pagina."""
    info = d.famosi[chiave]
    passo, liscia = PASSO_LISCIA.get(chiave, (None, 0.0))
    cl = curva_di_luce(d, chiave, passo=passo, con_prima=True)
    t, c, f0 = cl["t"], cl["conti"], cl["fondo"]
    netto = c - f0
    # lisciatura: circa 1/150 della finestra (sopra il rumore di Poisson dei lampi deboli)
    k = max(1, int(round(cl["dentro"].sum() / 150)), int(round(liscia / cl["passo"])))
    if k > 1:
        ker = np.hanning(2 * k + 1)
        ker /= ker.sum()
        netto = np.stack([np.convolve(netto[:, j], ker, mode="same") for j in range(netto.shape[1])], 1)
    # soglia di silenzio per banda: 2,5 volte lo scarto del fondo PRIMA del lampo (lisciato allo stesso modo)
    prima = cl["prima"]
    sigma = netto[prima].std(0) if prima.sum() > 20 else np.percentile(np.abs(netto), 50, axis=0)
    netto = np.clip(netto - 2.5 * sigma, 0, None)
    dentro = cl["dentro"]
    t, netto = t[dentro], netto[dentro]
    scala = np.percentile(netto.sum(1), 99.7) or 1.0
    durata = info["durata"]
    n = int(durata * frequenza)
    ts = np.linspace(t[0], t[-1], n)
    note = [110.0 * 2 ** (s / 12) for s in (0, 7, 12, 16, 19, 24, 28, 31)]     # accordo largo (La)
    audio = np.zeros(n)
    rng = np.random.default_rng(3)
    fase_t = np.arange(n) / frequenza
    for j in range(netto.shape[1]):
        amp = np.interp(ts, t, netto[:, j] / scala)
        amp = np.clip(amp, 0, 1.5) ** 0.7
        audio += amp * (np.sin(2 * math.pi * note[j] * fase_t) + 0.25 * np.sin(4 * math.pi * note[j] * fase_t)) / 8
    tot = np.clip(np.interp(ts, t, netto.sum(1) / scala), 0, 1.5)
    rumore = rng.normal(0, 1, n)
    rumore = np.convolve(rumore, np.ones(6) / 6, mode="same")
    audio += 0.18 * tot ** 1.2 * rumore
    # attacco e coda dolci
    bordo = int(0.05 * frequenza)
    audio[:bordo] *= np.linspace(0, 1, bordo)
    audio[-bordo:] *= np.linspace(1, 0, bordo)
    audio += 0.004 * rng.normal(0, 1, n)          # un filo di fruscio di fondo: il silenzio dello spazio
    audio /= max(1e-9, np.abs(audio).max()) / 0.85
    # stereo: le note alte un po' a destra
    sx = audio
    dx = audio
    cartella = Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    p = cartella / f"{chiave}.wav"
    pcm = (np.stack([sx, dx], 1) * 32767).astype("<i2")
    with wave.open(str(p), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(frequenza)
        w.writeframes(pcm.tobytes())
    # curva ridotta a ~600 punti per la pagina: totale netto e «colore» (frazione di alte energie)
    m = 600
    idx = np.linspace(0, len(t) - 1, m).astype(int)
    tot_c = netto.sum(1)
    duro = netto[:, 4:].sum(1) / np.maximum(tot_c, 1e-9)
    return dict(chiave=chiave, nome=info["nome"], testo=info["testo"], wav=p.name, durata=durata,
                t=[round(float(x), 3) for x in t[idx]], y=[round(float(x), 4) for x in (tot_c[idx] / scala)],
                duro=[round(float(np.clip(x, 0, 1)), 3) for x in duro[idx]], fonte=cl["fonte"],
                lento=round((t[-1] - t[0]) / durata, 3))


# ================================================================ tutto insieme
def calcola_tutto(d, avvisa=print):
    t0 = time.time()
    ris = {}
    avvisa("due famiglie: durate T90…")
    ris["famiglie"] = due_famiglie(d)
    avvisa("isotropia: dipolo e quadrupolo…")
    ris["isotropia"] = isotropia(d)
    avvisa("energia dei lampi con redshift…")
    ris["energie"] = energie(d)
    avvisa(f"calcoli finiti in {time.time() - t0:.1f} s")
    return ris


def potenza(x, cifre=2):
    """7.6e54 -> «7,6·10⁵⁴» (testi italiani)."""
    if not x or not np.isfinite(x):
        return "?"
    e = int(math.floor(math.log10(abs(x))))
    m = x / 10 ** e
    sup = str(e).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
    return f"{m:.{cifre - 1}f}".replace(".", ",") + "·10" + sup


def _virgole(testo):
    """Numeri decimali con la virgola (solo testi italiani)."""
    return re.sub(r"(?<![\w.])(\d+)\.(\d+)(?![\w.])", r"\1,\2", testo)


def testo_risultati(d, ris, lingua="it"):
    f, iso, en = ris["famiglie"], ris["isotropia"], ris["energie"]
    it = lingua == "it"
    r = []
    c1, c2 = f["centri_s"]
    if it:
        r.append(f"{d.n} lampi registrati da Fermi GBM dal 2008 al {d.data_catalogo}; {f['corti_2s']} corti "
                 f"(sotto 2 s, {100 * f['corti_2s'] / f['N']:.1f} %).")
        r.append(f"Due famiglie nelle durate: corti attorno a {c1:.2f} s ({100 * f['w'][0]:.0f} %), lunghi attorno a "
                 f"{c2:.0f} s ({100 * f['w'][1]:.0f} %); si equivalgono a {f['confine_s']:.1f} s. Due famiglie "
                 f"spiegano i dati molto meglio di una (ΔBIC = {f['dBIC']:.0f}).")
        dp = iso["dipolo"]
        r.append(f"Da dove arrivano: dipolo {dp['valore']:.3f} (il caso con {iso['N']} lampi dà {dp['atteso']:.3f} ± "
                 f"{dp['dev']:.3f}); verso il centro della Galassia {iso['cos_gc']['valore']:+.3f} ({iso['cos_gc']['sigma']:+.1f} σ); "
                 f"concentrazione sul piano della Via Lattea {iso['sin2b']['valore']:+.3f} ({iso['sin2b']['sigma']:+.1f} σ). "
                 f"Nessuna direzione preferita: i lampi vengono da lontanissimo, non dalla nostra Galassia.")
        if iso.get("con_esposizione") and d.esposizione is not None:
            e = d.esposizione
            u, x = iso["uniforme"]["sin2dec"], iso["esposizione"]["sin2dec"]
            prov = "" if iso.get("esposizione_affidabile") else " – PROVVISORIA, troppo pochi giorni: il confronto principale qui sopra usa un cielo uniforme"
            r.append(f"Esposizione vera di Fermi{prov} ({len(e['giorni'])} giorni campione: la Terra copre un disco di ~67 gradi "
                     f"e nell'Anomalia del Sud Atlantico GBM si spegne; acceso il {100 * e['acceso']:.1f} % del tempo): "
                     f"i poli celesti sono un po' più esposti dell'equatore. Eccesso di lampi verso i poli misurato "
                     f"{x['valore']:+.4f} ({u['sigma']:+.1f} σ rispetto a un cielo uniforme), atteso dall'esposizione "
                     f"{x['atteso']:+.4f} ± {x['dev']:.4f} ({x['sigma']:+.1f} σ).")
        if en:
            m = max(en, key=lambda e: e["Eiso"])
            r.append(f"{len(en)} lampi con redshift e fluenza: il più energetico è {m['greiner']} (z = {m['z']:g}) con "
                     f"{potenza(m['Eiso'])} erg = {m['msun']:.2g} masse solari trasformate in energia.")
    else:
        r.append(f"{d.n} GRBs detected by Fermi GBM from 2008 to {d.data_catalogo}; {f['corti_2s']} short "
                 f"(T90 < 2 s, {100 * f['corti_2s'] / f['N']:.1f} %).")
        r.append(f"Two-component log-normal fit of T90: short peak at {c1:.2f} s ({100 * f['w'][0]:.0f} %), long peak at "
                 f"{c2:.0f} s ({100 * f['w'][1]:.0f} %); equal-probability boundary {f['confine_s']:.1f} s; "
                 f"ΔBIC (2 vs 1 component) = {f['dBIC']:.0f}.")
        dp = iso["dipolo"]
        r.append(f"Isotropy: dipole |<n>| = {dp['valore']:.3f} (isotropic expectation {dp['atteso']:.3f} ± {dp['dev']:.3f}); "
                 f"<cos θ_GC> = {iso['cos_gc']['valore']:+.3f} ({iso['cos_gc']['sigma']:+.1f} σ); <sin² b> − 1/3 = "
                 f"{iso['sin2b']['valore']:+.3f} ({iso['sin2b']['sigma']:+.1f} σ)" +
                 (" (random skies drawn from the Fermi GBM exposure map)." if iso.get("esposizione_affidabile") else
                  ". Uniform exposure assumed."))
        if iso.get("con_esposizione") and d.esposizione is not None:
            e = d.esposizione
            u, x = iso["uniforme"]["sin2dec"], iso["esposizione"]["sin2dec"]
            prov = "" if iso.get("esposizione_affidabile") else " (PRELIMINARY: too few days; the main comparison above assumes an isotropic sky)"
            r.append(f"Fermi GBM exposure{prov} from {len(e['giorni'])} sample days of spacecraft position (Earth occultation "
                     f"with a 100 km atmosphere, SAA off-time; live fraction {100 * e['acceso']:.1f} %): "
                     f"<sin² δ> − 1/3 = {x['valore']:+.4f} ({u['sigma']:+.1f} σ vs isotropic), expected from exposure "
                     f"{x['atteso']:+.4f} ± {x['dev']:.4f} ({x['sigma']:+.1f} σ).")
        if en:
            m = max(en, key=lambda e: e["Eiso"])
            r.append(f"{len(en)} bursts with redshift: highest E_iso {m['greiner']} (z = {m['z']:g}), {m['Eiso']:.2g} erg "
                     f"= {m['msun']:.2g} M☉c² (1 keV–10 MeV rest frame, k-corrected from the catalog spectral fit).")
    for e in en:
        nome = next((x[1] for x in FAMOSI if "GRB" + x[0][2:] == e["nome"]), None)
        if nome and nome in EISO_PUBBLICATE:
            pub, rif = EISO_PUBBLICATE[nome]
            if it:
                r.append(f"{nome}: z = {e['z']:g}, energia {potenza(e['Eiso'])} erg (pubblicata {potenza(pub)}; {rif}).")
            else:
                r.append(f"{nome}: z = {e['z']:g}, E_iso = {e['Eiso']:.2g} erg (published {pub:.2g}; {rif}).")
    if it:
        r.append("Nota: per GRB 221009A il catalogo sottostima la fluenza perché i rivelatori erano saturati.")
        return "\n".join(_virgole(x) for x in r)
    else:
        r.append("Note: the catalog fluence of GRB 221009A is underestimated (instrumental saturation).")
    return "\n".join(r)


# ================================================================ video «anni di lampi gamma in 2 minuti» (1.2)
VIDEO_W, VIDEO_H, VIDEO_FPS = 1280, 720, 30
VIDEO_SECONDI, VIDEO_CODA = 120.0, 12.0            # durata totale e secondi finali col cielo completo
_FAMOSI_BREVI = {
    "bn221009553": "il più luminoso mai visto: il «BOAT»",
    "bn130427324": "il più luminoso fino al 2022",
    "bn080916009": "uno dei più energetici: luce partita 12 miliardi di anni fa",
    "bn090510016": "due stelle di neutroni che si fondono",
    "bn170817529": "visto insieme a un'onda gravitazionale",
}


def _carattere_pil(dim, grassetto=False):
    from PIL import ImageFont
    import matplotlib
    nome = "DejaVuSans-Bold.ttf" if grassetto else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / nome), dim)
    except OSError:
        return ImageFont.load_default()


def _mollweide_inversa(x, y):
    """x in [-2√2, 2√2], y in [-√2, √2] -> (ra, dec) in gradi, NaN fuori dall'ellisse (est a sinistra)."""
    r2 = math.sqrt(2)
    dentro = (x / (2 * r2)) ** 2 + (y / r2) ** 2 <= 1
    th = np.arcsin(np.clip(y / r2, -1, 1))
    dec = np.degrees(np.arcsin(np.clip((2 * th + np.sin(2 * th)) / math.pi, -1, 1)))
    lon = math.pi * x / (2 * r2 * np.cos(th) + 1e-12)
    ra = np.degrees(-lon) % 360
    return np.where(dentro, ra, np.nan), np.where(dentro, dec, np.nan)


def _mollweide_diretta(ra, dec):
    lam = -np.radians((np.asarray(ra, float) + 180) % 360 - 180)
    phi = np.radians(np.asarray(dec, float))
    th = phi.copy()
    for _ in range(12):
        f = 2 * th + np.sin(2 * th) - math.pi * np.sin(phi)
        th = th - f / (2 + 2 * np.cos(2 * th) + 1e-12)
    return 2 * math.sqrt(2) / math.pi * lam * np.cos(th), math.sqrt(2) * np.sin(th)


def _sfondo_cielo(w, h, cx, cy, ax, ay):
    """Ellisse di Mollweide con la Via Lattea come una nebbia chiara e la griglia (array RGB uint8)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    X = (xx - cx) / ax * 2 * math.sqrt(2)
    Y = -(yy - cy) / ay * math.sqrt(2)
    ra, dec = _mollweide_inversa(X, Y)
    dentro = np.isfinite(ra)
    img = np.zeros((h, w, 3), float)
    img[:] = (2, 4, 12)
    v = vettore(np.nan_to_num(ra), np.nan_to_num(dec)) @ RG.T
    b = np.degrees(np.arcsin(np.clip(v[..., 2], -1, 1)))
    l = np.degrees(np.arctan2(v[..., 1], v[..., 0])) % 360
    dl = np.minimum(l, 360 - l)
    via = np.exp(-np.abs(b) / 6) * (0.45 + 0.55 * np.exp(-dl / 70)) + 0.5 * np.exp(-(b / 3) ** 2 - (dl / 25) ** 2)
    rng = np.random.default_rng(3)
    via *= 0.85 + 0.3 * rng.random(via.shape) ** 3
    base = np.stack([8 + 4 * Y * 0, 12 + 0 * Y, 34 + 0 * Y], -1)
    cielo = base + via[..., None] * np.array([70, 74, 92])
    img[dentro] = cielo[dentro]
    # griglia: meridiani ogni 30°, paralleli ogni 30°
    g = dentro & ((np.abs(((ra + 15) % 30) - 15) < 0.35) | (np.abs(((dec + 15) % 30) - 15) < 0.35))
    img[g] = img[g] * 0.6 + np.array([60, 72, 100]) * 0.4
    # bordo
    r = (X / (2 * math.sqrt(2))) ** 2 + (Y / math.sqrt(2)) ** 2
    bordo = (r > 0.985) & (r < 1.0)
    img[bordo] = (90, 105, 140)
    # stelline di sfondo fuori dall'ellisse
    n = 500
    px, py = rng.integers(0, w, n), rng.integers(0, h, n)
    fuori = ~dentro[py, px]
    img[py[fuori], px[fuori]] = rng.integers(60, 160, (fuori.sum(), 1))
    return np.clip(img, 0, 255).astype(np.uint8)


def _audio_video(eventi, durata, f_s=44100):
    """Un rintocco per lampo su una scala pentatonica: corti acuti e brevi (campanella), lunghi gravi e lenti;
    volume dalla fluenza; i lampi famosi suonano un accordo lungo."""
    n = int(durata * f_s)
    out = np.zeros(n)
    rng = np.random.default_rng(5)
    penta = [0, 3, 5, 7, 10]
    for t, corto, forza, famoso in eventi:
        k0 = int(t * f_s)
        if k0 >= n:
            continue
        if famoso:
            f0, tau, lung, a = 220.0, 2.0, 6.0, 0.55
        elif corto:
            f0 = 1760 * 2 ** ((penta[rng.integers(0, 5)] + 12 * rng.integers(0, 2)) / 12)
            tau, lung, a = 0.07, 0.35, 0.03 + 0.09 * forza
        else:
            f0 = 220 * 2 ** ((penta[rng.integers(0, 5)] + 12 * rng.integers(0, 2)) / 12)
            tau, lung, a = 0.3, 1.2, 0.02 + 0.08 * forza
        m = min(n - k0, int(lung * f_s))
        tt = np.arange(m) / f_s
        env = np.exp(-tt / tau) * np.minimum(1, tt / 0.004)
        onda = np.sin(2 * math.pi * f0 * tt) + 0.3 * np.sin(2 * math.pi * 2.0 * f0 * tt) * np.exp(-tt / (tau / 2))
        if famoso:
            onda = sum(np.sin(2 * math.pi * f0 * r * tt) * g for r, g in ((1, 1), (1.5, 0.7), (2, 0.5), (3, 0.25)))
        out[k0:k0 + m] += a * env * onda
    tt = np.arange(n) / f_s
    pad = sum(np.sin(2 * math.pi * f * tt + 0.3 * np.sin(2 * math.pi * 0.05 * tt * (i + 1))) for i, f in enumerate((55, 82.4, 110, 164.8)))
    pad *= 0.03 * (0.6 + 0.4 * np.sin(2 * math.pi * tt / 23) ** 2)
    sfuma = np.clip(np.minimum(tt / 3, (durata - tt) / 4), 0, 1)
    out = (out + pad) * sfuma
    rms = np.sqrt(np.mean(out ** 2)) + 1e-12
    out *= 0.12 / rms                                   # circa -18 dB efficaci
    out = np.tanh(out * 1.2) / 1.2
    return (np.clip(out, -0.98, 0.98) * 32767).astype(np.int16), f_s


def crea_video(d, ris, uscita, avvisa=print, ambiente=None, secondi=None, fps=None, w=None, h=None):
    """Crea «N anni di lampi gamma in 2 minuti» (MP4 H.264 + AAC) con ffmpeg. Restituisce il percorso."""
    import subprocess
    import shutil
    import tempfile
    import wave
    from PIL import Image, ImageDraw
    w, h = w or VIDEO_W, h or VIDEO_H
    fps = fps or VIDEO_FPS
    durata = secondi or VIDEO_SECONDI
    coda = min(VIDEO_CODA, durata * 0.1)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("manca ffmpeg (sudo apt install ffmpeg)")
    uscita = Path(uscita)
    uscita.parent.mkdir(parents=True, exist_ok=True)
    c = d.cat
    t = np.asarray(d.t_unix, float)
    ordine = np.argsort(t)
    t0, t1 = t[ordine[0]], t[ordine[-1]]
    anni = (t1 - t0) / 86400 / 365.25
    t_vid = (t - t0) / (t1 - t0) * (durata - coda - 1.0) + 0.5        # secondo del video in cui appare ogni lampo
    corti = c["t90"] < 2
    fl = np.nan_to_num(np.log10(np.clip(c["fluence"], 1e-9, None)), nan=-7)
    forza = np.clip((fl + 7.3) / 4.3, 0, 1)
    famosi = {d.indice(k): k for k, *_ in FAMOSI if d.indice(k) is not None}
    # geometria
    cx, cy = w / 2, h * 0.55
    ax, ay = w * 0.46, w * 0.23
    if 2 * ay > h * 0.8:
        ay = h * 0.4
        ax = ay * 2
    X, Y = _mollweide_diretta(c["ra"], c["dec"])
    px = cx + X / (2 * math.sqrt(2)) * ax
    py = cy - Y / math.sqrt(2) * ay
    avvisa("video: preparo lo sfondo del cielo…")
    sfondo = Image.fromarray(_sfondo_cielo(w, h, cx, cy, ax, ay)).convert("RGBA")
    scala = w / 1280
    F_T, F_G, F_P, F_N = (_carattere_pil(int(sz * scala), b) for sz, b in ((30, True), (46, True), (18, False), (22, True)))
    titolo = f"{anni:.0f} anni di lampi gamma in " + (f"{durata / 60:.0f} minuti" if durata >= 90 else f"{durata:.0f} secondi")
    # audio
    avvisa("video: compongo il suono…")
    eventi = [(t_vid[i], bool(corti[i]), float(forza[i]), i in famosi) for i in ordine]
    pcm, f_s = _audio_video(eventi, durata)
    tmp = Path(tempfile.mkdtemp(prefix="lampi_video_"))
    wav = tmp / "suono.wav"
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(f_s)
        f.writeframes(pcm.tobytes())
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
           "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-shortest", str(uscita)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, env=ambiente)
    fermi = Image.new("RGBA", (w, h), (0, 0, 0, 0))           # i lampi già «posati»
    df = ImageDraw.Draw(fermi)
    posati = 0
    n_fot = int(durata * fps)
    BAGLIORE = 1.2                                          # secondi del bagliore di ogni lampo
    didascalia = None
    seq = ordine
    try:
        for k in range(n_fot):
            ts = k / fps
            # posa i lampi il cui bagliore è finito
            while posati < len(seq) and t_vid[seq[posati]] + BAGLIORE <= ts:
                i = seq[posati]
                r = (1.3 + 2.6 * forza[i]) * scala
                col = (56, 189, 248, 200) if corti[i] else (251, 146, 60, 170)
                df.ellipse([px[i] - r, py[i] - r, px[i] + r, py[i] + r], fill=col)
                posati += 1
            img = Image.alpha_composite(sfondo, fermi)
            sopra = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ds = ImageDraw.Draw(sopra)
            j = posati
            n_visti = int(np.searchsorted(t_vid[seq], ts, side="right"))
            while j < n_visti:
                i = seq[j]
                a = (ts - t_vid[i]) / BAGLIORE
                if 0 <= a <= 1:
                    R = (4 + 26 * forza[i] + (30 if i in famosi else 0)) * scala * (0.3 + 0.7 * a ** 0.5)
                    lum = int(255 * (1 - a) ** 1.5)
                    base = (125, 211, 252) if corti[i] else (253, 186, 116)
                    for q, f in ((1.0, 0.25), (0.55, 0.55), (0.22, 1.0)):
                        ds.ellipse([px[i] - R * q, py[i] - R * q, px[i] + R * q, py[i] + R * q], fill=base + (int(lum * f),))
                    ds.ellipse([px[i] - R, py[i] - R, px[i] + R, py[i] + R], outline=(255, 255, 255, lum // 2), width=max(1, int(2 * scala)))
                    if i in famosi and a < 0.05:
                        didascalia = (i, ts)
                j += 1
            img = Image.alpha_composite(img, sopra)
            dr = ImageDraw.Draw(img)
            # testi
            frac = min(1, max(0, (ts - 0.5) / (durata - coda - 1.0)))
            t_ora = t0 + frac * (t1 - t0)
            data = time.strftime("%Y-%m", time.gmtime(t_ora))
            mesi = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre",
                    "ottobre", "novembre", "dicembre"]
            data_t = f"{mesi[int(data[5:]) - 1]} {data[:4]}"
            dr.text((30 * scala, 22 * scala), titolo, font=F_T, fill=(241, 245, 249))
            dr.text((30 * scala, 62 * scala), "Fermi GBM · ogni punto è un lampo: azzurro corto, arancione lungo",
                    font=F_P, fill=(148, 163, 184))
            dr.text((w - 30 * scala, 18 * scala), data_t, font=F_G, fill=(253, 230, 138), anchor="ra")
            dr.text((w - 30 * scala, 74 * scala), f"{n_visti} lampi", font=F_N, fill=(226, 232, 240), anchor="ra")
            # barra del tempo
            by = h - 18 * scala
            dr.rectangle([30 * scala, by, w - 30 * scala, by + 4 * scala], fill=(51, 65, 85))
            dr.rectangle([30 * scala, by, 30 * scala + frac * (w - 60 * scala), by + 4 * scala], fill=(251, 146, 60))
            if didascalia and ts - didascalia[1] < 3.5:
                i = didascalia[0]
                nome = next(x[1] for x in FAMOSI if x[0] == famosi[i])
                testo = f"{nome}: {_FAMOSI_BREVI.get(famosi[i], '')}"
                al = int(255 * min(1, (3.5 - (ts - didascalia[1])) / 0.6))
                xx = min(max(px[i] + 22 * scala, 20 * scala), w - 20 * scala - dr.textlength(testo, font=F_P))
                yy = min(py[i] + 14 * scala, h - 60 * scala)
                dr.text((xx, yy), testo, font=F_P, fill=(253, 230, 138, al), stroke_width=2, stroke_fill=(2, 4, 12))
            if ts > durata - coda + 0.5:
                al = int(255 * min(1, (ts - (durata - coda + 0.5)) / 1.5))
                riquadro = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                dq = ImageDraw.Draw(riquadro)
                giorni = (t1 - t0) / 86400 / len(seq)
                righe = [f"{len(seq)} lampi in {anni:.0f} anni: quasi uno ogni {giorni * 24:.0f} ore",
                         "da ogni direzione del cielo, non dalla nostra Galassia",
                         f"il più lontano: luce partita {tempo_luce(np.nanmax(d.z)):.1f} miliardi di anni fa".replace(".", ",")]
                yy = h * 0.5 - 70 * scala
                dq.rounded_rectangle([w * 0.18, yy - 24 * scala, w * 0.82, yy + 130 * scala], 14 * scala, fill=(2, 6, 23, int(al * 0.78)))
                for q, rr in enumerate(righe):
                    dq.text((w / 2, yy + q * 38 * scala), rr, font=F_N if q == 0 else F_P, fill=(241, 245, 249, al), anchor="ma")
                img = Image.alpha_composite(img, riquadro)
            proc.stdin.write(img.convert("RGB").tobytes())
            if k % (fps * 10) == 0:
                avvisa(f"video: {100 * k / n_fot:.0f} %")
        proc.stdin.close()
        err = proc.stderr.read().decode(errors="replace")
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg: " + err[-400:])
    except BrokenPipeError:
        err = proc.stderr.read().decode(errors="replace")
        proc.wait()
        raise RuntimeError("ffmpeg si è fermato: " + err[-400:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    avvisa(f"video pronto: {uscita.name}")
    return uscita


# ================================================================ poster in inglese (1.2)
FAMOSI_EN = {
    "bn221009553": "The BOAT – brightest of all time (9 Oct 2022). It saturated Fermi's detectors.",
    "bn130427324": "Brightest before 2022 (27 Apr 2013); a nearby long burst.",
    "bn080916009": "Among the most energetic ever (16 Sep 2008); its light left when the Universe was 1.4 billion years old.",
    "bn090510016": "A short burst: two neutron stars merging, all over in under a second.",
    "bn170817529": "First burst seen with a gravitational wave (GW170817): a neutron-star merger in NGC 4993.",
}


def crea_poster(d, ris, cartella, avvisa=print):
    """Poster A2 in inglese (PDF vettoriale + PNG a 150 dpi). Restituisce [pdf, png]."""
    import matplotlib
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    cartella = Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    c = d.cat
    f, en = ris["famiglie"], ris["energie"]
    t = np.asarray(d.t_unix, float)
    anni = (np.nanmax(t) - np.nanmin(t)) / 86400 / 365.25
    BG, TX, GR = "#030712", "#f1f5f9", "#94a3b8"
    stile = {"font.size": 13, "text.color": TX, "axes.labelcolor": TX, "xtick.color": GR, "ytick.color": GR,
             "axes.edgecolor": "#334155", "axes.facecolor": BG, "figure.facecolor": BG, "legend.facecolor": "#0f172a",
             "legend.edgecolor": "#334155", "legend.labelcolor": TX, "axes.titlecolor": TX}
    avvisa("poster: disegno…")
    with matplotlib.rc_context(stile):
        fig = Figure(figsize=(16.54, 23.39))                    # A2 verticale
        FigureCanvasAgg(fig)
        fig.text(0.05, 0.965, "THE GAMMA-RAY BURST SKY", fontsize=58, weight="bold", color=TX, va="top")
        fig.text(0.05, 0.925, f"{anni:.0f} years of the most powerful explosions in the Universe, seen by NASA's Fermi Gamma-ray Burst Monitor",
                 fontsize=19, color=GR, va="top")
        # cielo
        ax = fig.add_axes([0.04, 0.60, 0.92, 0.31], projection="mollweide")
        ax.set_facecolor("#0b1224")
        ax.grid(True, color="#334155", lw=0.6)
        ax.set_xticklabels([])
        ax.set_yticklabels([])
        _piano_galattico(ax, color="#e2e8f0", lw=1.4, alpha=0.6)
        fl = np.nan_to_num(np.log10(np.clip(c["fluence"], 1e-9, None)), nan=-7)
        s = 2 + 3.2 * np.clip(fl + 7, 0, 6) ** 1.7
        corti = c["t90"] < 2
        for m, col, mn, al in ((~corti, "#fb923c", 0, 0.55), (corti, "#38bdf8", 7, 0.9)):
            ax.scatter(_mollweide_x(c["ra"][m]), np.radians(c["dec"][m]), s=np.maximum(s[m], mn), c=col, alpha=al, edgecolor="none")
        for chiave, nome, *_ in FAMOSI:
            i = d.indice(chiave)
            if i is not None:
                ax.scatter(_mollweide_x(c["ra"][i]), np.radians(c["dec"][i]), s=260, facecolor="none", edgecolor="#fde68a", lw=1.6)
                ax.text(_mollweide_x(c["ra"][i]), math.radians(c["dec"][i]) + 0.09, nome, color="#fde68a", fontsize=13,
                        ha="center", weight="bold")
        fig.text(0.5, 0.592, f"Every dot is one burst ({d.n} in all) – size shows how much energy reached us. "
                 "Blue: short bursts. Orange: long bursts. Grey line: the plane of our Milky Way.",
                 ha="center", fontsize=14, color=GR)
        # numeri grandi
        giorni = (np.nanmax(t) - np.nanmin(t)) / 86400 / d.n
        zmax = np.nanmax(d.z)
        m = max(en, key=lambda e: e["Eiso"]) if en else None
        numeri = [(f"{d.n:,}", "bursts detected"), (f"1 every {giorni * 24:.0f} h", "on average"),
                  (f"{tempo_luce(zmax):.1f} billion yr", f"light travel time of the farthest (z = {zmax:.2f})")]
        if m:
            numeri.append((f"{m['msun']:.1f} Suns", f"turned into energy by GRB {m['greiner']} (if isotropic)"))
        for q, (gr, pic) in enumerate(numeri):
            x = 0.05 + q * 0.235
            fig.text(x, 0.555, gr, fontsize=34, weight="bold", color="#fde68a", va="top")
            fig.text(x, 0.527, pic, fontsize=13, color=GR, va="top", wrap=True)
        # durate ed energia
        sf = fig.add_axes([0.07, 0.30, 0.40, 0.18])
        x = f["x"]
        bordi = np.arange(-2.25, 3.26, 0.1)
        sf.hist(x, bordi, color="#475569", alpha=0.8)
        xs = np.linspace(-2.3, 3.3, 600)
        for k, (col, nome) in enumerate((("#38bdf8", "short"), ("#fb923c", "long"))):
            y = f["N"] * 0.1 * f["w"][k] / (f["sigma"][k] * math.sqrt(2 * math.pi)) * np.exp(-0.5 * ((xs - f["mu"][k]) / f["sigma"][k]) ** 2)
            sf.plot(xs, y, color=col, lw=2.5, label=f"{nome}: around {f['centri_s'][k]:.2g} s ({100 * f['w'][k]:.0f} %)")
        sf.set_xticks(range(-2, 4))
        sf.set_xticklabels(["0.01", "0.1", "1", "10", "100", "1000"])
        sf.set_xlabel("duration (seconds)")
        sf.set_ylabel("number of bursts")
        sf.legend(loc="upper left", fontsize=12)
        sf.set_title("TWO KINDS OF BURST", loc="left", fontsize=20, weight="bold", pad=12)
        fig.text(0.07, 0.255, "Short bursts (blue) come from two neutron stars merging.\nLong bursts (orange) from a giant "
                 "star collapsing into a black hole.", fontsize=13, color=GR, va="top")
        se = fig.add_axes([0.56, 0.30, 0.38, 0.18])
        if en:
            z = np.array([e["z"] for e in en])
            E = np.array([e["msun"] for e in en])
            cc = np.array([e["t90"] < 2 for e in en])
            se.scatter(z[~cc], E[~cc], s=30, c="#fb923c", alpha=0.85, edgecolor="none")
            se.scatter(z[cc], E[cc], s=40, c="#38bdf8", alpha=0.9, edgecolor="none")
            for e in en:
                nome = next((x[1] for x in FAMOSI if "GRB" + x[0][2:] == e["nome"]), None)
                if nome:
                    se.annotate(nome, (e["z"], e["msun"]), xytext=(-8, 8) if "090510" in nome else (7, 4), textcoords="offset points",
                                fontsize=11, color="#fde68a", ha="right" if "090510" in nome else "left")
                    se.plot(e["z"], e["msun"], "o", mfc="none", mec="#fde68a", ms=10)
            se.set_xscale("log")
            se.set_yscale("log")
        se.set_xlabel("redshift (farther →)")
        se.set_ylabel("energy (Suns turned into light)")
        se.set_title("HOW MUCH ENERGY", loc="left", fontsize=20, weight="bold", pad=12)
        fig.text(0.56, 0.255, f"{len(en)} bursts with a measured distance. A few seconds of a burst outshine\n"
                 "everything the Sun will emit in its 10-billion-year life.", fontsize=13, color=GR, va="top")
        # lampi famosi
        fig.text(0.05, 0.205, "FAMOUS BURSTS", fontsize=20, weight="bold", color=TX)
        for q, (chiave, nome, *_r) in enumerate(FAMOSI):
            y = 0.188 - q * 0.025
            fig.text(0.05, y, nome, fontsize=15, weight="bold", color="#fde68a", va="top")
            fig.text(0.19, y, FAMOSI_EN.get(chiave, ""), fontsize=13, color=TX, va="top")
        iso = ris["isotropia"]
        fig.text(0.05, 0.045, f"They come from every direction: no excess towards the Milky Way "
                 f"({iso['sin2b']['sigma']:+.1f} σ) – they are far beyond our Galaxy, in other galaxies across the Universe.",
                 fontsize=13, color=GR)
        fig.text(0.05, 0.022, "Data: Fermi GBM Burst Catalog (NASA HEASARC) · redshifts: J. Greiner, MPE Garching · "
                 "cosmology ΛCDM, H₀ = 67.7, Ωm = 0.31", fontsize=11, color="#64748b")
        fig.text(0.95, 0.022, f"Il cielo dei lampi gamma {VERSIONE} · {FIRMA}", fontsize=11, color="#64748b", ha="right")
        pdf = cartella / "gamma_ray_burst_poster_A2.pdf"
        png = cartella / "gamma_ray_burst_poster_A2.png"
        fig.savefig(pdf)
        fig.savefig(png, dpi=150)
    avvisa("poster pronto")
    return [pdf, png]


# ================================================================ pagina
def esporta_pagina(d, ris, cartella, avvisa=print):
    cartella = Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    c = d.cat
    ev = []
    for i in range(d.n):
        if not (np.isfinite(c["ra"][i]) and np.isfinite(d.t_unix[i])):
            continue
        t90 = c["t90"][i]
        fl = c["fluence"][i]
        z = d.z[i]
        ev.append([int(round(d.t_unix[i])), round(float(c["ra"][i]), 2), round(float(c["dec"][i]), 2),
                   round(float(t90), 3) if np.isfinite(t90) else -1,
                   round(math.log10(fl), 2) if np.isfinite(fl) and fl > 0 else -7.5,
                   round(float(z), 4) if np.isfinite(z) else -1, c["name"][i][3:]])
    album = []
    for chiave in [x[0] for x in FAMOSI]:
        if chiave not in d.famosi:
            continue
        avvisa(f"suono di {d.famosi[chiave]['nome']}…")
        s = suono_lampo(d, chiave, cartella / "suoni")
        i = d.indice(chiave)
        s["ra"] = float(c["ra"][i]) if i is not None else None
        s["dec"] = float(c["dec"][i]) if i is not None else None
        s["z"] = float(d.z[i]) if i is not None and np.isfinite(d.z[i]) else None
        e = next((x for x in ris["energie"] if x["nome"] == "GRB" + chiave[2:]), None)
        if e:
            s["msun"], s["Eiso"], s["anni_luce_gyr"] = e["msun"], e["Eiso"], e["lookback_gyr"]
        album.append(s)
    f = ris["famiglie"]
    info = dict(versione=VERSIONE, creato=time.strftime("%Y-%m-%d %H:%M"), n=d.n, fonti=FONTI, firma=FIRMA,
                famiglie=dict(centri=f["centri_s"], w=f["w"], confine=f["confine_s"], mu=f["mu"], sigma=f["sigma"]),
                isotropia=dict(dipolo=ris["isotropia"]["dipolo"]["valore"], atteso=ris["isotropia"]["dipolo"]["atteso"],
                               dev=ris["isotropia"]["dipolo"]["dev"], gc=ris["isotropia"]["cos_gc"]["sigma"],
                               piano=ris["isotropia"]["sin2b"]["sigma"]),
                con_z=int(np.isfinite(d.z).sum()), album=album)
    js = ("// Il cielo dei lampi gamma – dati per la pagina – " + FIRMA + "\n"
          "// lampi: [tempo UNIX, RA, Dec, T90 s (-1 = manca), log10 fluenza erg/cm2, redshift (-1 = manca), nome GBM]\n"
          "var DATI_LAMPI = " + json.dumps(dict(info=info, lampi=ev), separators=(",", ":"), ensure_ascii=False) + ";\n")
    p = cartella / "dati_lampi.js"
    p.write_text(js, encoding="utf-8")
    return p, len(ev), len(album)


def prepara_pagina(d, ris, cartella, sorgente_html, avvisa=print):
    cartella = Path(cartella)
    p, n, na = esporta_pagina(d, ris, cartella, avvisa)
    dest = cartella / "cielo.html"
    shutil.copyfile(sorgente_html, dest)
    return dest, n, na


# ================================================================ grafici (matplotlib, in inglese)
def _mollweide_x(ra):
    x = np.radians(np.asarray(ra, float) % 360)
    x = np.where(x > math.pi, x - 2 * math.pi, x)
    return -x


def _griglia_mollweide(ax):
    ax.grid(True, color="#94a3b8", alpha=0.35, lw=0.5)
    ticks = np.radians(np.arange(-150, 181, 30))
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{int(round(-math.degrees(t))) % 360}°" for t in ticks], fontsize="x-small", color="#94a3b8")
    ax.tick_params(axis="y", labelsize="x-small")


def _piano_galattico(ax, **kw):
    l = np.linspace(0, 360, 721)
    v = vettore(l, np.zeros_like(l)) @ RG
    ra = np.degrees(np.arctan2(v[:, 1], v[:, 0])) % 360
    dec = np.degrees(np.arcsin(v[:, 2]))
    x, y = _mollweide_x(ra), np.radians(dec)
    salti = np.where(np.abs(np.diff(x)) > math.pi)[0] + 1
    for sx, sy in zip(np.split(x, salti), np.split(y, salti)):
        ax.plot(sx, sy, **kw)
    ax.plot(_mollweide_x(266.405), math.radians(-28.936), "*", color=kw.get("color", "w"), ms=8)


def disegna_cielo(fig, d, ris):
    ax = fig.add_subplot(111, projection="mollweide")
    ax.set_facecolor("#060a1a")
    _griglia_mollweide(ax)
    _piano_galattico(ax, color="#e2e8f0", lw=0.7, alpha=0.55)
    c = d.cat
    t90 = c["t90"]
    fl = np.nan_to_num(np.log10(np.clip(c["fluence"], 1e-9, None)), nan=-7)
    s = 1.5 + 2.2 * np.clip(fl + 7, 0, 6) ** 1.6
    corti = t90 < 2
    for m, col, nome in ((~corti, "#fb923c", "long (T90 > 2 s)"), (corti, "#38bdf8", "short (T90 < 2 s)")):
        ax.scatter(_mollweide_x(c["ra"][m]), np.radians(c["dec"][m]), s=s[m], c=col, alpha=0.55, edgecolor="none",
                   label=f"{nome}: {int(m.sum())}")
    zz = np.isfinite(d.z)
    ax.scatter(_mollweide_x(c["ra"][zz]), np.radians(c["dec"][zz]), s=16, facecolor="none", edgecolor="#fde68a",
               lw=0.6, label=f"with redshift: {int(zz.sum())}")
    for chiave, nome, *_ in FAMOSI:
        i = d.indice(chiave)
        if i is not None:
            ax.text(_mollweide_x(c["ra"][i]), math.radians(c["dec"][i]), "  " + nome, color="#fef3c7", fontsize="x-small")
    ax.set_title(f"{d.n} gamma-ray bursts seen by Fermi GBM (2008–{d.data_catalogo[:4]}), equatorial coordinates",
                 fontsize="medium")
    ax.legend(loc="lower left", fontsize="x-small", bbox_to_anchor=(-0.02, -0.14), ncol=3, framealpha=0.85)


def disegna_durate(fig, d, ris):
    f = ris["famiglie"]
    ax = fig.add_subplot(111)
    x = f["x"]
    bordi = np.arange(-2.25, 3.26, 0.1)
    ax.hist(x, bordi, color="#94a3b8", alpha=0.55, label=f"Fermi GBM, {f['N']} GRBs")
    xs = np.linspace(-2.3, 3.3, 600)
    tot = np.zeros_like(xs)
    for k, (col, nome) in enumerate((("#38bdf8", "short"), ("#fb923c", "long"))):
        y = f["N"] * 0.1 * f["w"][k] / (f["sigma"][k] * math.sqrt(2 * math.pi)) * np.exp(-0.5 * ((xs - f["mu"][k]) / f["sigma"][k]) ** 2)
        tot += y
        ax.plot(xs, y, color=col, lw=2, label=f"{nome}: peak {f['centri_s'][k]:.2g} s, {100 * f['w'][k]:.0f} %")
    ax.plot(xs, tot, color="#f8fafc" if False else "#1e293b", lw=1.2, ls="--", label="sum of the two families")
    ax.axvline(math.log10(2), color="#64748b", lw=1, ls=":")
    ax.text(math.log10(2), ax.get_ylim()[1] * 0.95, " 2 s", color="#64748b", fontsize="small", va="top")
    ax.set_xticks(range(-2, 4))
    ax.set_xticklabels(["0.01", "0.1", "1", "10", "100", "1000"])
    ax.set_xlabel("T90 duration (s)")
    ax.set_ylabel("number of bursts")
    ax.set_title("Two families of gamma-ray bursts: merging neutron stars (short) and collapsing massive stars (long)",
                 fontsize="medium")
    ax.legend(fontsize="small")


def disegna_durezza(fig, d, ris):
    c = d.cat
    ep = np.where(np.isfinite(c["flnc_comp_epeak"]), c["flnc_comp_epeak"], c["flnc_band_epeak"])
    # i picchi fuori da 8 keV – 40 MeV (campo di GBM) sono adattamenti non riusciti del catalogo
    ok = np.isfinite(ep) & np.isfinite(c["t90"]) & (c["t90"] > 0) & (ep > 8) & (ep < 4e4)
    ax = fig.add_subplot(111)
    corti = c["t90"] < 2
    for m, col, nome in ((ok & ~corti, "#fb923c", "long"), (ok & corti, "#38bdf8", "short")):
        ax.scatter(c["t90"][m], ep[m], s=6, c=col, alpha=0.5, edgecolor="none", label=f"{nome}: {int(m.sum())}, "
                   f"median E_peak {np.median(ep[m]):.0f} keV")
    for chiave, nome, *_ in FAMOSI:
        i = d.indice(chiave)
        if i is not None and ok[i]:
            ax.annotate(nome, (c["t90"][i], ep[i]), xytext=(6, 4), textcoords="offset points", fontsize="x-small")
            ax.plot(c["t90"][i], ep[i], "o", mfc="none", mec="#b45309", ms=8)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("T90 duration (s)")
    ax.set_ylabel("peak energy of the spectrum E_peak (keV)")
    ax.set_ylim(8, 4e4)
    ax.set_title("Hardness vs duration: short bursts are harder (higher-energy photons)", fontsize="medium")
    ax.legend(fontsize="small")


def disegna_energia(fig, d, ris):
    en = ris["energie"]
    ax = fig.add_subplot(111)
    if not en:
        ax.text(0.5, 0.5, "no bursts with redshift", ha="center", transform=ax.transAxes)
        return
    z = np.array([e["z"] for e in en])
    E = np.array([e["Eiso"] for e in en])
    corti = np.array([e["t90"] < 2 for e in en])
    ax.scatter(z[~corti], E[~corti], s=18, c="#fb923c", alpha=0.8, edgecolor="none", label=f"long: {int((~corti).sum())}")
    ax.scatter(z[corti], E[corti], s=24, c="#38bdf8", alpha=0.9, edgecolor="none", label=f"short: {int(corti.sum())}")
    # limite di rivelazione approssimato (fluenza 1e-7 erg/cm2, k = 1)
    zz = np.logspace(-2.5, 1.05, 200)
    ax.plot(zz, [4 * math.pi * distanza_luminosita(x) ** 2 * 1e-7 / (1 + x) for x in zz], color="#64748b", ls=":",
            label="≈ detection limit (10⁻⁷ erg/cm²)")
    for e in en:
        nome = next((x[1] for x in FAMOSI if "GRB" + x[0][2:] == e["nome"]), None)
        if nome:
            ax.annotate(nome, (e["z"], e["Eiso"]), xytext=(6, 3), textcoords="offset points", fontsize="x-small")
            ax.plot(e["z"], e["Eiso"], "o", mfc="none", mec="#b45309", ms=9)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("redshift z")
    ax.set_ylabel("isotropic energy E_iso (erg, 1 keV–10 MeV rest frame)")
    sec = ax.secondary_yaxis("right", functions=(lambda e: np.asarray(e) / MSUN_C2, lambda m: np.asarray(m) * MSUN_C2))
    sec.set_ylabel("solar masses × c²")
    ax.set_title("Energy of the bursts with known distance", fontsize="medium")
    ax.legend(fontsize="small", loc="lower right")


def disegna_esposizione(fig, d, ris):
    e = d.esposizione
    if e is None:
        fig.text(0.5, 0.5, "exposure map not available (no Fermi position files)", ha="center")
        return
    gs = fig.add_gridspec(1, 2, width_ratios=[2.2, 1])
    ax = fig.add_subplot(gs[0], projection="mollweide")
    RA, DE = np.meshgrid(np.radians(e["ra"]), np.radians(e["dec"]))
    x = _mollweide_x(e["ra"])
    ordine = np.argsort(x)
    m = e["mappa"] / np.average(e["mappa"], weights=np.cos(DE))
    pc = ax.pcolormesh(x[ordine], np.radians(e["dec"]), m[:, ordine], cmap="cividis", shading="auto")
    _griglia_mollweide(ax)
    _piano_galattico(ax, color="w", lw=0.6, alpha=0.6)
    fig.colorbar(pc, ax=ax, orientation="horizontal", shrink=0.6, pad=0.06, label="relative exposure")
    ax.set_title(f"Fermi GBM sky exposure ({len(e['giorni'])} sample days: Earth occultation + SAA)", fontsize="medium")
    ax2 = fig.add_subplot(gs[1])
    de = d.cat["dec"][np.isfinite(d.cat["dec"])]
    bordi = np.linspace(-1, 1, 11)
    n, _ = np.histogram(np.sin(np.radians(de)), bordi)
    cen = 0.5 * (bordi[1:] + bordi[:-1])
    ax2.errorbar(cen, n, yerr=np.sqrt(n), fmt="o", color="#b45309", label="GBM bursts")
    ax2.axhline(len(de) / 10, color="#64748b", ls=":", label="uniform sky")
    prof = np.interp(np.degrees(np.arcsin(cen)), e["dec"], e["mappa"].mean(1))
    ax2.plot(cen, len(de) / 10 * prof / prof.mean(), color="#1d4ed8", label="expected from exposure")
    ax2.set_xlabel("sin(declination)")
    ax2.set_ylabel("bursts per band of equal area")
    ax2.legend(fontsize="small")
    ax2.set_title("More bursts towards the celestial poles?", fontsize="medium")


def disegna_lampo(fig, d, ris, chiave):
    if chiave not in d.famosi:
        fig.text(0.5, 0.5, "light curve not available", ha="center")
        return
    cl = curva_di_luce(d, chiave, passo=PASSO_LISCIA.get(chiave, (None,))[0])
    info = d.famosi[chiave]
    ax = fig.add_subplot(111)
    t = cl["t"]
    netto = cl["conti"] - cl["fondo"]
    basse = netto[:, :4].sum(1)
    alte = netto[:, 4:].sum(1)
    ax.fill_between(t, 0, (basse + alte) / 1e3, step="mid", color="#fb923c" if info["finestra"][1] > 10 else "#38bdf8",
                    alpha=0.35, lw=0)
    ax.plot(t, basse / 1e3, color="#b45309", lw=0.9, drawstyle="steps-mid", label="8–120 keV")
    ax.plot(t, alte / 1e3, color="#1d4ed8", lw=0.9, drawstyle="steps-mid", label="120–1000 keV")
    ax.set_xlim(t[0], t[-1])
    ax.set_xlabel("seconds from the Fermi GBM trigger")
    ax.set_ylabel("counts per second above background (thousands)")
    ax.set_title(f"{info['nome']} – Fermi GBM {cl['fonte']}", fontsize="medium")
    ax.legend(fontsize="small")


# ================================================================ scheda PDF / PNG / CSV
def cartella_risultati():
    c = RISULTATI / time.strftime("%Y-%m-%d_%H%M")
    c.mkdir(parents=True, exist_ok=True)
    return c


def salva_scheda(d, ris, cartella):
    import matplotlib
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    cartella = Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    file = []
    pdf_p = cartella / "gamma_ray_burst_sky.pdf"
    pagine = [("sky", disegna_cielo), ("durations", disegna_durate), ("hardness", disegna_durezza),
              ("energy", disegna_energia), ("exposure", disegna_esposizione)]
    pagine += [(f"lightcurve_{k}", lambda fig, d_, r_, k=k: disegna_lampo(fig, d_, r_, k)) for k in d.famosi]
    with matplotlib.rc_context({"font.size": 9}):
        with PdfPages(pdf_p) as pdf:
            for nome, funz in pagine:
                fig = Figure(figsize=(11.7, 7.2), layout="constrained")
                FigureCanvasAgg(fig)
                funz(fig, d, ris)
                fig.text(0.995, 0.003, f"Il cielo dei lampi gamma {VERSIONE} · {FIRMA}", ha="right", va="bottom",
                         fontsize=6, color="#6b7280")
                pdf.savefig(fig)
                png = cartella / f"{nome}.png"
                fig.savefig(png, dpi=150)
                file.append(png)
            fig = Figure(figsize=(11.7, 8.3))
            FigureCanvasAgg(fig)
            testo = ("The gamma-ray burst sky – results\n\n" + testo_risultati(d, ris, "en") + "\n\nData:\n" +
                     "\n".join("• " + f for f in FONTI))
            fig.text(0.05, 0.95, testo, va="top", ha="left", fontsize=9, wrap=True, family="DejaVu Sans")
            fig.text(0.995, 0.003, f"Il cielo dei lampi gamma {VERSIONE} · {FIRMA}", ha="right", va="bottom",
                     fontsize=6, color="#6b7280")
            pdf.savefig(fig)
    file.insert(0, pdf_p)
    file.append(salva_csv(d, ris, cartella))
    return file


def salva_csv(d, ris, cartella):
    p = Path(cartella) / "grb_with_redshift.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["gbm_name", "greiner_name", "redshift", "redshift_note", "t90_s", "fluence_erg_cm2", "k_correction",
                    "E_iso_erg", "E_iso_solar_masses_c2", "light_travel_time_Gyr"])
        for e in sorted(ris["energie"], key=lambda x: x["nome"]):
            w.writerow([e["nome"], e["greiner"], f"{e['z']:g}", e["nota"], f"{e['t90']:.3f}", f"{e['fluenza']:.4g}",
                        f"{e['k']:.3f}", f"{e['Eiso']:.4g}", f"{e['msun']:.4g}", f"{e['lookback_gyr']:.3f}"])
    return p


# ================================================================ autotest dei calcoli
def autotest_motore(d=None, stampa=print):
    ok = tot = 0

    def prova(nome, cond, nota=""):
        nonlocal ok, tot
        tot += 1
        ok += bool(cond)
        stampa(f"  {'OK  ' if cond else 'NO  '} {nome}" + (f" – {nota}" if nota else ""))

    # distanza di luminosità (z = 1: 6,8 Gpc con H0 67,7, Om 0,31)
    dl = distanza_luminosita(1.0) / MPC_CM
    prova("distanza di luminosità a z = 1 (≈ 6800 Mpc)", 6600 < dl < 7000, f"{dl:.0f} Mpc")
    prova("tempo della luce da z = 1 (≈ 7,9 miliardi di anni)", 7.6 < tempo_luce(1.0) < 8.2, f"{tempo_luce(1.0):.2f} Gyr")
    # VOTable binaria simulata
    campi = '<FIELD datatype="char" arraysize="*" name="name"/><FIELD datatype="double" name="t90"/><FIELD datatype="short" name="k"/>'
    raw = b""
    for nome, t, k in (("GRB1", 1.5, 3), ("GRB22", math.nan, -2)):
        raw += struct.pack(">i", len(nome)) + nome.encode() + struct.pack(">d", t) + struct.pack(">h", k)
    xml = (f'<VOTABLE><RESOURCE><TABLE>{campi}<DATA><BINARY><STREAM encoding="base64">'
           f'{base64.b64encode(raw).decode()}</STREAM></BINARY></DATA></TABLE></RESOURCE></VOTABLE>').encode()
    v = leggi_votable(xml)
    prova("lettura VOTable binaria", v["name"] == ["GRB1", "GRB22"] and v["t90"][0] == 1.5 and math.isnan(v["t90"][1])
          and v["k"] == [3.0, -2.0])
    # due famiglie simulate
    rng = np.random.default_rng(1)

    class Finto:
        pass
    f = Finto()
    f.cat = {"t90": np.concatenate([10 ** rng.normal(-0.3, 0.45, 700), 10 ** rng.normal(1.45, 0.45, 3300)])}
    fam = due_famiglie(f)
    prova("due famiglie simulate ritrovate (0,5 s e 28 s)", abs(fam["mu"][0] + 0.3) < 0.06 and abs(fam["mu"][1] - 1.45) < 0.04
          and abs(fam["w"][0] - 0.175) < 0.03, f"{fam['centri_s'][0]:.2f} s, {fam['centri_s'][1]:.1f} s, {fam['w'][0]:.3f}")
    # isotropia di un cielo uniforme e di uno concentrato sul piano galattico
    z = rng.uniform(-1, 1, 3000)
    ph = rng.uniform(0, 2 * math.pi, 3000)
    f.cat = {"ra": np.degrees(ph), "dec": np.degrees(np.arcsin(z))}
    iso = isotropia(f, prove=300)
    prova("cielo uniforme: nessuna anisotropia", abs(iso["sin2b"]["sigma"]) < 3 and abs(iso["cos_gc"]["sigma"]) < 3
          and iso["dipolo"]["p"] > 0.001, f"{iso['sin2b']['sigma']:+.1f} σ, {iso['cos_gc']['sigma']:+.1f} σ")
    l = rng.uniform(0, 360, 3000)
    b = rng.normal(0, 8, 3000)
    g = vettore(l, b) @ RG
    f.cat = {"ra": np.degrees(np.arctan2(g[:, 1], g[:, 0])) % 360, "dec": np.degrees(np.arcsin(np.clip(g[:, 2], -1, 1)))}
    iso = isotropia(f, prove=300)
    prova("cielo concentrato sulla Via Lattea: anisotropia trovata", iso["sin2b"]["sigma"] < -10, f"{iso['sin2b']['sigma']:.0f} σ")
    # cieli secondo una mappa di esposizione: più lampi dove l'esposizione è più alta
    esp = dict(mappa=np.where(ESP_DEC[:, None] > 0, 2.0, 1.0) * np.ones((len(ESP_DEC), len(ESP_RA))), dec=ESP_DEC, ra=ESP_RA)
    u = _cieli_casuali(20000, rng, esp)
    prova("cieli simulati che seguono l'esposizione", abs((u[:, 2] > 0).mean() - 2 / 3) < 0.02, f"{(u[:, 2] > 0).mean():.3f} a nord (atteso 0,667)")
    l0, b0 = eq_gal(266.405, -28.936)
    prova("coordinate galattiche del centro galattico", min(l0, 360 - l0) < 0.1 and abs(b0) < 0.1, f"l = {l0:.2f}, b = {b0:.2f}")
    # tabella di Greiner (riga d'esempio)
    riga = ('<TR VALIGN="TOP"><TD NOWRAP><a href="grb221009A.html">221009A</a></TD>\n<TD ALIGN="CENTER" NOWRAP>19<SUP><I>h'
            '</I></SUP>13<SUP><I>m</I></SUP>03<SUP><I>s\n</I></SUP>+19&#176; 48\'</TD>\n<TD>3</TD><TD>Swift</TD><TD>y</TD>'
            '<TD>0.151</TD>\n</TABLE>')
    gr = leggi_greiner(riga)
    prova("lettura della tabella di Greiner", len(gr) == 1 and gr[0]["z"] == 0.151 and abs(gr[0]["ra"] - 288.2625) < 0.01
          and abs(gr[0]["dec"] - 19.8) < 0.01)

    if d is not None:
        prova("dati veri: più di 4000 lampi nel catalogo", d.n > 4000, str(d.n))
        fam = due_famiglie(d)
        prova("dati veri: due famiglie (corti 0,2–1 s, lunghi 15–40 s)",
              0.2 < fam["centri_s"][0] < 1.0 and 15 < fam["centri_s"][1] < 40 and fam["dBIC"] > 50,
              f"{fam['centri_s'][0]:.2f} s / {fam['centri_s'][1]:.1f} s, ΔBIC {fam['dBIC']:.0f}")
        iso = isotropia(d, prove=500)
        u = iso["uniforme"]
        prova("dati veri: lampi isotropi (niente Via Lattea)", abs(u["sin2b"]["sigma"]) < 3.5 and abs(u["cos_gc"]["sigma"]) < 3.5,
              f"piano {u['sin2b']['sigma']:+.1f} σ, centro {u['cos_gc']['sigma']:+.1f} σ")
        e = d.esposizione
        prova("dati veri: esposizione di Fermi (GBM acceso 80–95 %, poli più esposti dell'equatore)",
              e is not None and 0.8 < e["acceso"] < 0.95 and e["mappa"][[0, -1]].mean() > e["mappa"][len(e["dec"]) // 2].mean(),
              f"{len(e['giorni'])} giorni, acceso {100 * e['acceso']:.1f} %" if e else "manca")
        nz = int(np.isfinite(d.z).sum())
        prova("dati veri: più di 150 lampi GBM con redshift", nz > 150, str(nz))
        en = {e["nome"]: e for e in energie(d)}
        for nome_gbm, nome, fattore in (("GRB130427324", "GRB 130427A", 2.0), ("GRB170817529", "GRB 170817A", 3.0)):
            e = en.get(nome_gbm)
            pub = EISO_PUBBLICATE[nome][0]
            prova(f"dati veri: energia di {nome} come pubblicata (entro ×{fattore:g})",
                  e is not None and pub / fattore < e["Eiso"] < pub * fattore,
                  f"{e['Eiso']:.2g} contro {pub:.2g} erg, z = {e['z']:g}" if e else "redshift non abbinato")
        if "bn090510016" in d.famosi:
            cl = curva_di_luce(d, "bn090510016")
            k = int(np.argmax((cl["conti"] - cl["fondo"]).sum(1)))
            prova("dati veri: GRB 090510 ha il picco tra 0,5 e 0,9 s", 0.45 < cl["t"][k] < 0.95, f"{cl['t'][k]:.2f} s")
        if "bn221009553" in d.famosi:
            cl = curva_di_luce(d, "bn221009553")
            k = int(np.argmax((cl["conti"] - cl["fondo"]).sum(1)))
            prova("dati veri: GRB 221009A ha il picco tra 220 e 290 s", 220 < cl["t"][k] < 290, f"{cl['t'][k]:.0f} s")
    return ok, tot
