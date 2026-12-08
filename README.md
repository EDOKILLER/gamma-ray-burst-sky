# The Gamma-Ray Burst Sky

*Il cielo dei lampi gamma* · version 1.2 (2026-12-08) · © 2026 Edoardo Battistel · BSD 3-Clause

<img src="lampi_gamma.png" width="128" align="right" alt="icon">

Watch, listen to and understand the **gamma-ray bursts** detected by the Fermi Gamma-ray Burst Monitor (GBM) since July 2008 –
4436 bursts up to December 2026.

- **The flashing sky** – an animated WebGL page: the whole sky with the Milky Way, as a rotating 3D globe or a Mollweide map.
  Every burst lights up in its true order and position, with a flash and an expanding ring: orange = long bursts (> 2 s,
  collapsing massive stars), blue = short bursts (< 2 s, merging neutron stars); size = fluence; yellow ring = known redshift.
  Optional sound (one note per burst), adjustable speed, screensaver mode.
- **Listen to a burst** – real Fermi GBM light curves (TTE photon events or CTIME) turned into sound: 8 energy bands = 8 notes
  of a chord, loudness = photons above background. Album: GRB 221009A (the "BOAT"), GRB 130427A, GRB 080916C, GRB 090510 and
  GRB 170817A (the burst that followed the gravitational wave GW170817). The light curve is drawn while it plays and the burst
  pulses on the sky.
- **Analysis** (English PDF/PNG report + CSV): two-component log-normal fit of T90, hardness vs duration, isotropy
  (dipole and quadrupole against random skies), isotropic energy for bursts with redshift (k-corrected to 1 keV–10 MeV).
- **Voyage to a burst** – click a burst with known redshift: fly out of the Milky Way and travel, at true comoving
  distance (flat ΛCDM), to its host galaxy among thousands of illustrative galaxies that get younger and bluer with distance.
  The panel shows the distance, how long ago the light left and the age of the Universe at that time; on arrival the burst
  explodes with its two jets.
- **Video** – an MP4 with sound, "18 years of gamma-ray bursts in 2 minutes": every burst lights up in order with a chime
  (high and short for short bursts, low for long ones, louder when brighter). Needs ffmpeg.
- **Poster** – an A2 poster in English (PDF for print + PNG).
- Desktop window in Italian (Tk, adjustable text size 100–200 %), built with a shared window library.

![The flashing sky, map view](docs/img/sky_map.png)

![Listening to GRB 090510](docs/img/listening.png)

**New in 1.2:** voyage to a burst, MP4 video with sound, A2 English poster, and the **real Fermi GBM exposure**: the
spacecraft position files (poshist) of 37 sample days (15 January and 15 July of every year) give the time each sky direction
was visible (Earth occultation with a 100 km atmosphere, South Atlantic Anomaly off-time; GBM live 86.8 % of the time); the
random skies of the isotropy test now follow this exposure map.

<img src="docs/img/voyage.png" width="49%"> <img src="docs/img/voyage_arrival.png" width="49%">

<img src="docs/img/poster.png" width="300" align="right" alt="poster">

**New in 1.1:** the page lays itself out for the real window size (tested from 1100 × 620 to 1920 × 1000 CSS pixels, including a 1380 × 670 window on a scaled laptop screen): no panel covers another, the controls stay on one line, the sky moves into the free area above the listening panel, and the map ellipse shrinks to fit between the side panels (press H for the full-size map).

## Results with the real data (catalog of 4 December 2026)

| Quantity | This program | Literature |
|---|---|---|
| Bursts in the GBM catalog | 4436 (747 with T90 < 2 s, 16.8 %) | |
| Short / long peaks of T90 | 0.94 s (23 %) / 27 s (77 %), ΔBIC = 936 | ~0.5–1 s / ~25–30 s |
| Isotropy vs. Fermi exposure (galactic centre / plane) | +1.0 σ / +1.5 σ (dipole 0.012, expected 0.020 ± 0.008) | isotropic (BATSE, GBM) |
| Polar excess ⟨sin² δ⟩ − 1/3 | +0.0137 (+3.0 σ vs. uniform sky) | exposure model predicts +0.0274 ± 0.0047 |
| Bursts with redshift (Greiner table) | 254 | |
| E_iso GRB 170817A | 6.3 × 10⁴⁶ erg | 5.35 × 10⁴⁶ (Goldstein et al. 2017) |
| E_iso GRB 130427A | 1.2 × 10⁵⁴ erg | 8.1 × 10⁵³ (Maselli et al. 2014) |
| E_iso GRB 221009A | 3.2 × 10⁵⁴ erg | ~1 × 10⁵⁵ (catalog fluence underestimated: detector saturation) |

<img src="docs/img/durations.png" width="49%"> <img src="docs/img/energy.png" width="49%">

## Quick start (Ubuntu)

    git clone https://github.com/EDOKILLER/gamma-ray-burst-sky.git
    cd gamma-ray-burst-sky
    python3 lampi_gamma.py --cielo          # downloads catalog, redshifts and light curves, opens the sky
    python3 lampi_gamma.py                  # desktop window
    python3 lampi_gamma.py --scheda         # PDF/PNG/CSV report
    python3 lampi_gamma.py --video          # MP4 "18 years in 2 minutes" (needs ffmpeg)
    python3 lampi_gamma.py --poster         # A2 poster in English
    python3 lampi_gamma.py --viaggio 080916009   # voyage to GRB 080916C
    python3 lampi_gamma.py --autotest       # tests (needs the data folder)
    bash crea_eseguibile_ubuntu.sh          # PyInstaller build and menu entry

Requirements: Python 3, numpy, matplotlib, Pillow, Tk; Chromium/Chrome or Firefox for the page. **No astropy needed**: the
binary VOTable of the catalog and the GBM FITS files are read by small built-in readers (`motore_lampi.leggi_votable`,
`fits_mini.py`). Data go to `~/Scrivania/Astronomia/Lampi_gamma/` (`--dati` to change it); the catalog is refreshed when older
than 7 days. Keys in the page: arrows = move closer/farther and sideways, space = pause, M = globe/map, H = hide panels.

## Limitations (version 1.2)
- The exposure model includes only Earth occultation and the SAA, not the direction-dependent sensitivity of the NaI
  detectors or the trigger threshold: it predicts twice the polar excess actually seen (3 σ), so it is too simple.
- The galaxies in the voyage are illustrative (procedural, drawn larger with distance so the flight stays full); the
  distances, look-back times and ages are computed.
- Bursts are called short/long only by T90 (GRB 170817A, T90 = 2.05 s, falls just on the "long" side).
- E_iso uses the catalog fluence (10–1000 keV) and best-fit spectral model; LAT (GeV) emission is not included.

## Data and credits
- Fermi GBM Burst Catalog (HEASARC table `fermigbrst`): von Kienlin et al. 2020, ApJ 893, 46; Gruber et al. 2014, ApJS 211, 12.
- Fermi GBM: Meegan et al. 2009, ApJ 702, 791 – public CTIME/TTE files from HEASARC / Fermi Science Support Center.
- GRB redshifts: J. Greiner, table of localized GRBs, https://www.mpe.mpg.de/~jcg/grbgen.html
- Cosmology: flat ΛCDM, H0 = 67.7 km/s/Mpc, Ωm = 0.31 (Planck 2018).

No data files are included in this repository: the program downloads them from the archives.

## License
BSD 3-Clause – see [LICENSE](LICENSE). Italian notes: [LEGGIMI.md](LEGGIMI.md).
