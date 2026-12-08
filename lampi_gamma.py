#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Il cielo dei lampi gamma 1.2 – i lampi gamma di Fermi GBM: guardarli, ascoltarli, capirli
© 2026 Edoardo Battistel · licenza BSD-3

Finestra costruita con la libreria comune finestra_comune.py 1.1.
Uso:
    python3 lampi_gamma.py                  finestra
    python3 lampi_gamma.py --autotest       prove dei calcoli + finestra (controlla_finestra)
    python3 lampi_gamma.py --scala 200      dimensione del testo all'avvio
    python3 lampi_gamma.py --cielo          prepara e apre «Il cielo che lampeggia», senza finestra
    python3 lampi_gamma.py --salvaschermo   il cielo a tutto schermo, senza riquadri
    python3 lampi_gamma.py --scheda         scheda PDF + PNG + CSV, senza finestra
    python3 lampi_gamma.py --video          video MP4 con suono «18 anni di lampi gamma in 2 minuti», senza finestra
    python3 lampi_gamma.py --poster         poster A2 in inglese (PDF + PNG), senza finestra
    python3 lampi_gamma.py --viaggio 080916009   apre direttamente il viaggio verso quel lampo
    python3 lampi_gamma.py --aggiorna       riscarica il catalogo e la tabella dei redshift
    (con --dati CARTELLA per usare un'altra cartella dei dati)
"""
import argparse
import os
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

import motore_lampi as ml

VERSIONE = ml.VERSIONE
NOME = "Il cielo dei lampi gamma"
NOMI_FAMOSI = {x[1]: x[0] for x in ml.FAMOSI}            # nome (≤ 34 caratteri, regola 22b) -> chiave GBM
BASE = dict(lampo="GRB 221009A", cartella_dati="")

NOTE = (
    ("Cosa sono i lampi gamma", "Sono le esplosioni più potenti dell'universo: in pochi secondi liberano più energia "
     "di quanta il Sole ne emetterà in tutta la sua vita. Arrivano senza preavviso, circa uno al giorno, da qualsiasi "
     "direzione. Il telescopio spaziale Fermi li sorveglia dal 2008 con il suo GBM (Gamma-ray Burst Monitor): 12 "
     "rivelatori al sodio e 2 al germanato di bismuto che guardano tutto il cielo non coperto dalla Terra."),
    ("Le due famiglie", "I lampi lunghi (più di circa 2 secondi) nascono quando una stella molto più grande del Sole "
     "esaurisce il combustibile e il suo nucleo crolla in un buco nero: getti di materia quasi alla velocità della luce "
     "bucano la stella. I lampi corti nascono quando due stelle di neutroni si scontrano: GRB 170817A è arrivato "
     "1,7 secondi dopo l'onda gravitazionale GW170817 e lo ha dimostrato. Nell'istogramma delle durate le due "
     "famiglie sono due colline; il programma le adatta con due gaussiane."),
    ("Da dove arrivano", "Se i lampi venissero dalla nostra Galassia si affollerebbero lungo la Via Lattea o verso il "
     "suo centro. Invece cadono uniformi su tutto il cielo: il programma lo misura (dipolo e quadrupolo contro "
     "migliaia di cieli simulati a caso). Fu questa uniformità, vista dal satellite BATSE negli anni '90, il primo "
     "indizio che vengono da galassie lontanissime; nel 1997 le prime distanze misurate lo hanno confermato."),
    ("L'energia", "Per i lampi con la distanza misurata (il redshift, dalla tabella di J. Greiner) il programma calcola "
     "l'energia «isotropa»: quella che servirebbe se il lampo brillasse ugualmente in tutte le direzioni. In realtà "
     "l'energia è concentrata in due getti stretti, quindi quella vera è da 10 a 1000 volte più piccola. Si dà anche "
     "in masse solari: la massa del Sole trasformata in luce con E = mc²."),
    ("Ascoltare un lampo", "La luce del lampo è divisa in 8 bande di energia, dai raggi X ai raggi gamma; ogni banda è "
     "una nota di un accordo (le energie basse sono le note basse). Più fotoni arrivano, più la nota è forte. Il "
     "fruscio segue il totale. I lampi corti sono rallentati, quelli lunghi accelerati: la finestra della pagina "
     "dice di quanto."),
    ("Viaggio verso un lampo", "Nella pagina del cielo, un clic su un lampo con la distanza misurata (cerchiato in giallo) "
     "fa partire il viaggio: si esce dalla Via Lattea e si vola, in scala vera, fino alla galassia del lampo. Il riquadro "
     "dice quanto lontano siamo e quanto tempo fa è partita la luce che vediamo in quel punto; più si va lontano, più le "
     "galassie sono giovani, piccole e azzurre. Le galassie lungo la strada sono inventate, le distanze no (cosmologia "
     "ΛCDM: H₀ = 67,7 km/s/Mpc, materia 31 %)."),
    ("L'esposizione di Fermi", "Fermi non vede tutto il cielo nello stesso modo: la Terra ne copre un disco di circa 67 "
     "gradi e nell'Anomalia del Sud Atlantico il GBM si spegne. Il programma ricostruisce la posizione del satellite "
     "(file poshist) in 37 giorni campione, il 15 gennaio e il 15 luglio di ogni anno, e somma il tempo in cui ogni punto "
     "del cielo era visibile. I cieli simulati per il confronto seguono questa mappa. La prima volta scarica circa 330 MB "
     "(poi tiene solo le mappe, pochi kB per giorno)."),
    ("Video e poster", "«Crea il video» fa un MP4 di 2 minuti: tutti i lampi dal 2008 a oggi che si accendono sul cielo "
     "nell'ordine in cui sono arrivati, ognuno con un rintocco (acuto e breve per i corti, grave per i lunghi; più forte se "
     "più luminoso). Serve ffmpeg. «Crea il poster» fa un poster A2 in inglese, PDF per la stampa e PNG."),
    ("Limiti di questa versione", "La fluenza del catalogo per GRB 221009A è troppo bassa perché i rivelatori erano saturati, quindi la sua "
     "energia esce circa tre volte più piccola di quella pubblicata. Le energie dei lampi visti anche dal LAT di Fermi "
     "(080916C, 090510) in letteratura comprendono anche i GeV: qui solo 1 keV – 10 MeV."),
    ("Da citare", "\n".join(ml.FONTI)),
)


class Programma:
    def __init__(self, autotest=False, scala=None, cartella_dati=None):
        import finestra_comune as fc
        from tkinter import ttk
        import tkinter as tk
        self.fc, self.tk, self.ttk = fc, tk, ttk
        self.autotest = autotest
        f = self.f = fc.Finestra("LampiGamma", f"{NOME} {VERSIONE} – i lampi gamma di Fermi",
                                 programma="lampi_gamma", icona="lampi_gamma.png", versione=VERSIONE,
                                 impostazioni_base=BASE, autotest=autotest, scala=scala)
        self.imp = f.impostazioni
        f.stato = lambda testo, _orig=fc.Finestra.stato: _orig(f, self.breve(testo))
        self.cartella_dati = Path(cartella_dati or self.imp.get("cartella_dati") or ml.DATI)
        self.d = None
        self.ris = None
        self.cartella = None
        self.pagina = None
        self.suono = None             # processo che sta suonando
        self.ultimo_wav = None
        self.errori = []
        self.lavoro_carica = None
        self.lavoro_scheda = None
        self.lavoro_pagina = None
        self.lavoro_suono = None
        self.lavoro_video = self.lavoro_poster = None
        self.ultimo_video = self.ultimo_poster = None
        self._costruisci()
        f.alla_chiusura(self.ferma_suono)
        f.radice.after(200, lambda: self.carica(aggiorna=False))

    # ------------------------------------------------------------------ finestra
    def _costruisci(self):
        fc, ttk, tk, f = self.fc, self.ttk, self.tk, self.f
        pannello = fc.PannelloDiviso(f.corpo)
        pannello.pack(fill="both", expand=True)
        col = self.colonna = fc.ColonnaScorrevole(pannello)
        destra = ttk.Frame(pannello)
        pannello.metti(col, destra)
        i = col.interno
        intro = fc.Etichetta(i, "Le esplosioni più potenti dell'universo, registrate dal telescopio spaziale Fermi "
                                "dal 2008: guardale arrivare, ascoltale, scopri da dove vengono.", style="Piccolo.TLabel")
        col.aggiungi(intro)
        f.nascondi_da_scala(intro)
        riga = fc.RigaPulsanti(i)
        self.b_cielo = riga.pulsante("Il cielo che lampeggia", self.apri_cielo, grande=True)
        col.aggiungi(riga)
        self.info = col.aggiungi(fc.Etichetta(i, "Carico i dati…"))
        lampo = self.imp.get("lampo") if self.imp.get("lampo") in NOMI_FAMOSI else BASE["lampo"]
        self.t_lampo = col.aggiungi(fc.RigaTendina(i, "Lampo famoso", list(NOMI_FAMOSI),
                                                   tk.StringVar(f.radice, value=lampo), comando=self._cambio_lampo))
        riga_a = fc.RigaPulsanti(i)
        self.b_ascolta = riga_a.pulsante("Ascolta", self.ascolta)
        self.b_ferma = riga_a.pulsante("Ferma", self.ferma_suono)
        col.aggiungi(riga_a)
        riga_v = fc.RigaPulsanti(i)
        self.b_viaggio = riga_v.pulsante("Viaggio verso il lampo", self.viaggio)
        col.aggiungi(riga_v)
        self.testo_lampo = col.aggiungi(fc.Etichetta(i, ""))
        self.suggerimento = col.aggiungi(fc.Suggerimento(i))
        riga_m = fc.RigaPulsanti(i)
        self.b_video = riga_m.pulsante("Crea il video", self.crea_video)
        self.b_poster = riga_m.pulsante("Crea il poster", self.crea_poster)
        col.aggiungi(riga_m)
        riga2 = fc.RigaPulsanti(i)
        self.b_aggiorna = riga2.pulsante("Aggiorna i dati", lambda: self.carica(aggiorna=True))
        col.aggiungi(riga2)
        riga3 = fc.RigaPulsanti(i)
        self.b_cartella_dati = riga3.pulsante("Cartella dei dati…", self.scegli_cartella_dati)
        col.aggiungi(riga3)
        col.aggiungi(f.tendina_scala(i))
        # schede (nomi corti, regola 19)
        sc = self.schede = fc.Schede(destra)
        sc.pack(fill="both", expand=True)
        self.grafici = {}
        for chiave, nome, funz, file in (("cielo", "Cielo", ml.disegna_cielo, "grb_sky"),
                                         ("durate", "Durate", ml.disegna_durate, "grb_durations"),
                                         ("durezza", "Durezza", ml.disegna_durezza, "grb_hardness"),
                                         ("energia", "Energia", ml.disegna_energia, "grb_energy"),
                                         ("esposizione", "Esposizione", ml.disegna_esposizione, "grb_exposure"),
                                         ("lampo", "Lampo", None, "grb_lightcurve")):
            g = fc.Grafico(sc.aggiungi(nome), nome_file=file)
            g.pack(fill="both", expand=True)
            g.funzione_motore = funz
            self.grafici[chiave] = g
        # risultati e note: testo lungo che cambia -> tk.Text (regola 23b)
        pag = sc.aggiungi("Risultati", padding=8)
        pag.columnconfigure(0, weight=1)
        pag.rowconfigure(0, weight=1)
        self.testo = tk.Text(pag, wrap="word", font="TkDefaultFont", width=1, height=1, padx=10, pady=8,
                             relief="flat", state="disabled")
        sb = ttk.Scrollbar(pag, orient="vertical", command=self.testo.yview)
        self.testo.configure(yscrollcommand=sb.set)
        self.testo.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        self.testo.tag_configure("titolo", font="FCTitolo", spacing1=10, spacing3=4)
        self.testo.tag_configure("risultato", foreground="#92400e", spacing3=6)
        self._scrivi_testo()
        self.registro = fc.Registro(sc.aggiungi("Registro"))
        self.registro.pack(fill="both", expand=True)
        # barra in basso
        b = f.barra
        self.b_scheda = b.pulsante("Salva la scheda (PDF + PNG + CSV)", self.salva_scheda, grande=True)
        self.b_cielo2 = b.pulsante("Apri il cielo", self.apri_cielo)
        b.pulsante("Apri la cartella dei risultati", self.apri_cartella)
        b.pulsante("Esci", f.chiudi)
        for w in (self.b_cielo, self.b_cielo2, self.b_scheda, self.b_ascolta, self.b_viaggio, self.b_video, self.b_poster):
            w.state(["disabled"])
        self._testo_lampo()

    def _scrivi_testo(self):
        t = self.testo
        t.configure(state="normal")
        t.delete("1.0", "end")
        if self.ris is not None:
            t.insert("end", "Risultati\n", "titolo")
            for riga in ml.testo_risultati(self.d, self.ris, "it").split("\n"):
                t.insert("end", "• " + riga + "\n", "risultato")
        for titolo, testo in NOTE:
            t.insert("end", titolo + "\n", "titolo")
            t.insert("end", testo + "\n")
        t.configure(state="disabled")

    def _testo_lampo(self):
        chiave = NOMI_FAMOSI.get(self.t_lampo.get())
        testo = next((x[4] for x in ml.FAMOSI if x[0] == chiave), "")
        if self.d is not None and chiave not in self.d.famosi:
            testo = "Curva di luce non disponibile (manca il file: usa «Aggiorna i dati»)."
        self.testo_lampo.configure(text=testo)

    # ------------------------------------------------------------------ messaggi
    def avvisa(self, testo):
        self.registro.scrivi(f"{time.strftime('%H:%M:%S')}  {testo}")
        self.f.stato(self.breve(testo))
        if self.autotest:
            print("   ·", testo, flush=True)

    @staticmethod
    def breve(testo, massimo=90):
        """Riga di stato corta (regola 22a): una riga, percorsi ridotti al nome del file."""
        riga = str(testo).splitlines()[0] if str(testo).strip() else ""
        riga = " ".join(Path(p).name if "/" in p and len(p) > 25 else p for p in riga.split(" "))
        return riga if len(riga) <= massimo else riga[:massimo - 1] + "…"

    def _errore(self, titolo, testo):
        self.errori.append(f"{titolo}: {testo[-500:]}")
        self.registro.scrivi(testo)
        self.f.errore(titolo, testo[-3000:])

    # ------------------------------------------------------------------ dati e calcoli
    def carica(self, aggiorna=False):
        self.avvisa(f"carico i dati da {self.cartella_dati}…")
        cartella = self.cartella_dati
        rete = not self.autotest

        def lavoro(avvisa, fermo):
            d = ml.carica_tutto(cartella, avvisa, rete=rete, aggiorna=aggiorna)
            ris = ml.calcola_tutto(d, avvisa)
            return d, ris
        self.lavoro_carica = self.fc.Lavoro(self.f, lavoro, al_termine=self._caricato,
                                            al_errore=lambda t: self._errore("Dati non caricati", t),
                                            al_messaggio=self.avvisa, pulsanti=[self.b_cartella_dati, self.b_aggiorna])

    def _caricato(self, valore):
        self.d, self.ris = valore
        for w in (self.b_cielo, self.b_cielo2, self.b_scheda, self.b_ascolta, self.b_viaggio, self.b_video, self.b_poster):
            w.state(["!disabled"])
        self._mostra()
        mancano = self.d.fonti_mancanti
        self.avvisa("pronto: " + self.d.riassunto() + (f" – mancano: {', '.join(mancano)}" if mancano else ""))

    def _mostra(self):
        d, ris = self.d, self.ris
        for chiave, g in self.grafici.items():
            if chiave == "lampo":
                k = NOMI_FAMOSI.get(self.t_lampo.get())
                g.disegna(lambda fig, k=k: ml.disegna_lampo(fig, d, ris, k))
            else:
                g.disegna(lambda fig, funz=g.funzione_motore: funz(fig, d, ris))
        fam = ris["famiglie"]
        righe = [f"{d.n:,} lampi dal 2008 al {time.strftime('%d/%m/%Y', time.strptime(d.data_catalogo, '%Y-%m-%d'))}".replace(",", "."),
                 f"corti: {fam['corti_2s']}, con la distanza: {int((d.z == d.z).sum())}",
                 f"due famiglie: {fam['centri_s'][0]:.1f} s e {fam['centri_s'][1]:.0f} s".replace(".", ",")]
        self.info.configure(text="\n".join(righe))
        if d.fonti_mancanti:
            self.suggerimento.mostra("Mancano: " + ", ".join(d.fonti_mancanti) + ". «Aggiorna i dati» prova a scaricarli.")
        else:
            self.suggerimento.mostra("")
        self._testo_lampo()
        self._scrivi_testo()

    def _cambio_lampo(self, valore):
        self.imp.imposta("lampo", valore)
        self._testo_lampo()
        if self.d is None:
            return
        k = NOMI_FAMOSI.get(valore)
        d, ris = self.d, self.ris
        self.grafici["lampo"].disegna(lambda fig: ml.disegna_lampo(fig, d, ris, k))
        self.schede.select(self.schede.tabs()[list(self.grafici).index("lampo")])

    def scegli_cartella_dati(self):
        p = self.f.scegli_cartella("Cartella dei dati (quella della prova di rete)", self.cartella_dati)
        if not p:
            return
        self.cartella_dati = Path(p)
        self.imp.imposta("cartella_dati", p)
        self.carica()

    # ------------------------------------------------------------------ suono
    def ascolta(self):
        if self.d is None:
            return
        k = NOMI_FAMOSI.get(self.t_lampo.get())
        if k not in self.d.famosi:
            self.f.messaggio("Ascolta", "La curva di luce di questo lampo non c'è: usa «Aggiorna i dati».")
            return
        self.ferma_suono()
        cartella = (ml.DATI / "pagina" / "suoni") if not self.autotest else Path(tempfile.mkdtemp(prefix="lampi_suoni_"))
        d = self.d

        def fine(info):
            self.ultimo_wav = cartella / info["wav"]
            self.avvisa(f"suono di {info['nome']} pronto ({info['durata']:.0f} s)")
            if not self.autotest:
                self.suona(self.ultimo_wav)
        self.avvisa(f"preparo il suono di {self.t_lampo.get()}…")
        self.lavoro_suono = self.fc.Lavoro(self.f, lambda avvisa, fermo: ml.suono_lampo(d, k, cartella), al_termine=fine,
                                           al_errore=lambda t: self._errore("Suono non preparato", t),
                                           al_messaggio=self.avvisa, pulsanti=[self.b_ascolta])

    def suona(self, wav):
        for prog in (["pw-play"], ["paplay"], ["aplay", "-q"], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]):
            if shutil.which(prog[0]):
                import subprocess
                self.suono = self.fc.avvia_esterno(prog + [str(wav)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
        self.f.messaggio("Ascolta", f"Non trovo un programma per suonare il file:\n{wav}")
        return False

    def ferma_suono(self):
        if self.suono is not None and self.suono.poll() is None:
            try:
                self.suono.terminate()
            except Exception:  # noqa: BLE001
                pass
        self.suono = None

    # ------------------------------------------------------------------ pagina e salvataggi
    def apri_cielo(self, apri=True, modo="", viaggio=""):
        if self.d is None:
            return
        dest = ml.DATI / "pagina" if not self.autotest else Path(tempfile.mkdtemp(prefix="lampi_pagina_"))
        d, ris = self.d, self.ris

        def fine(v):
            self.pagina, n, na = v
            self.avvisa(f"cielo pronto: {n} lampi e {na} suoni in {self.pagina.name}")
            if apri and not self.autotest:
                if not apri_nel_browser(self.pagina, modo=modo, viaggio=viaggio):
                    self.f.messaggio("Il cielo che lampeggia", f"Apri questo file nel browser:\n{self.pagina}")
        self.lavoro_pagina = self.fc.Lavoro(self.f, lambda avvisa, fermo: ml.prepara_pagina(d, ris, dest, risorsa("cielo.html"), avvisa),
                                            al_termine=fine, al_errore=lambda t: self._errore("Pagina non preparata", t),
                                            al_messaggio=self.avvisa, pulsanti=[self.b_cielo, self.b_cielo2])

    def viaggio(self):
        """Apre la pagina del cielo direttamente sul viaggio verso il lampo famoso scelto."""
        k = NOMI_FAMOSI.get(self.t_lampo.get())
        if k:
            self.apri_cielo(modo="", viaggio=k[2:])

    def _cartella(self):
        if self.cartella is None:
            self.cartella = ml.cartella_risultati()
        return self.cartella

    def crea_video(self, secondi=None):
        if self.ris is None:
            return
        d, ris, cartella = self.d, self.ris, self._cartella()
        anni = (float(d.t_unix.max()) - float(d.t_unix.min())) / 86400 / 365.25
        uscita = cartella / f"lampi_gamma_{anni:.0f}_anni_in_2_minuti.mp4"
        self.ultimo_video = None

        def lavoro(avvisa, fermo):
            return ml.crea_video(d, ris, uscita, avvisa, ambiente=self.fc.ambiente_esterno(), secondi=secondi)

        def fine(p):
            self.ultimo_video = p
            self.avvisa(f"video salvato: {p.name} ({p.stat().st_size // 1048576} MB)")
            if not self.autotest:
                if self.f.domanda("Video pronto", f"Ho salvato il video:\n{p}\n\nLo apro adesso?", si="Apri", no="Più tardi"):
                    self.fc.apri_con_sistema(p)
        self.lavoro_video = self.fc.Lavoro(self.f, lavoro, al_termine=fine,
                                           al_errore=lambda t: self._errore("Video non creato", t),
                                           al_messaggio=self.avvisa, pulsanti=[self.b_video])

    def crea_poster(self):
        if self.ris is None:
            return
        d, ris, cartella = self.d, self.ris, self._cartella()
        self.ultimo_poster = None

        def fine(file):
            self.ultimo_poster = file
            self.avvisa(f"poster salvato: {', '.join(p.name for p in file)}")
            if not self.autotest:
                if self.f.domanda("Poster pronto", "Ho salvato:\n" + "\n".join(str(p) for p in file) + "\n\nApro il PDF?",
                                  si="Apri", no="Più tardi"):
                    self.fc.apri_con_sistema(file[0])
        self.lavoro_poster = self.fc.Lavoro(self.f, lambda avvisa, fermo: ml.crea_poster(d, ris, cartella, avvisa), al_termine=fine,
                                            al_errore=lambda t: self._errore("Poster non creato", t),
                                            al_messaggio=self.avvisa, pulsanti=[self.b_poster])

    def salva_scheda(self):
        if self.ris is None:
            return
        if self.cartella is None:
            self.cartella = ml.cartella_risultati()
        d, ris, cartella = self.d, self.ris, self.cartella

        def fine(file):
            self.avvisa(f"scheda salvata: {len(file)} file in {cartella.name}")
            if not self.autotest:
                self.f.messaggio("Scheda salvata", "Ho salvato:\n" + "\n".join(str(p) for p in file))
        self.lavoro_scheda = self.fc.Lavoro(self.f, lambda avvisa, fermo: ml.salva_scheda(d, ris, cartella), al_termine=fine,
                                            al_errore=lambda t: self._errore("Scheda non salvata", t),
                                            al_messaggio=self.avvisa, pulsanti=[self.b_scheda])

    def apri_cartella(self):
        p = self.cartella or ml.RISULTATI
        p.mkdir(parents=True, exist_ok=True)
        if not self.fc.apri_con_sistema(p):
            self.f.messaggio("Cartella dei risultati", str(p))

    def avvia(self):
        self.f.avvia()


# =========================================================================== utilità
def risorsa(nome):
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, nome)


def apri_nel_browser(pagina, schermo_intero=False, modo="", viaggio=""):
    """Chromium/Chrome in modalità app (finestra senza barre), altrimenti Firefox, altrimenti xdg-open."""
    import subprocess
    try:
        import finestra_comune as fc
        env = fc.ambiente_esterno()
    except Exception:  # noqa: BLE001
        env = dict(os.environ)
        if "LD_LIBRARY_PATH_ORIG" in env:
            env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
        elif getattr(sys, "frozen", False):
            env.pop("LD_LIBRARY_PATH", None)
    q = "&".join(x for x in (f"modo={modo}" if modo else "", f"viaggio={viaggio}" if viaggio else "") if x)
    url = Path(pagina).resolve().as_uri() + (f"?{q}" if q else "")
    for prog in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        if shutil.which(prog):
            arg = [prog, f"--app={url}", "--allow-file-access-from-files", "--autoplay-policy=no-user-gesture-required"]
            if schermo_intero:
                arg.insert(1, "--start-fullscreen")
            subprocess.Popen(arg, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    if shutil.which("firefox"):
        subprocess.Popen(["firefox", "--new-window", url], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    if shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", url], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    return False


# =========================================================================== senza finestra
def senza_finestra(args):
    import matplotlib
    matplotlib.use("Agg")
    d = ml.carica_tutto(args.dati or ml.DATI, print, rete=True, aggiorna=args.aggiorna)
    ris = ml.calcola_tutto(d, print)
    print(ml.testo_risultati(d, ris, "it"))
    if args.scheda:
        for p in ml.salva_scheda(d, ris, ml.cartella_risultati()):
            print("salvato:", p)
    if args.video or args.poster:
        cartella = ml.cartella_risultati()
        if args.poster:
            for p in ml.crea_poster(d, ris, cartella):
                print("salvato:", p)
        if args.video:
            try:
                import finestra_comune as fc
                env = fc.ambiente_esterno()
            except Exception:  # noqa: BLE001
                env = None
            print("salvato:", ml.crea_video(d, ris, cartella / "lampi_gamma_in_2_minuti.mp4", ambiente=env))
    if args.cielo or args.salvaschermo or args.viaggio:
        pagina, n, na = ml.prepara_pagina(d, ris, ml.DATI / "pagina", risorsa("cielo.html"))
        print(f"pagina: {pagina} ({n} lampi, {na} suoni)")
        apri_nel_browser(pagina, schermo_intero=args.salvaschermo, modo="salvaschermo" if args.salvaschermo else "",
                         viaggio=(args.viaggio or "").replace("bn", "").replace("GRB", ""))
    return 0


# =========================================================================== autotest
def _ha_audio_video(p):
    """True se il file ha una traccia video H.264 e una audio (ffprobe)."""
    import subprocess
    if not shutil.which("ffprobe"):
        return True
    try:
        import finestra_comune as fc
        env = fc.ambiente_esterno()
    except Exception:  # noqa: BLE001
        env = None
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True, env=env, timeout=60)
    return "h264,video" in r.stdout and "audio" in r.stdout


def autotest(scala=None, cartella_dati=None):
    print(f"=== AUTOTEST {NOME} {VERSIONE} – {time.strftime('%d/%m/%Y %H:%M:%S')}")
    import numpy as np
    import matplotlib
    print(f"Python {sys.version.split()[0]}, numpy {np.__version__}, matplotlib {matplotlib.__version__}")
    esiti = []
    print("--- 1. Calcoli (dati simulati)")
    ok, n = ml.autotest_motore()
    esiti.append(("calcoli su dati simulati", ok == n, f"{ok}/{n}"))
    temp = Path(tempfile.mkdtemp(prefix="lampi_autotest_"))
    ml.RISULTATI = temp
    print("--- 2. Finestra e dati veri")
    p = Programma(autotest=True, scala=scala, cartella_dati=cartella_dati)
    import finestra_comune as fc
    r = p.f.radice
    r.deiconify()

    def attendi(condizione, secondi, nome):
        fine = time.time() + secondi
        while time.time() < fine:
            r.update()
            if condizione():
                return True
            time.sleep(0.03)
        print(f"  NO   tempo scaduto: {nome}")
        return False
    if not attendi(lambda: p.ris is not None or p.errori, 300, "dati e calcoli") or p.ris is None:
        esiti.append(("dati e calcoli", False, "; ".join(p.errori)))
    else:
        esiti.append(("dati caricati", not p.d.fonti_mancanti, p.d.riassunto()[:200]))
        ok, n = ml.autotest_motore(p.d)
        esiti.append(("calcoli sui dati veri", ok == n, f"{ok}/{n}"))
        print(ml.testo_risultati(p.d, p.ris, "it"))
        for t in p.schede.tabs()[:len(p.grafici)]:
            p.schede.select(t)
            fc.aspetta(r, 0.8)
        nomi = [k for k, g in p.grafici.items() if g.disegnato_a is None]
        esiti.append(("tutti i grafici disegnati", not nomi, ", ".join(nomi)))
        # ogni lampo famoso: grafico e suono
        suoni = []
        for nome in list(NOMI_FAMOSI):
            p.t_lampo.set(nome)
            p._cambio_lampo(nome)
            fc.aspetta(r, 0.6)
            p.ultimo_wav = None
            p.ascolta()
            attendi(lambda: p.lavoro_suono is not None and not p.lavoro_suono.attivo, 120, f"suono {nome}")
            if p.ultimo_wav and p.ultimo_wav.exists() and p.ultimo_wav.stat().st_size > 400000:
                suoni.append(nome)
        esiti.append(("suoni dei lampi famosi", len(suoni) == len(NOMI_FAMOSI), f"{len(suoni)}/{len(NOMI_FAMOSI)}"))
        p.t_lampo.set(BASE["lampo"])
        p._cambio_lampo(BASE["lampo"])
        # scheda PDF
        p.salva_scheda()
        attendi(lambda: p.lavoro_scheda is not None and not p.lavoro_scheda.attivo, 180, "scheda")
        pdf = list(p.cartella.glob("*.pdf")) if p.cartella else []
        esiti.append(("scheda PDF + PNG + CSV", bool(pdf) and pdf[0].stat().st_size > 50000 and
                      len(list(p.cartella.glob("*.png"))) == 5 + len(p.d.famosi) and len(list(p.cartella.glob("*.csv"))) == 1,
                      f"{pdf[0].stat().st_size // 1024} kB" if pdf else "manca"))
        # poster e video (video corto: 8 s, per fare presto)
        p.crea_poster()
        attendi(lambda: p.lavoro_poster is not None and not p.lavoro_poster.attivo, 180, "poster")
        pp = p.ultimo_poster or []
        esiti.append(("poster A2 in inglese", len(pp) == 2 and all(x.exists() and x.stat().st_size > 200000 for x in pp),
                      ", ".join(f"{x.name} {x.stat().st_size // 1024} kB" for x in pp if x.exists())))
        if shutil.which("ffmpeg"):
            p.crea_video(secondi=8)
            attendi(lambda: p.lavoro_video is not None and not p.lavoro_video.attivo, 300, "video")
            v = p.ultimo_video
            esiti.append(("video MP4 con suono (prova da 8 s)", bool(v) and v.exists() and v.stat().st_size > 100000 and
                          _ha_audio_video(v), f"{v.stat().st_size // 1024} kB" if v and v.exists() else "manca"))
        else:
            esiti.append(("video MP4: manca ffmpeg (sudo apt install ffmpeg)", False, ""))
        # pagina del cielo (senza aprire il browser)
        p.apri_cielo(apri=False)
        attendi(lambda: p.lavoro_pagina is not None and not p.lavoro_pagina.attivo, 180, "pagina")
        js = p.pagina.parent / "dati_lampi.js" if p.pagina else None
        wavs = list((p.pagina.parent / "suoni").glob("*.wav")) if p.pagina else []
        esiti.append(("pagina «Il cielo che lampeggia»", bool(js) and js.exists() and js.stat().st_size > 150000 and
                      "DATI_LAMPI" in js.read_text("utf-8")[:400] and len(wavs) == len(p.d.famosi),
                      f"{js.stat().st_size // 1024} kB, {len(wavs)} suoni" if js and js.exists() else ""))
        # finestra a 100/150/200 % (regola 23c: davanti alle altre finestre)
        print("--- 3. Controllo della finestra (libreria comune)")
        p.schede.select(p.schede.tabs()[0])
        fc.aspetta(r, 0.5)
        try:
            r.attributes("-topmost", True)
            r.lift()
            r.focus_force()
        except Exception:  # noqa: BLE001
            pass
        controlli, problemi = fc.controlla_finestra(p.f)
        try:
            r.attributes("-topmost", False)
        except Exception:  # noqa: BLE001
            pass
        esiti.append(("finestra", not problemi, f"{controlli} controlli, {len(problemi)} problemi"))
    esiti.append(("nessun errore nella finestra", not p.errori, "; ".join(p.errori)[:300]))
    print("--- RIASSUNTO")
    for nome, ok, nota in esiti:
        print(f"  {'OK  ' if ok else 'NO  '} {nome}" + (f"  – {nota}" if nota else ""))
    tutti_ok = all(e[1] for e in esiti)
    print(f"{sum(e[1] for e in esiti)}/{len(esiti)} – " + ("AUTOTEST SUPERATO" if tutti_ok else "AUTOTEST NON SUPERATO"))
    try:
        p.f.chiudi()
    except Exception:  # noqa: BLE001
        pass
    return 0 if tutti_ok else 1


def main():
    ap = argparse.ArgumentParser(description=f"{NOME} {VERSIONE} – © 2026 Edoardo Battistel")
    ap.add_argument("--autotest", action="store_true")
    ap.add_argument("--scala", type=int, choices=(100, 125, 150, 175, 200))
    ap.add_argument("--cielo", action="store_true", help="prepara e apre la pagina animata, senza finestra")
    ap.add_argument("--salvaschermo", action="store_true", help="il cielo a tutto schermo senza riquadri")
    ap.add_argument("--scheda", action="store_true", help="scheda PDF + PNG + CSV, senza finestra")
    ap.add_argument("--video", action="store_true", help="video MP4 con suono, senza finestra")
    ap.add_argument("--poster", action="store_true", help="poster A2 in inglese, senza finestra")
    ap.add_argument("--viaggio", help="apre il viaggio verso un lampo (es. 080916009)")
    ap.add_argument("--aggiorna", action="store_true", help="riscarica catalogo e redshift (con --cielo/--scheda)")
    ap.add_argument("--dati", help="cartella dei dati (predefinita ~/Scrivania/Astronomia/Lampi_gamma)")
    args = ap.parse_args()
    scala = args.scala / 100 if args.scala else None
    if args.autotest:
        try:
            return autotest(scala, args.dati)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            print("AUTOTEST NON SUPERATO (eccezione)")
            return 1
    if args.cielo or args.scheda or args.salvaschermo or args.video or args.poster or args.viaggio:
        return senza_finestra(args)
    Programma(scala=scala, cartella_dati=args.dati).avvia()
    return 0


if __name__ == "__main__":
    sys.exit(main())
