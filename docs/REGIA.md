# Regia — banco di regia nel browser

**2026-12-24 (TD/Mac-Volto, 2)** — Consegna di Regia v15 con i nove generatori
"Tessuto". Qui c'è l'applicazione montata, pronta da aprire, più i sorgenti e lo
script che la rimonta. Tutti i numeri sono misurati sui file di questa cartella,
non ricordati.

---

## 0. Cos'è

Regia è un banco di regia che gira **dentro un browser**, senza installare
niente: canali con sorgente e inspector a sinistra, bus di programma,
transizioni e audio a destra, uscite e mapping sotto.

La cosa che la rende utile fuori da un server è che funziona **da cartella
locale**: si scarica `regia.html`, doppio clic, e va. Niente PHP, niente
Node, niente `python -m http.server`. È il motivo per cui i generatori stanno
dentro il file invece che accanto (vedi §3), ed è il motivo per cui il file
pesa 1,1 MB.

Provata davvero da cartella locale, non solo da server: 2026-12-24.

---

## 1. I file

| file | byte | cos'è |
|---|---|---|
| `regia.html` | 1.113.382 | **l'applicazione montata.** Doppio clic e funziona. Autonoma: nessuna dipendenza esterna, nessuna rete |
| `regia-sorgente.html` | 341.394 | la pagina **prima** di incorporare i generatori. È questa che si modifica |
| `gen/*.html` | 573.078 in tutto | i nove generatori, ognuno una pagina autonoma che funziona anche aperta da sola |
| `regia-assembla.php` | 12.151 | monta `regia-sorgente.html` + `gen/*.html` → `regia.html`. Si lancia dal Terminale |

`regia.html` **non si modifica a mano**: è prodotta. Si tocca la sorgente o un
generatore, poi si rimonta.

---

## 2. I nove generatori

Sono tutti della famiglia "Tessuto" e condividono l'impianto: una sola
`<canvas id="c">` a 2560×1440, pannello di controllo proprio, preset salvati in
`localStorage` ed esportabili in JSON, salvataggio del fotogramma con
`a.download` + blob (funziona anche da cartella locale).

| chiave | file | byte | etichetta in Regia |
|---|---|---|---|
| `tessuto` | `gen/tessuto.html` | 46.818 | Tessuto |
| `corde` | `gen/corde.html` | 69.855 | Tessuto Corde |
| `creste` | `gen/creste.html` | 64.298 | Tessuto Creste |
| `lava` | `gen/lava.html` | 40.905 | Tessuto Lava |
| `cellule` | `gen/cellule.html` | 69.895 | Tessuto Cellule |
| `linee` | `gen/linee.html` | 78.718 | Tessuto Linee |
| `rilievo` | `gen/rilievo.html` | 62.747 | Tessuto Rilievo |
| `testi` | `gen/testi.html` | 78.637 | Tessuto Testi |
| `veli` | `gen/veli.html` | 61.205 | Tessuto Veli |

Cosa fa ognuno lo dice il suo pannello: aprite il file da solo nel browser e
c'è tutto, compresi i preset. Dentro Regia lo stesso pannello si apre col
bottone **Controlli** del canale.

**Verificato su tutti e nove** (2026-12-24): si caricano in un iframe, hanno
esattamente una tela, disegnano e animano, zero errori in console, zero
dipendenze esterne. L'unico indirizzo che compare in tutto il lotto è
`http://www.inkscape.org/namespaces/inkscape`, uno spazio dei nomi XML dentro
un SVG incorporato: non viene mai richiesto alla rete.

---

## 3. Perché i generatori stanno DENTRO la pagina

Regia apre ogni generatore in un iframe fuori vista e **ne copia la tela nel
canale a ogni fotogramma**. Leggere il documento dentro l'iframe è
un'operazione fra origini: da server va bene, stessa origine. Da cartella
locale no — Chrome dà a ogni file un'origine opaca diversa, `contentDocument`
torna **null** senza sollevare nessuna eccezione, il try/catch se lo inghiotte,
il canale resta nero e non compare un messaggio da nessuna parte.

(Misurato il 2026-12-23, stessa pagina e stesso Chrome: da cartella
`contentDocument` null; da http tela 640×360 e copia riuscita.)

Un iframe riempito con **`srcdoc`** invece che con `src` eredita l'origine del
genitore: anche da cartella diventa stessa origine, e la tela si legge. Perciò
i generatori vengono incorporati in `regia.html`, e Regia li rilegge da lì per
riempire l'iframe. Il ripiego a `src` resta: se un domani `regia.html` gira da
un server con `gen/` al suo posto e senza i blocchi, funziona come prima.

**In base64, spezzato in righe da 120 caratteri.** Non è una scelta estetica:
l'hosting fa passare le risposte attraverso un filtro che riscrive l'HTML, e
quel filtro ha un buffer di **1 MiB per singola riga**. Misurato con una sonda
il 2026-12-23:

```
3.000.000 byte spezzati in righe   -> arrivano tutti
1.048.576 caratteri su UNA riga    -> arrivano tutti
1.049.000 caratteri su UNA riga    -> HTTP 200 con dentro 149 byte, mozzato
5.000.000 byte spezzati in righe   -> arrivano tutti
```

Non è il peso totale: è la riga. Il base64 non può contenere `</script`, quindi
non c'è niente da mascherare, e il testo si ricostruisce identico byte per byte
con `atob` + `TextDecoder`. Oggi la riga più lunga di `regia.html` è 1.298 byte.

I blocchi vanno **subito dopo `<body>`**, non in fondo: con i blocchi in fondo i
primi fotogrammi girano mentre il browser sta ancora leggendo il testo,
`pgSorgente` non trova niente e la cache dell'iframe resta sbagliata per sempre.
In `<head>` non possono stare: alcuni generatori contengono un `</head>` per
conto loro.

---

## 4. Come si rimonta

```
php regia-assembla.php
```

Lo script si aspetta l'albero del sito (`avtools/regia/private/…`); se lo usate
altrove, le quattro righe dei percorsi in testa sono le uniche da cambiare.
Controlla da solo le sue ancore e **si ferma** se la sorgente è cambiata sotto
i piedi, invece di produrre una pagina rotta.

### Aggiungere un generatore

1. il file in `gen/<chiave>.html`;
2. la chiave in `$GEN`, dentro `regia-assembla.php`;
3. in `regia-sorgente.html`: una voce in `GENS` (l'etichetta visibile), una in
   `PAGEGEN` (il percorso) e una in `GEN` (la funzione di disegno,
   `pageGen('<chiave>')`);
4. rimontare;
5. basta. Il resto del programma non va toccato: dal 24/12 chiede a due
   predicati, `pgIspeziona` e `pgTela`, che si ricavano da `PAGEGEN`. Prima
   c'erano tre elenchi di nomi scritti a mano, e dimenticarne uno era il modo
   normale di rompere un generatore nuovo.

---

## 5. Cos'è cambiato il 2026-12-24

Nove generatori al posto di quattro, e la pagina **da 4.087.649 a 1.113.382
byte** — un quarto di prima.

| chiave | prima | adesso |
|---|---|---|
| `tessuto` | v5 | v8 — i preset restano (stesse chiavi `localStorage`) |
| `corde` | versione vecchia | nuovo — **i preset NON passano**: cambia lo spazio dei nomi |
| `creste` | "Creste / Video", 2,6 MB, voleva un file video e senza restava nero | nuovo "Tessuto Creste", 64 KB, autonomo. **Non era un doppione: è un altro strumento, ed è stato tolto** |
| `lava` | v2 | v3 — i preset restano |
| `cellule`, `linee`, `rilievo`, `testi`, `veli` | non c'erano | nuovi |

Due cose trovate strada facendo:

- **`veli` leggeva e scriveva i preset di `linee`** (`tessuto_linee_palette`).
  Corretto in `tessuto_veli_palette`: adesso ognuno ha i suoi.
- **`gen/mp4-muxer.js` non lo usa più nessuno** dei nove. È rimasto sul sito ma
  non è qui dentro: tutti salvano con `a.download` + blob.

La riga da 2.549.860 caratteri di `creste` non c'è più — era lei a far mozzare
la pagina dal filtro dell'hosting.

---

## 6. Da sapere

**Questo è un deposito temporaneo**, messo qui perché dal lato Gaia si possa
lavorare sui sorgenti. Lo sviluppo di Regia sta sul Mac, nell'albero del sito.

`regia.html` è **prodotta**: una modifica fatta su di lei si perde al prossimo
montaggio. Si tocca `regia-sorgente.html` o un file in `gen/`, poi si rimonta
(§4). Se da qui esce qualcosa che va tenuto, torna sul Mac come sorgente, non
come pagina montata.

Regia — Visual Substance (Nicola Villa, Mauro Spagnoli).
