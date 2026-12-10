# Il cielo dei lampi gamma 1.2

I lampi gamma registrati dal Gamma-ray Burst Monitor del telescopio spaziale Fermi dal 2008: guardarli arrivare, ascoltarli, capirli.
© 2026 Edoardo Battistel · licenza BSD-3

## Novità della 1.2 (8/12/2026)
- **Viaggio verso un lampo**: nella pagina, un clic su un lampo con la distanza (cornice gialla), il pulsante «Viaggio verso
  questo lampo» nel riquadro Ascolta, o «Viaggio verso il lampo» nella finestra. Si esce dalla Via Lattea e si vola in scala
  vera (distanza comovente, ΛCDM H₀ 67,7, Ωm 0,31) fino alla galassia del lampo, fra 1600 galassie inventate che diventano
  più giovani, piccole e azzurre con la distanza. Il riquadro dà la distanza, quanto tempo fa è partita la luce e l'età
  dell'universo allora; all'arrivo il lampo esplode con i due getti e, per i lampi famosi, suona la sua curva di luce.
  Esc torna al cielo; spazio = pausa. `cielo.html?viaggio=080916009` parte direttamente.
- **Video MP4 con suono** «18 anni di lampi gamma in 2 minuti» (1280×720, 30 fotogrammi/s, H.264 + AAC): tutti i lampi
  si accendono nell'ordine vero; ogni lampo è un rintocco su una scala pentatonica (corti acuti e brevi, lunghi gravi;
  volume dalla fluenza), i lampi famosi un accordo e una didascalia. Serve ffmpeg.
- **Poster A2 in inglese** (PDF per la stampa + PNG 150 dpi): il cielo con tutti i lampi, i numeri grandi, le due
  famiglie, l'energia, i lampi famosi.
- **Esposizione vera di Fermi**: dalla posizione del satellite (poshist) in 37 giorni campione (15 gennaio e 15 luglio di
  ogni anno) con la Terra (raggio + 100 km di atmosfera) e l'Anomalia del Sud Atlantico. I cieli casuali dell'isotropia
  seguono questa mappa quando ci sono almeno 8 giorni; nuova scheda «Esposizione» e pagina «exposure» nel PDF.
  La prima volta scarica ~330 MB, poi tiene solo le mappe (`esposizione/mappa_AAMMGG.npz`).

## Novità della 1.1 (8/12/2026)
- La pagina «Il cielo che lampeggia» si adatta alla misura vera della finestra (anche ~1380 × 670 punti, come sullo schermo
  ingrandito con il dock): i riquadri non si coprono più. I comandi stanno su una riga, la linea del tempo e la firma
  sopra i comandi, le colonne laterali finiscono sopra la linea del tempo, il riquadro «Ascolta» va nello spazio libero
  in basso e il cielo si sposta nella zona libera sopra di lui (il lampo che si ascolta resta visibile).
- Nella mappa l'ovale si mette nello spazio libero fra i riquadri senza finirci sotto; con «Riquadri» (o H) torna grande.
- Provata a 1100×620, 1280×600, 1380×670, 1600×900 e 1920×1000, in tutti gli stati (normale, elenco aperto,
  ascolto, mappa, senza riquadri): nessun riquadro sovrapposto o fuori dallo schermo.
- Calcoli, suoni e finestra uguali alla 1.0.

## Cosa fa
- **Il cielo che lampeggia** (pagina WebGL): il cielo intero con la Via Lattea, come globo 3D girevole o come mappa di Mollweide (pulsante «Mappa», tasto M). I 4436 lampi del catalogo GBM si accendono nell'ordine vero e nel punto vero in cui sono arrivati, con un lampo di luce e un'onda che si allarga: arancioni = lunghi (> 2 s, stelle giganti che crollano), azzurri = corti (< 2 s, stelle di neutroni che si fondono); grandezza = luce arrivata (fluenza); cornice gialla = distanza misurata. Riquadro con l'ultimo lampo (durata, tempo di viaggio della luce), scheda di ogni lampo al passaggio del mouse, suono facoltativo (una nota per lampo), velocità regolabile.
- **Ascolta** (nella pagina e nella finestra): le curve di luce vere di GRB 221009A (BOAT), 130427A, 080916C, 090510 e 170817A diventano suono: 8 bande di energia = 8 note di un accordo, volume = fotoni sopra il fondo. Nella pagina la curva si disegna mentre suona e il lampo pulsa sul cielo.
- **Calcoli** (risultati in inglese nella scheda PDF): due famiglie di durate (due gaussiane in log T90), durezza contro durata, isotropia (dipolo e quadrupolo contro cieli casuali), energia isotropa per i lampi con redshift (k-correzione 1 keV–10 MeV dal modello spettrale del catalogo, ΛCDM Planck 2018), confronto con i valori pubblicati.
- Frecce della tastiera: su/giù = avvicinarsi/allontanarsi, sinistra/destra = spostarsi di lato; spazio = pausa; H = nasconde i riquadri; M = globo/mappa; doppio clic = rotazione automatica. `cielo.html?modo=salvaschermo` = senza riquadri, ricomincia da sola.

## Uso
    python3 lampi_gamma.py                 finestra
    python3 lampi_gamma.py --autotest      prove dei calcoli e della finestra
    python3 lampi_gamma.py --cielo         solo la pagina animata (senza finestra)
    python3 lampi_gamma.py --salvaschermo  il cielo a tutto schermo
    python3 lampi_gamma.py --scheda        scheda PDF + PNG + CSV (senza finestra)
    python3 lampi_gamma.py --video         video MP4 «18 anni di lampi gamma in 2 minuti»
    python3 lampi_gamma.py --poster        poster A2 in inglese
    python3 lampi_gamma.py --viaggio 080916009   viaggio verso un lampo
    bash crea_eseguibile_ubuntu.sh         autotest, compilazione, installazione (menu e Scrivania)

I dati sono in `~/Scrivania/Astronomia/Lampi_gamma/` (catalogo, redshift, curve di luce): li prepara la prova di rete
(`../prova_rete/prova_rete_lampi_gamma.py`); il programma riscarica il catalogo se ha più di 7 giorni e la tabella dei redshift
se ha più di 30 giorni («Aggiorna i dati» lo fa subito). Il catalogo si legge senza astropy (VOTable binaria letta a mano).
Risultati in `~/Scrivania/Astronomia/Lampi_gamma/Risultati/<data>/`, la pagina in `~/Scrivania/Astronomia/Lampi_gamma/pagina/`.

## Dati (da citare)
- Fermi GBM Burst Catalog (HEASARC `fermigbrst`): von Kienlin et al. 2020, ApJ 893, 46; Gruber et al. 2014, ApJS 211, 12
- Fermi GBM: Meegan et al. 2009, ApJ 702, 791 – file pubblici CTIME/TTE dall'archivio HEASARC / Fermi Science Support Center
- Redshift: J. Greiner, tabella dei lampi localizzati, www.mpe.mpg.de/~jcg/grbgen.html
