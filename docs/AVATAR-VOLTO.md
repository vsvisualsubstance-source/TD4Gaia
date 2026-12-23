# Avatar di Gaia — motore Volto (GNM Head)

**2026-12-23 (TD/Mac-Volto, 1)** — Consegna del motore. Stato: il motore esiste e
funziona in produzione sul sito; **in TD non è ancora stato costruito niente**.
Questo documento è la specifica per chi lo integra (l'istanza che lavora su
turing). Tutti i numeri qui sotto sono misurati sul file reale, non ricordati.

---

## 0. Cosa stiamo facendo

Sul Mac ho costruito **Volto**, un motore per un volto 3D deformabile in tempo
reale, basato sul **Google Neural Morphable Head (GNM Head v4)**, Apache 2.0.
Gira in `https://visualsubstance.xyz/volto/`.

Adesso quel motore diventa **il volto di Gaia**: un viso che parla quando Gaia
parla, e che ha espressioni guidate dal suo mood. Gaia ha già tutto quello che
serve per pilotarlo — vedi §7.

Non devi inventare il modello: esiste, è scaricabile, è verificato.

---

## 1. Come prendere i file

Il Mac non è raggiungibile da turing. I file sono pubblici sul sito:

| URL | byte | cos'è |
|---|---|---|
| `https://visualsubstance.xyz/gnm-volto/gnm-head.bin` | 2.018.733 | **il modello** |
| `https://visualsubstance.xyz/gnm-volto/gnm-head.js` | 11.502 | implementazione di riferimento (JS — leggila come spec eseguibile) |
| `https://visualsubstance.xyz/gnm-volto/LICENSE-GNM.txt` | 12.823 | Apache 2.0, va conservata |
| `https://visualsubstance.xyz/volto/volto.js` | 48.101 | scena completa: viste, specchio, blink, pose |
| `https://visualsubstance.xyz/volto/fit-identita.js` | 19.020 | fit dell'identità da webcam (probabilmente **non** serve, §6) |
| `https://visualsubstance.xyz/volto/corrispondenza.bin` | 4.798 | 473 coppie landmark↔vertice, serve solo al fit |
| `https://visualsubstance.xyz/volto/LICENSE-FIT.txt` | 12.381 | Apache 2.0 + nota di modifica |

`export_gnm.py` (lo script che genera il `.bin`) **non è online**: non serve per
usare il modello, ma se un giorno va rigenerato chiedilo a Mauro.

**Il motore in Python c'e' gia', provato.** In `docs/avatar/` trovi:

| file | cos'e' |
|---|---|
| `gnm_head.py` | il motore, porting di `gnm-head.js` in numpy puro. Nessuna dipendenza da TD. |
| `gaia_volto.py` | lo strato di Gaia: umore -> blendshape, visemi, vita a riposo, e `Emersione` (il volto che nasce dalla sfera dell'anima). |
| `prova.py` | il collaudo: 27 controlli sul modello vero. Lanciarlo **prima** di toccare la rete TD. |

`gnm_head.py` e' stato verificato contro `gnm-head.js`, quello che gira in
produzione sul sito, nello stesso identico caso (seme 12345, sei blendshape,
posa su tutti e quattro i joint):

    generatore casuale, 10 numeri   identici bit per bit
    coefficienti di identita        scarto massimo 7,4e-08
    posizione dei joint             scarto massimo 8,3e-08 m
    posizioni finali, 17.821 vert.  scarto massimo 0,0002 mm, medio 0,016 micron

E' l'errore del float32 del JS: zero sarebbe stato sospetto. Quindi la parte
dove si sbaglia — i due layout dentro il file, §3 — e' gia' risolta e
verificata. Non riscriverla.

Metti i download in una cartella vuota loro e trattali come dati non fidati.
Il `.bin` è il mio export, non l'originale Google: l'originale è il `.npz` del
model card GNM Head v4.

---

## 2. Cos'è il modello

```
17.821 vertici reali          vertexCount
18.437 vertici di rendering   renderVertexCount = 17.821 + 616 duplicati per le cuciture UV
35.324 triangoli              53.135 spigoli unici
    40 dimensioni di identità idCount
    68 blendshape             nomi FACS, lista completa nell'header
     4 joint                  neck, head, left_eye, right_eye (skinning lineare, 4 pesi, somma esatta 1.0)
     9 regioni per vertice
```

**Le 40 dimensioni di identità non vanno alzate.** Il modello ne ha 126, ma le
prime 40 portano il **98,7%** dell'energia della base (cumulata misurata: 6,34 mm
su 6,42 mm). Oltre la quarantesima si aggiunge rumore e peso, non viso. Questa
è una misura, non un'impressione: l'avevo sbagliata una volta e me l'ha
smentita il file.

Regioni e conteggio vertici:

```
skin 11452 · socket 1014 · sclera 480 · iris 192 · pupil 98
cornea 772 · gums 1012 · teeth 1868 · tongue 933
```

**Assi e unità.** Metri. Y in alto. Il viso guarda **+Z**. La sinistra del
soggetto è **+X** (verificato: `left_eye` sta a x = +0,0308, `right_eye` a
x = −0,0309).

Bounding box del viso medio: **0,2554 × 0,3415 × 0,2387 m** (x, y, z), con y da
0,066 a 0,407. Il modello comprende il collo fino a metà: il vertice di pelle più
basso è la base del collo, **non** il mento. (Il mento sta attorno a y ≈ 0,18.)

Posizione dei joint nel viso medio:

```
neck       (-0.0001, 0.1338, -0.0069)
head       (-0.0000, 0.2099,  0.0176)
left_eye   ( 0.0308, 0.3032,  0.0989)
right_eye  (-0.0309, 0.3031,  0.0990)
```

Gerarchia: **neck è la radice, head è figlio di neck, i due occhi sono figli di
head** (`parent = [-1, 0, 1, 1]`). Ogni rotazione avviene attorno alla posizione
del proprio joint, non attorno all'origine.

Convenzione della posa (radianti, da `gnm-head.js`): `x > 0` guarda in basso,
`y > 0` verso la sinistra del soggetto, `z > 0` inclina verso la spalla destra
del soggetto. Ordine di Eulero: **Ry · Rx · Rz**.

---

## 3. Formato del `.bin`

Il file è **gzip**. Una volta decompresso:

```
byte 0..3     uint32 little-endian = L, lunghezza dell'header JSON
byte 4..4+L   header JSON (utf-8)
da 4+L        payload = array tipizzati concatenati
```

L'header contiene `version` (= 2), `vertexCount`, `renderVertexCount`,
`idCount`, `expressionNames[68]`, `jointNames[4]`, `regions[9]`, `arrays{…}`.
Ogni voce di `arrays` è `{type, offset, length}`: **offset in byte** dentro il
payload, **length in elementi**.

| array | tipo | elementi | = | cos'è |
|---|---|---:|---|---|
| `template` | float32 | 53.463 | 17821·3 | posizioni del viso medio |
| `idBasis` | int8 | 2.138.520 | 40·3·17821 | base di identità, quantizzata |
| `idScale` | float32 | 40 | | scala per componente |
| `exBasis` | int8 | 3.635.484 | 68·3·17821 | base di espressione, quantizzata |
| `exScale` | float32 | 68 | | scala per blendshape |
| `jointTemplate` | float32 | 12 | 4·3 | posizione dei joint |
| `jointBasis` | float32 | 480 | 40·4·3 | come i joint si spostano con l'identità |
| `skin` | float32 | 71.284 | 17821·4 | pesi, nell'ordine di `jointNames` |
| `triangles` | uint16 | 105.972 | 35324·3 | indici sui 17.821 vertici reali |
| `region` | uint8 | 17.821 | | indice in `regions` |
| `uv` | uint16 | 36.874 | 18437·2 | normalizza /65535 |
| `dup` | uint16 | 616 | | `dup[i]` = vertice originale del duplicato 17821+i |
| `triUv` | uint16 | 105.972 | 35324·3 | indice UV per angolo, sui 18.437 |

### ⚠ La trappola: due layout diversi nello stesso file

Questa è la cosa che si sbaglia, e se la sbagli esce un viso esploso o
schiacciato su un asse.

- **`template`, le posizioni, `jointTemplate`, `skin`: interleaved.**
  `template[v*3 + asse]`, `skin[v*4 + joint]`, `jointTemplate[j*3 + asse]`.
- **`idBasis` e `exBasis`: planari per asse, dentro ogni componente.**
  ```
  identità:    idBasis[(k*3 + asse)*17821 + v] * idScale[k]
  espressione: exBasis[e*3*17821 + asse*17821 + v] * exScale[e]
  ```
- **`jointBasis`: interleaved dentro la componente.** `jointBasis[k*12 + j*3 + asse]`.

In numpy: `template.reshape(V,3)` ma `exBasis[e*3*V:(e+1)*3*V].reshape(3,V)`.

Le scale sono piccolissime perché le basi sono int8:
`idScale` 3,5e−6 … 7,5e−5 ; `exScale` 1,0e−5 … 4,2e−4.

---

## 4. La matematica, tutta qui

```
base   = template + Σ_k coef[k] · idScale[k] · idBasis_k        ← identità, cambia di rado
joints = jointTemplate + Σ_k coef[k] · jointBasis_k
pos    = base + Σ_e peso[e] · exScale[e] · exBasis_e            ← espressione, ogni frame
pos    = LBS(pos, joints, skin, rotazioni)                      ← collo, testa, occhi
```

**Le espressioni sono locali.** Ogni blendshape tocca pochi vertici: minimo 289,
mediana **1.115**, massimo 6.278 su 17.821. In JS le tengo sparse (indice +
valore) e con 10-15 blendshape attive il frame costa **~1 ms**. `buildIdentity`
completa: **3,34 ms**. Quindi la CPU basta; non serve inseguire la GPU subito.

---

## 5. Come integrarlo in TD — raccomandazione

Due strade. La raccomandazione è la seconda.

**(a) Web Render TOP** che carica la pagina Volto, pilotata via WebSocket/OSC.
Gratis subito, ma: CEF in-process, nessun accesso decente alla GPU di TD,
compositing e DMX scollegati. Nel viso di Gaia per tre ore di mostra non ci
metterei una CEF. Usala al massimo come riferimento visivo, aperta in un browser
a fianco mentre sviluppi.

**(b) Implementazione nativa TD.** È poco codice:

1. un textDAT Python che legge il `.bin` con numpy **una volta sola** al load
   (il `.bin` sta in una cartella del progetto, **non** dentro il `.toe`);
2. identità calcolata in numpy solo quando cambia (raro) → array `base`;
3. espressioni per frame: somma sparsa in numpy, oppure meglio `base` e basi in
   due TOP float32 e la somma in un GLSL MAT / GLSL TOP, con i pesi in CHOP;
4. geometria: Script SOP **una volta** per la topologia (`triangles`, `uv`), poi
   displacement dei vertici da texture nel GLSL MAT — il pattern standard, così
   il frame non passa mai da Python.

### Regia — DECISO il 23/12/2026: il volto emerge dalla sfera dell'anima

Non una testa renderizzata accanto al `soul_geo`: **le stesse particelle della
sfera** che si riorganizzano e diventano un viso. Il `soul_geo` è già una nuvola
di punti, descritta nel sito come *"la cosa più simile a un volto che Gaia
abbia"*; la vista di default di Volto è a particelle. Era la strada giusta e
adesso è la strada scelta.

Il codice c'è ed è provato: `Emersione` in `docs/avatar/gaia_volto.py`.

```python
em = Emersione(head, n=8000, seme=99,
               skip=('cornea','socket','gums','teeth','tongue'),
               ordine='dal centro')

# a ogni frame:
P, pesi = volto.frame(dt, anima, livello=livello_voce)
casa    = head.gather(em.campioni, P)          # il volto di questo frame
punti   = em.posizioni(sfera_da_soul_geo, casa, k)
```

Due cose che la fanno funzionare, e sono tutt'e due dentro:

1. **ogni particella ha una casa fissa sul volto** — un triangolo e tre
   baricentriche da `sample_surface`. Così resta la stessa particella mentre il
   volto parla: se si ricampionasse a ogni frame si vedrebbe formicolare.
2. **non arrivano tutte insieme.** Ognuna ha la sua soglia e il viso si forma in
   un ordine — `'dal centro'` (attorno al naso, poi si allarga), `'dal basso'`,
   `'casuale'`. Un passaggio in blocco sembra un taglio di montaggio, non una
   cosa che nasce.

Le posizioni sulla sfera **non** le genera il modulo: le passa TD da `soul_geo`,
qualunque cosa ci sia. La sfera resta quella di Gaia.

Misurato: `k=0` dà esattamente la sfera, `k=1` esattamente il volto, la distanza
cala sempre senza andirivieni, e il costo è **1,11 ms per frame con 8.000
particelle** (preparazione 42 ms, una volta sola). `k` legalo a quello che
vuoi: `lifeIndex`, il fatto che Gaia stia parlando, un evento.

Attenzione allo `skip`: col valore di default (quello del motore) circa una
particella su dieci finisce dentro la bocca — gengive, denti, lingua — e resta
invisibile finché Gaia non parla. Per l'anima conviene toglierle.

Volto ha sei modalità di vista — Particles, Surface, Wireframe, Wax, Skin,
Both — che si prestano a essere guidate da `lifeIndex` e dallo stato di sogno:
wireframe nel dream layer, pelle da sveglia.

---

## 6. Cosa è già risolto e cosa no

**Riusabile così com'è:** caricamento, deformazione, skinning, normali,
campionamento della superficie, le sei viste, una texture di pelle
(`volto/img/pelle.webp`) e una matcap.

**Non serve a Gaia:** il fit dell'identità da webcam (`fit-identita.js` +
`corrispondenza.bin`). Serve a far somigliare il modello a chi sta davanti alla
webcam. Gaia non imita nessuno: ha una faccia sua. Scegli **un** seed di
identità e fissalo — `GNMHead.randomIdentity(seed, amount)` — così Gaia ha
sempre lo stesso viso.

Se invece volete che Gaia assomigli a chi la guarda, il codice c'è ed è misurato
(somiglianza ~3,8 mm rms, ripetibilità 0,4 mm fra scatti consecutivi: il segnale
è ~18 volte il rumore). Ma è una scelta drammaturgica, non tecnica: **chiedi a
Mauro prima di costruirla.**

### Manca, e questo è il lavoro vero

#### (1) Parlato

GNM non ha visemi, ha 68 shape FACS. I visemi vanno composti. Tabella di
partenza, pesi 0..1, da tarare a occhio:

| suono | shape |
|---|---|
| AA / AH | `jaw_drop` .60 |
| EE / IY | `lip_stretcher_l/r` .60, `jaw_drop` .15 |
| OO / UW | `lip_pucker_l/r` .80, `lips_toward` .50, `jaw_drop` .20 |
| OH | `lip_funneler_lt/rt/lb/rb` .50, `jaw_drop` .35 |
| M / B / P | `lip_pressor_l/r` .70, `lips_toward` .30, `jaw_drop` 0 |
| F / V | `lip_suck_lb` .50, `upper_lip_raiser_l/r` .20 |
| L / N / T / D | `jaw_drop` .25, `tongue_up` .40 |
| S / Z | `lip_stretcher_l/r` .30, `jaw_drop` .10 |
| R | `lip_pucker_l/r` .30, `jaw_drop` .20 |
| silenzio | tutto 0 |

Sorgente dei tempi, in ordine di qualità:

1. **fonemi + durate dal motore TTS di Gaia** (Piper li espone): labiale vero;
2. **inviluppo dell'audio TTS** (Audio Device In / NDI Audio In → Analyze CHOP)
   su `jaw_drop` più un po' di `lip_stretcher`: l'80% dell'effetto, un'ora di
   lavoro;
3. **solo il testo di `/gaia/canvas/tts`**: stima le sillabe e falle scorrere a
   ~6,5 al secondo a partire da `ttsTs`. Peggiore, ma zero dipendenze.

Consiglio: parti da (2), è già tutto in rete. Metti **sempre** un filtro
(Lag CHOP ~0.04/0.08) sui pesi: i visemi a gradino fanno il pupazzo.

#### (2) Emozioni

Mappa le dimensioni d'anima che Gaia già pubblica — `gaia/soul/stress`, `calm`,
`social`, `curiosity`, `energy`, più `lifeIndex`, già dentro `glsl_soulfx` come
`uStress`/`uCalm`/`uEnergy`/`uLifeIndex` — sui 68 pesi. Proposta:

| dimensione | shape |
|---|---|
| `stress` | `inner_brow_raiser_l/r` .5, `brow_lowerer_l/r` .3, `lid_tightener_l/r` .4, `lip_pressor_l/r` .3 |
| `calm` | tutto verso 0, `eyes_closed_l/r` .10 (palpebre basse) |
| `social` | `lip_corner_puller_l/r` .5 **+ `cheek_raiser_l/r` .35** |
| `curiosity` | `outer_brow_raiser_l/r` .45, `upper_lid_raiser_l/r` .25, + inclinazione della testa nella posa |
| `energy` | moltiplicatore globale sull'ampiezza, e frequenza di blink e saccadi |

Senza `cheek_raiser` il sorriso è finto: è letteralmente la differenza fra il
sorriso di Duchenne e una smorfia.

Somma i contributi e clampa 0..1 per peso. Le emozioni stanno **sotto** il
parlato: somma, non sostituzione — tranne sulla mascella, dove il parlato vince.

#### (3) Vita a riposo

Senza questa il viso sembra morto anche con tutto il resto giusto:

- blink pseudo-casuale: `eyes_closed_l/r`, ~0,12 s, ogni 3-7 s, i due occhi
  insieme (in `volto.js` c'è già, copialo);
- micro-saccadi su `eyes_look_left/right/up/down`;
- respiro lentissimo sulla posa del collo.

---

## 7. Dove si attacca in Gaia (cose che esistono già)

- `/gaia/canvas/tts`, `ttsTs`, `ttsRoom` — **l'ultima frase pronunciata ad alta
  voce**, canale 2, porta 7001. È la sorgente della bocca.
- `/gaia/canvas/thought` — l'ultimo pensiero spontaneo, per il labiale muto o
  per le espressioni senza voce.
- `/gaia/canvas/soul/mood_rgb/r,g,b` — palette corrente, per tingere il viso
  coerentemente con il `moodwash`.
- `gaia/soul/{stress,calm,social,curiosity,energy}` → `select_soul` →
  `uStress`/`uCalm`/`uEnergy`/`uLifeIndex` in `glsl_soulfx`. Sono già in rete:
  l'avatar non ha bisogno di nuovi trasporti.

Niente di tutto questo richiede un canale nuovo verso Gaia.

---

## 8. Regole del progetto (dal `CLAUDE.md`, valgono anche qui)

- leggi la rete dai `.tdn` YAML, non aprire il `.toe` a tentoni;
- mai assumere percorsi di rete: `query_network` su `/`;
- carica la skill giusta **prima** di agire (`/create-operator`,
  `/td-api-reference`, `/mcp-tools-reference`);
- Python sempre come textDAT creato via MCP e poi esternalizzato: non settare
  mai `file`/`syncfile` a mano;
- dopo ogni creazione di operatori: `get_op_errors` con `recurse=true`;
- Envoy è solo dev-time, porta 9870 su 127.0.0.1; in `Performmode` si sospende;
- **mai annidare un `.tox` esternalizzato dentro un altro `.tox` tracciato**;
- il `.bin` e la texture di pelle **non** vanno dentro il `.toe`: file a fianco,
  e valuta Git LFS come per i `.tox`.

**Licenza.** GNM Head e il fit sono Apache 2.0. Conserva `LICENSE-GNM.txt` e
`LICENSE-FIT.txt` nel repo e cita **Google** (GNM Head v4) e **Eduardo
Alvarado** (`gnm-webcam-puppet`, da cui viene il fit) nei crediti. Entrambi sono
stati modificati, quindi serve anche la nota di modifica — è già in testa a
`LICENSE-FIT.txt`.

---

## 9. Primo passo

**Non costruire ancora niente in TD.** Scarica il `.bin` e lancia il collaudo:

    python3 docs/avatar/prova.py /percorso/di/gnm-head.bin

Deve dire **27 controlli passati, 0 falliti**. Verifica da solo tutto quello
che segue, piu' il costo per frame; se una riga dice SBAGLIATO, fermati li'.
Questi sono i numeri che controlla:

- [ ] `template` → 17.821×3 float, bounding box **0,2554 × 0,3415 × 0,2387 m**,
      y da 0,066 a 0,407
- [ ] `skin.reshape(V,4).sum(axis=1)` = **1,0 esatto** per ogni vertice
- [ ] con `jaw_drop = 0.4` e tutto il resto a 0: **6.278 vertici mossi**,
      spostamento massimo **13,0 mm**
- [ ] i 616 duplicati: `dup[i]` risolve a un vertice valido < 17.821
      (nel file vanno da 4.564 a 17.618)
- [ ] `uv / 65535` sta fra **0,0078 e 0,9986**
- [ ] `triangles.max()` = 17.820 e `triUv.max()` = 18.436

Misurato su questa macchina (Mac, numpy 2.4): caricamento 25 ms una volta sola,
`build_identity` 1,09 ms (serve solo quando l'identita' cambia, cioe' quasi
mai), `update` con 13 blendshape e la posa **0,87 ms** — l'equivalente di 1.150
fps. La CPU basta: non inseguire la GPU prima di aver misurato che serve.

Se il bounding box ti esce ~0,50 su tutti e tre gli assi hai letto `template`
come planare: è interleaved (§3).

Poi, **prima** di scrivere operatori, resta una domanda sola a cui rispondere:
quale delle tre sorgenti di tempo per il parlato è realistica con il TTS attuale
di Gaia — Piper espone fonemi e durate, sì o no? Da quello dipende la qualità
del labiale e nient'altro: tutto il resto funziona comunque.

La seconda domanda non c'è più: **il volto emerge dalla sfera dell'anima**,
deciso. Quindi il viso vive dentro `Visuals/soul_geo`, non in un componente
nuovo. Vedi §5.
