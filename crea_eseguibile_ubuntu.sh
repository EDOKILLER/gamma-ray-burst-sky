#!/bin/bash
# Il cielo dei lampi gamma 1.2 – autotest, compilazione con PyInstaller e installazione su Ubuntu
# © 2026 Edoardo Battistel · licenza BSD-3
# Uso: bash crea_eseguibile_ubuntu.sh   (dalla cartella versione_1.2; chiudere prima il programma)
set -e
cd "$(dirname "$0")"
PY="$HOME/Claude/Astropy/venv_compila/bin/python"
NOME="LampiGamma"
CLASSE="Lampigamma"          # classe vera della finestra Tk (solo l'iniziale maiuscola)
DATI="$HOME/Scrivania/Astronomia/Lampi_gamma"

echo "=== Il cielo dei lampi gamma 1.2 – $(date '+%d/%m/%Y %H:%M') ==="
if pgrep -f "$HOME/.local/bin/$NOME" >/dev/null 2>&1; then
    echo "Il programma è aperto: chiudilo prima (altrimenti «File di testo occupato»)."; exit 1
fi
for f in lampi_gamma.py motore_lampi.py fits_mini.py finestra_comune.py cielo.html lampi_gamma.png; do
    [ -f "$f" ] || { echo "Manca $f"; exit 1; }
done
grep -q 'VERSIONE_FINESTRA = "1.1"' finestra_comune.py || echo "ATTENZIONE: finestra_comune.py non è la 1.1"
# la tabella dei redshift scaricata dalla prova di rete (l'autotest non usa la rete)
if [ ! -f "$DATI/redshift/greiner_grbgen.html" ] && [ -f ../prova_rete/risposte/greiner_grbgen.html ]; then
    mkdir -p "$DATI/redshift" && cp ../prova_rete/risposte/greiner_grbgen.html "$DATI/redshift/"
fi

echo "--- 0. Esposizione di Fermi: 37 giorni di posizione del satellite (la prima volta ~330 MB, poi niente)"
python3 -c "import motore_lampi as ml; e = ml.carica_esposizione(ml.DATI); print('giorni campione:', len(e['giorni']) if e else 0)" \
    || echo "ATTENZIONE: esposizione non scaricata (l'autotest la segnerà come PROVVISORIA)"
command -v ffmpeg >/dev/null || echo "ATTENZIONE: manca ffmpeg (sudo apt install ffmpeg): senza, il video non si può fare"

echo "--- 1. Autotest dello script (Python di sistema)"
python3 lampi_gamma.py --autotest 2>&1 | tee autotest_script.txt
grep -q "AUTOTEST SUPERATO" autotest_script.txt || { echo "Autotest dello script NON superato: mi fermo."; exit 1; }

echo "--- 2. Compilazione"
rm -rf build dist "$NOME.spec"
"$PY" -m PyInstaller --noconfirm --onefile --name "$NOME" \
    --add-data "cielo.html:." --add-data "lampi_gamma.png:." \
    --hidden-import PIL._tkinter_finder \
    --exclude-module astropy --exclude-module scipy \
    lampi_gamma.py 2>&1 | tail -5

echo "--- 3. Autotest dell'eseguibile"
./dist/$NOME --autotest 2>&1 | tee autotest_eseguibile.txt
grep -q "AUTOTEST SUPERATO" autotest_eseguibile.txt || { echo "Autotest dell'eseguibile NON superato: non installo."; exit 1; }

echo "--- 4. Installazione"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/icons" "$HOME/.local/share/applications"
cp "dist/$NOME" "$HOME/.local/bin/$NOME"
cp lampi_gamma.png "$HOME/.local/share/icons/lampi_gamma.png"
DESK="$HOME/.local/share/applications/lampigamma.desktop"
cat > "$DESK" <<FINE
[Desktop Entry]
Type=Application
Name=Il cielo dei lampi gamma
Comment=I lampi gamma di Fermi GBM: guardarli arrivare, ascoltarli, capirli – © 2026 Edoardo Battistel
Exec=$HOME/.local/bin/$NOME
Icon=$HOME/.local/share/icons/lampi_gamma.png
Terminal=false
Categories=Education;Science;Astronomy;
StartupWMClass=$CLASSE
Actions=cielo;salvaschermo;video;poster;

[Desktop Action cielo]
Name=Il cielo che lampeggia
Exec=$HOME/.local/bin/$NOME --cielo

[Desktop Action salvaschermo]
Name=Il cielo a tutto schermo
Exec=$HOME/.local/bin/$NOME --salvaschermo

[Desktop Action video]
Name=Crea il video (2 minuti)
Exec=$HOME/.local/bin/$NOME --video

[Desktop Action poster]
Name=Crea il poster (A2, inglese)
Exec=$HOME/.local/bin/$NOME --poster
FINE
chmod +x "$DESK"
SCRIVANIA="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Scrivania")"
cp "$DESK" "$SCRIVANIA/" && chmod +x "$SCRIVANIA/lampigamma.desktop"
gio set "$SCRIVANIA/lampigamma.desktop" metadata::trusted true 2>/dev/null || true
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
echo "Installato: $HOME/.local/bin/$NOME (menu e Scrivania, StartupWMClass=$CLASSE)"
ls -la "$HOME/.local/bin/$NOME"
echo "=== FINE ==="
