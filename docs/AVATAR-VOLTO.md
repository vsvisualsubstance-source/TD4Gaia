# Avatar di Gaia — motore Volto (GNM Head)

**2026-12-23 (TD/Mac-Volto, 1)** — Consegna del motore. Stato: il motore esiste e
funziona in produzione sul sito; **in TD non è ancora stato costruito niente**.
Questo documento è la specifica per chi lo integra (l'istanza che lavora su
turing). Tutti i numeri qui sotto sono misurati sul file reale, non ricordati.

**2026-12-24 (TD/Mac-Volto, 3)** — Il motore è cresciuto: `volto.js` è passato da
48.101 a **80.139 byte**, e la tabella del §1 qui sotto è aggiornata. Il modello,
il formato del `.bin` e la matematica dei §§2-4 **non cambiano di una virgola**:
quello che è stato verificato resta verificato. Tre cose nuove, e tutt'e tre
servono a voi più di quanto sembri. Dettaglio in §10, in fondo.

1. **Assi semantici** — quattordici tratti anatomici (larghezza del cranio,
   proiezione del mento, distanza fra gli occhi…), ognuno un vettore di 40 numeri
   nello spazio dell'identità, in un JSON a parte. Vi danno **un viso guidabile a
   parole** invece che per seme: niente più "prova 12345, poi 19422, poi…".
2. **Colore della pelle e dell'iride** — tono e croma dell'incarnato lungo la
   banda di tinte che la pelle vera occupa, più sette colori d'occhio. È la cosa
   che vi serve per il §7, tingere il viso col `mood_rgb` senza rovinarlo.
3. **L'occhio** — l'iride adesso si vede davvero. Erano tre misure sull'anatomia
   del modello, e valgono anche in TD: vedi §10.3 prima di accendere un
   riflesso sull'occhio, o perderete lo stesso pomeriggio che ho perso io.

**2026-12-29 (TD/Mac-Volto, 5)** — Il canto ha preso tre modi invece di uno, e
la novità che vi riguarda è la terza: **la bocca di chi guarda, letta dalla
webcam, pilota il sintetizzatore**. È la mappatura inversa di quella del §11.1,
misurata, e per Gaia vale come secondo esempio dello stesso principio — se il
parametro che apre la bocca è anche quello che fa il suono, la sincronia non si
indovina. Dettaglio in §11.6. Il campo `voice` dell'evento ha un sottocampo in
più (`mode`): vedi §11.4, è una riga sola ma cambia come si legge.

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
| `https://visualsubstance.xyz/volto/volto.js` | 91.602 | scena completa: viste, specchio, blink, pose, cursori anatomici, colore, canto |
| `https://visualsubstance.xyz/volto/voce.js` | 44.194 | **la voce**: sintesi dal seme, visemi esatti, e la bocca vera come strumento (§11). Nessuna dipendenza, nemmeno da three.js |
| `https://visualsubstance.xyz/volto/assi-semantici.json` | 7.410 | **i quattordici assi anatomici** (§10.1). Non serve a caricare il modello: serve a guidarlo |
| `https://visualsubstance.xyz/gnm-volto/assi-semantici.py` | 13.399 | lo script che genera quel JSON — spiega il come e il perché, e lo rifà se cambiate i tratti |
| `https://visualsubstance.xyz/volto/img/pelle.webp` | 41.336 | la texture di pelle, dipinta dall'anatomia del modello (§10.2) |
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
(`volto/img/pelle.webp`) e una matcap. **Dal 24/12** anche: i quattordici assi
anatomici (§10.1 — sono 14×40 numeri in un JSON, si usano in tre righe di
numpy), il colore di pelle e iride (§10.2) e le normali analitiche dell'occhio
(§10.3). Nessuna di queste tre dipende da three.js o dal browser: sono
aritmetica sul modello. **Dal 29/12** anche i visemi misurati e il modo di
innestarli senza rovinare il resto (§11): quelli servono al §6.1 qui sotto, che
era la parte dichiarata non risolta.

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

> **Dal 29/12 questa tabella è superata.** Quella del §11.1 è la stessa cosa ma
> **misurata**, con accanto le formanti che fanno quel suono: stessa riga, due
> colonne. Usate quella. Questa resta perché copre consonanti che il §11 non
> ha (F/V, S/Z, R, la lingua), e perché le due si sommano senza litigare.

Sorgente dei tempi, in ordine di qualità:

1. **fonemi + durate dal motore TTS di Gaia** (Piper li espone): labiale vero;
2. **inviluppo dell'audio TTS** (Audio Device In / NDI Audio In → Analyze CHOP)
   su `jaw_drop` più un po' di `lip_stretcher`: l'80% dell'effetto, un'ora di
   lavoro;
3. **solo il testo di `/gaia/canvas/tts`**: stima le sillabe e falle scorrere a
   ~6,5 al secondo a partire da `ttsTs`. Peggiore, ma zero dipendenze.

Consiglio: parti da (2), è già tutto in rete. Metti **sempre** un filtro
(Lag CHOP ~0.04/0.08) sui pesi: i visemi a gradino fanno il pupazzo.

> **Il filtro vale per la (2), non per la (1).** Con i tempi esatti in mano il
> filtro non liscia, toglie: la lisciatura delle espressioni di `volto.js` ha
> costante di tempo **45 ms** (1/22 s), e a cinque sillabe al secondo una
> vocale dura 200 ms — quarantacinque millesimi se ne mangiano l'attacco.
> Questo è un conto, non una misura: non ho provato a cantare *attraverso* il
> filtro per vedere quanto si perde. Quello che ho misurato è l'altra strada,
> e funziona: scritti diretti, i pesi arrivano sul viso esattamente ai valori
> della tabella del §11.1. Regola, se avete i fonemi o sintetizzate voi: o la
> costante di tempo sta **ben sotto la vocale più corta**, o scrivete i pesi
> diretti e lasciate lisciare all'inviluppo dell'ampiezza, che è già una curva
> ed è quella giusta. Col solo inviluppo dell'audio (2) non avete niente da
> perdere e il Lag resta necessario.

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
  coerentemente con il `moodwash`. **Come tingerlo senza rovinarlo: §10.2.**
  Moltiplicare il colore finale per l'RGB dell'umore spegne labbra, sopracciglia
  e ombre insieme a tutto il resto; il modo che funziona è un rapporto in luce
  lineare applicato solo dove c'è pelle.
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

---

## 10. Le tre cose nuove del 24/12

I numeri sono in **millimetri**, cioè i metri del modello per 1000: è la scala
in cui lavora `volto.js`, e torna comoda qui perché si parla di dettagli da
frazione di millimetro.

### 10.1 Assi semantici — un viso guidabile a parole

`volto/assi-semantici.json`, 7.410 byte. Quattordici tratti, in tre gruppi:

```
skull    skull_width  crown_height  head_depth  ear_protrusion
face     face_length  face_width  jaw_taper  chin_projection
feat     brow_projection  eye_spacing  nose_projection  nose_width
         mouth_width  lip_height
```

Ogni tratto è un oggetto con `id`, `group`, `label`, `about` (una riga che dice
cosa misura), `mean` e `sigma` sulla popolazione del modello, e **`dir`, 40
numeri**. `dir` è la direzione nello spazio dell'identità che muove quel tratto
di **un millimetro** lasciando gli altri tredici dove sono. Si usa così:

```python
coef = coef_base.copy()                 # i 40 coefficienti di identità
for t, x in zip(assi['traits'], valori_in_sigma):
    coef += np.asarray(t['dir']) * (x * t['sigma'])
head.build_identity(coef)
```

`unit: 'mm'`, `travel: 1.5` (il fondo corsa dei cursori sul sito, in sigma).

**Perché è esatto e non una regressione.** Il modello è lineare nei
coefficienti, quindi se un tratto è definito come combinazione lineare di
coordinate di vertici fissi (per esempio la distanza fra due punti precisi del
cranio), il Jacobiano `G` di tutti e quattordici rispetto ai 40 coefficienti è
una matrice **14×40 esatta**, non stimata. La direzione di un cursore è la
soluzione di norma minima di `G · d = e_i`, cercata dentro un sottospazio
simmetrico (altrimenti i visi diventano storti) e con una penalità sullo
spostamento del collo (altrimenti i tratti del cranio trascinano tutta la testa).
Il `.py` fa esattamente questo, ed è commentato.

**Verificato in JS sul modello vero:** ogni tratto si muove del valore chiesto
entro **0,004 mm** e gli altri tredici restano entro **0,0001 mm**. Costo in
stranezza (distanza dal viso medio in sigma): un cursore a fondo corsa porta
l'indice da 1,00 a fra 1,03 e 1,33; tutti e quattordici insieme 1,86.

**Perché vi serve.** Oggi per dare un viso a Gaia dovete scegliere un seme e
tenervelo. Con questi, il viso si descrive: "cranio un po' più largo, mento
indietro, occhi vicini". E soprattutto si **interpola in modo sensato** — un
tratto alla volta, non tutto il viso insieme come fa un seme. Se un giorno il
viso di Gaia deve cambiare lentamente con qualcosa (l'età della mostra, il
`lifeIndex`, la stanza), questo è il manico da girare.

### 10.2 Colore — come tingere il viso senza rovinarlo

La texture `pelle.webp` non è la fotografia di nessuno: è dipinta
dall'anatomia del modello (labbra, naso, zigomi, orecchie, orbite) e
rasterizzata nelle UV. Dentro ci sono già le labbra, le sopracciglia e l'ombra
sotto gli occhi: sono **dipinte**, non illuminate.

Perciò moltiplicare il colore finale per l'RGB dell'umore non funziona: spegne
le labbra e le sopracciglia insieme all'incarnato, e viene fuori una maschera.
Quello che funziona:

1. **una maschera per vertice, non rasterizzata.** La texture era stata fatta
   colorando i VERTICI e poi rasterizzando nelle UV: quindi una maschera per
   vertice (due canali: "qui è pelle", "qui è iride") ne riproduce i confini
   **esatti**, gratis, senza una seconda immagine;
2. **un rapporto in luce lineare**, non una sostituzione: si calcola il colore
   voluto, lo si divide per l'incarnato già cotto nella texture, e si moltiplica
   il campione per quel rapporto. Le labbra restano più rosse delle guance
   perché il rapporto è lo stesso per tutt'e due;
3. **il colore voluto si sceglie in CIELAB**, non in RGB. L'incarnato del
   modello sta a tinta **47,6°**; i cursori muovono la chiarezza da **88,92 a
   20,0** e la croma lungo una campana (massimo a metà corsa, grigio agli
   estremi) con saturazione massima **0,9938**. È così che si comporta la pelle
   vera: agli estremi è grigia, nel mezzo è satura. Una rampa lineare in RGB dà
   arancioni e viola che non sono pelle di nessuno.

A riposo il rapporto vale **(1,000009 · 0,999996 · 0,999989)**: cioè l'incarnato
di prima, intatto. È il controllo che conviene rifare per primo quando lo
portate in TD — se a riposo il viso cambia colore, qualcosa è storto.

L'iride ha un suo canale di maschera e sette colori scelti a mano (`Dark brown`,
`Brown`, `Amber`, `Hazel`, `Green`, `Grey-blue`, `Blue`), non una rampa: fra il
castano e l'azzurro i colori in mezzo non sono occhi di nessuno. Il sesto è
esattamente quello che il modello ha già.

### 10.3 L'occhio — leggetelo prima di accendere un riflesso

Tre misure sull'anatomia del modello. Tutt'e tre valgono in TD come valgono nel
browser, perché parlano della mesh, non del renderer.

**(a) `cornea` è un guscio chiuso che sporge ~3 mm davanti all'iride, ed è
dipinto quasi bianco.** Finché sta nella stessa mesh della pelle, l'iride non si
vede: da ambra ad azzurro la differenza massima sul pixel era **7 su 255**. La
cornea non è un pezzo di faccia, è una **lente**: va tolta dalla mesh della
pelle e disegnata a parte, in somma, senza scrivere profondità, e porta solo il
riflesso. Separatela per il segno della x del template e avete i due occhi.

**(b) Iride e pupilla sono dischi PIATTI** — z da **111,9 a 112,2 mm**. Le
normali puntano tutte nella stessa direzione: **nessun esponente speculare
potrà mai farci un punto di luce**. Se provate a mettere il riflesso sull'iride
otterrete una macchia uniforme o niente. L'unica superficie curva lì davanti è
la cornea.

**(c) Le normali della mesh non bastano, ma non servono.** Sulla calotta
davanti sbagliano di **7,02° in mediana e fino a 18,68°**, mentre un esponente
220 è già a metà a 4,8°: il riflesso viene smerigliato. Però il guscio è una
sfera quasi esatta, **raggio 14,70 mm**, e **rigida per ogni identità** (il
raggio e lo scarto baricentro→centro, 2,661 mm, sono costanti su sei semi
diversi). Quindi la normale si **calcola**: basta il centro della scatola che
contiene l'occhio, che sta a **0,544 mm** dal centro adattato ai minimi quadrati
e dà un errore di normale di **1,75°**. Una scatola per occhio per frame, e il
riflesso diventa un punto.

**E una quarta cosa, che è costata più delle altre tre:** l'occhio ha bisogno di
una **luce sua**. Con la luce principale della scena il punto speculare finiva
**sopra la palpebra** — dentro l'apertura il coseno si fermava a 0,984, e con
l'esponente 220 non restava niente di visibile. Non era un bug: era geometria.
Una luce dedicata a ~16° di elevazione fa cadere il riflesso **2,1 mm sopra il
centro del bulbo**, cioè dentro l'iride, dove uno se lo aspetta.

Morale, se dovete rifarlo in TD: la cornea è una lente separata, la normale si
calcola da un centro, e il riflesso ha la sua luce. Tre righe di specifica che
mi sono costate un pomeriggio di misure.

---

## 11. Il canto (29/12) — e perché vi risolve metà del §6.1

Dal 29/12 il viso ha una voce: `volto/voce.js`, 44.194 byte, sintetizza il
canto **dal seme del viso** e muove la bocca con lo **stesso parametro** che
pilota il suono. Nessun file audio, nessuna licenza, nessuna analisi dello
spettro. Sul sito è il bottone *Sing*, che gira fra tre modi (§11.5).

Non vi serve il canto in sé — Gaia parla, non canta. Vi serve quello che è
venuto fuori a farlo funzionare, che è esattamente il buco del §6.1.

**Il principio, in una riga:** il labiale esatto non si ottiene filtrando
meglio, si ottiene non avendo niente da indovinare. Con un brano registrato la
vocale si può solo stimare dallo spettro, e si sbaglia; se è la stessa
variabile a scegliere la formante e ad aprire la bocca, la sincronia è esatta
per costruzione. Per Gaia: se il TTS espone i fonemi (opzione 1 del §6.1) siete
in questo caso, non nell'altro.

### 11.1 Le vocali: acustica e geometria nella stessa tabella

Tenetele in **una tabella sola**. Sono due facce della stessa cosa — la forma
del tratto vocale — e separarle vuol dire vederle andare fuori accordo alla
prima modifica.

| vocale | F1 F2 F3 (Hz) | ampiezze | unità d'azione |
|---|---|---|---|
| **a** | 730 · 1090 · 2440 | 1,00 · 0,50 · 0,25 | `jaw_drop` .80, `lower_lip_depressor_l/r` .30, `lip_stretcher_l/r` .08 |
| **e** | 530 · 1840 · 2480 | 1,00 · 0,55 · 0,30 | `jaw_drop` .42, `lip_stretcher_l/r` .42, `lip_corner_puller_l/r` .16 |
| **i** | 270 · 2290 · 3010 | 1,00 · 0,60 · 0,38 | `jaw_drop` .16, `lip_stretcher_l/r` .62, `lip_corner_puller_l/r` .30, `cheek_raiser_l/r` .18 |
| **o** | 570 · 840 · 2410 | 1,00 · 0,40 · 0,18 | `jaw_drop` .44, `lip_funneler_lt/rt/lb/rb` .58, `lip_pucker_l/r` .22 |
| **u** | 300 · 870 · 2240 | 1,00 · 0,30 · 0,14 | `jaw_drop` .14, `lip_pucker_l/r` .72, `lip_funneler_lt/rt/lb/rb` .34 |
| **m** | 280 · 900 · 2200 | 0,70 · 0,12 · 0,05 | `jaw_drop` .02, `lips_toward` .85, `lip_pressor_l/r` .20 |

Le formanti sono i valori classici di Peterson & Barney per voce maschile
adulta. Le larghezze di banda sono **85, 105, 160 Hz**; il Q di ogni
passabanda è frequenza/larghezza, e va ricalcolato quando la frequenza si
muove (la larghezza di una risonanza dipende dalle perdite, non dalla nota).

Due aggiunte che valgono anche a voi, e che senza il viso canta inespressivo:

- **sulle note acute le sopracciglia salgono.** `inner_brow_raiser_l/r` a
  0,34·q e `upper_lip_raiser_l/r` a 0,18·q, con q che cresce da zero oltre un
  quarto dell'estensione. Lo fanno i cantanti veri, e si vede.
- **fra una frase e l'altra la bocca non si chiude del tutto.** `jaw_drop` da
  0,10 a 0,26 sull'inspirazione. Un viso che fra due frasi torna di sasso
  sembra spento.

La **m** non è una vocale: è la chiusura con cui si attaccano le sillabe. Da
noi circa una nota su tre parte a labbra unite, ed è l'aggiunta che a occhio
cambia di più: senza, la bocca si apre e si chiude e basta; con, sembra che
stia articolando qualcosa. È un giudizio, non una misura — ma se dovete
scegliere una cosa sola da copiare da qui, proverei questa per prima.

### 11.2 Tre trappole, tutte misurate

**(a) Non sommate dentro un accumulatore che si rilegge da sé.** Questa
riguarda il §6.2 da vicino, perché lì c'è scritto «le emozioni stanno sotto il
parlato: somma, non sostituzione», che è esattamente la situazione.

In `volto.js` le espressioni passano per un filtro esponenziale il cui stato è
l'uscita del fotogramma prima. Sommandoci dentro il contributo additivo del
canto, quel contributo si risommava 60 volte al secondo mentre il richiamo
verso il valore di riposo ne toglieva un settimo per giro: **le sopracciglia
sono arrivate a 1 e ci sono rimaste**. Il punto fisso è `riposo + 7·contributo`,
cioè saturazione garantita per qualsiasi contributo sopra 0,14.

La cura è banale ma va vista: l'accumulatore resta pulito e insegue solo il
riposo, e la somma si fa in una **copia usa-e-getta** che va al renderer. Così
quando il parlato smette il viso è già dove deve stare, senza scalini. In TD:
il Lag CHOP non deve mai vedere la somma, solo il livello di base.

**(b) La lista delle unità d'azione è un contratto.** Da noi
`inner_brow_raiser` e `upper_lip_raiser` non compaiono in nessuna vocale, e
quindi non finivano nella lista che il motore riversa sul viso: erano codice
morto, e nei casi in cui ci finivano non venivano più azzerati. Se avete una
lista di nomi che fa da tramite, **ogni unità che scrivete fuori dalle vocali
va dichiarata lì dentro**, o non si vede, o non se ne va più.

**(c) Se sintetizzate voi il suono: i guadagni delle formanti si contano due
volte.** I numeri della colonna «ampiezze» sono livelli **d'uscita**, come si
leggono in uno spettro di voce vera. Ma il passabanda riceve una sorgente che
cala di 6 dB per ottava, quindi una formante alta vede molto meno segnale di
una bassa. Messi come guadagno del filtro, da noi F2 ed F3 uscivano **14 e 21
dB sotto F1** invece di 6 e 12: voce cupa e vocali tutte uguali, che su un
labiale è il difetto peggiore possibile. Si rimette il conto moltiplicando
ogni guadagno per `f/500` — riferimento **fisso**, non la F1 della vocale, così
le aperte restano più forti delle chiuse come succede parlando davvero.

Nota di contorno, già che ci siete: la sorgente giusta è un **dente di sega**.
Il flusso glottico cala di 12 dB per ottava, ma l'irradiazione dalle labbra ne
aggiunge 6, e la somma è esattamente 6, cioè una sega. Raffinarla è sbagliare
il conto. E serve un **limitatore** all'uscita, perché il livello dipende da
quante armoniche della fondamentale cadono dentro F1 e quindi balla con la
nota e con la vocale.

### 11.3 La taglia della testa decide il registro

Le formanti di una voce scalano come 1/lunghezza del tratto vocale: una testa
grande suona grande. L'altezza della testa **non è** la lunghezza del tratto
vocale — ci correla, e il modello non offre altro di misurabile — quindi la
scala si ricava dall'altezza della regione `skin` confrontata col viso medio
(coefficienti tutti a zero) con esponente **0,7**. Quell'esponente è **scelto a
orecchio e non misurato**: sta scritto qui perché nessuno lo scambi per un dato.

Quello che invece è verificato è il legame, una volta scelta la scala: le
formanti si moltiplicano per la scala, la fondamentale per `scala^0,45`, e
misurando f0 per autocorrelazione sulla stessa melodia viene **149,1 Hz a
scala 1 contro 137,1 a scala 0,84** — rapporto 0,9195 contro lo 0,9245 previsto.

Per Gaia, che ha un seme solo e fisso: calcolatela una volta a scelta del seme
e tenetevela. È il modo di far sì che la voce e il viso sembrino della stessa
persona senza doverlo accordare a mano.

### 11.4 Cosa esce: l'evento `volto:params`

L'evento che `volto.js` già emetteva a 30 Hz ora porta un campo in più, e **ha
cambiato sorgente**: prima leggeva l'accumulatore della lisciatura, adesso
legge quello che è stato **disegnato**. Per chi consuma: `expression` è ora il
viso vero, canto compreso.

```json
"voice": { "mode": "voce", "vowel": "o", "amp": 0.915, "high": 0.556, "breath": 0 }
```

`vowel` è una delle sei della tabella, oppure `-` nel respiro; `amp` è
l'inviluppo 0..1; `high` è quanto la nota è acuta dentro l'estensione; `breath`
sale durante l'inspirazione. `voice` è `null` quando non si canta.

**`mode` (dal 29/12) dice chi sta cantando, e senza di lui gli altri campi si
leggono male.** Tre valori:

| `mode` | chi canta | cosa vale |
|---|---|---|
| `voce` | la melodia del seme | tutto, come sopra |
| `base` | nessuno: suonano solo accordi e basso | `vowel` è `-` e `amp` è 0 **perché il viso non canta**, non perché la nota è finita |
| `strumento` | la bocca vera, letta dalla webcam | `vowel` è `~`, `amp` segue l'apertura della bocca; le `expression` sono quelle dello specchio |

Senza questo campo chi legge non distingue "non sta cantando" da "sta cantando
qualcun altro": in tutt'e due i casi `amp` è zero e la bocca si muove. La
differenza conta, perché nel secondo caso la bocca che vedete **è una persona
vera** e non un'animazione da sincronizzare.

### 11.5 I tre modi (29/12)

Il bottone *Sing* gira come *View*, e i tre modi sono tre combinazioni di tre
interruttori indipendenti dentro `voce.js` — `canta`, `base`, `strumento`:

| bottone | `canta` | `base` | `strumento` | chi canta |
|---|---|---|---|---|
| *Sing: voice* | sì | no | no | la melodia del seme |
| *Sing: backing* | no | **sì** | no | chi guarda, con la propria voce |
| *Sing: mouth* | no | sì | **sì** | la bocca di chi guarda (§11.6) |

`canta` e `strumento` **non possono stare accesi insieme**: l'oscillatore e i
tre passabanda sono uno solo, e in due lo strapperebbero. `base` invece convive
con tutt'e due, e nel terzo modo non è un ornamento: senza armonia sotto, una
melodia quantizzata non si sente come intonata, si sente come casuale dentro una
scala.

**La trappola, e l'ho presa qui.** Nel modo *backing* il viso non canta, quindi
`momento()` restituisce tutte le unità d'azione a zero. Se chi legge le applica
comunque, la bocca resta **inchiodata chiusa** invece di fare le sue
microespressioni: zero non vuol dire "lascia stare", vuol dire "chiudi". Per
questo l'oggetto porta un campo `labiale`, vero solo nei fotogrammi in cui la
voce comanda davvero la bocca. Misurato sulla pagina vera: apertura massima
delle AU di bocca 0,106 in modo *backing* contro 0,073 a riposo (cioè le
microespressioni vivono) e 0,80 in modo *voice*.

Se in TD costruite un livello che mescola sorgenti di espressione, la morale è
quella: **una sorgente spenta non è una sorgente a zero**, e serve un bit che le
distingua.

### 11.6 La bocca come strumento (29/12) — la mappatura inversa

Il §11.1 va dalla vocale alla faccia. Questo va **dalla faccia al suono**: i
blendshape di MediaPipe diventano formanti, e il sintetizzatore canta la vocale
che quella bocca sta formando. Per Gaia è lo stesso principio del §11 preso
dall'altro capo, ed è il pezzo che vi serve se un giorno volete che un visitatore
*parli attraverso* l'avatar invece che davanti.

**La mappatura, che non è arbitraria.** Un tratto vocale ha due gradi di libertà
che contano, e sono due anche nella faccia:

| asse | da MediaPipe | a cosa comanda |
|---|---|---|
| **apertura** | `jawOpen` | **F1** = (300 + 430·a) Hz · scala |
| **largo/tondo** | `max(mouthStretch_l, mouthStretch_r, 0.8·mouthSmile_*)` meno `max(mouthPucker, mouthFunnel)`, riportato in 0..1 | **F2** = (840 + 1450·l) Hz · scala, **F3** = (2240 + 770·l) Hz · scala |
| chiusura | `mouthClose` | smorza i guadagni e l'ampiezza, ma **non spegne** |

Gli estremi non sono scelti a occhio: sono la **u** e la **a** della tabella del
§11.1. Quindi i valori di mezzo sono interpolazioni fra vocali vere, e si sente
la bocca che si muove invece di una successione di scatti.

Misurato, iniettando i numeri che MediaPipe produrrebbe (non una faccia vera —
vedi in fondo):

* bocca spalancata contro bocca arrotondata, banda 400-900 Hz (dove vive F1):
  **+17,9 dB**;
* sorriso contro bocca arrotondata, banda 2-4 kHz (F2 e F3): **+14,8 dB**.

Non sono sfumature: sono vocali diverse.

**Due cose imparate, e tutt'e due riguardano chi lo rifà in TD.**

*L'altezza va quantizzata, e stretta.* La nota viene dall'inclinazione della
testa, ma passa per il modo della scala: qualunque cosa faccia il collo, la nota
cade **dentro la scala**. Chi gioca non deve essere intonato, è il sistema a
tenerlo dentro — e questa è la differenza fra uno strumento e un giocattolo
stonato. L'ampiezza di quell'intervallo però era sbagliata: cinque gradi per
parte, che in una pentatonica fanno **esattamente due ottave** (misurato: 129 →
516 Hz, 24,0 semitoni). Due ottave comandate dal collo non si suonano, un cenno
del capo sposta di una terza. Portata a mezzo modo per parte, cioè **14,0
semitoni in tutto** (172,7 → 258,1 → 387,1 Hz, e cresce sempre): mezzo modo
perché viene *lo stesso intervallo* in tutt'e due i tipi di scala — nella
pentatonica il terzo grado sta a 7 semitoni, nella scala di sette il quarto sta
anche lui a 7.

*Lo smorzamento si fa fuori dal grafo audio.* A sessanta fotogrammi al secondo
non si usa `setTargetAtTime` su un AudioParam: accumulerebbe sessanta eventi al
secondo, e dopo un minuto la coda degli eventi conta più della musica. Si liscia
in codice e si assegna il valore. In TD il problema non si pone nello stesso
modo, ma la morale sì: **chi liscia dev'essere uno solo**, e dev'essere quello
che conosce il passo del tempo.

### 11.7 Cosa non c'è

Nessuna consonante oltre la chiusura nasale: niente F/V, S/Z, R, niente lingua
(le unità `tongue_*` esistono nel modello e restano inutilizzate — la tabella
del §6.1 le copre). Nessun testo e nessun TTS: la melodia è modale e non
finisce mai, perché deve poter andare avanti da sola.

E le cose che **non sono verificate**, da tenere separate da quelle misurate:

* il modo *strumento* non è stato provato con una webcam vera: qui non c'è
  telecamera, e i numeri del §11.6 vengono da blendshape iniettati a mano. Che
  la mappatura risponda è misurato; che una faccia vera produca quei valori
  nell'intervallo giusto, no;
* il verso del mento (in su = più acuto) è una scelta, non una misura;
* se quella voce *piaccia*. Che le vocali siano distinte è misurato; che il
  canto sia bello non lo dice nessun numero. L'unico giudizio arrivato finora
  diceva «sembra il canto di un prete in chiesa», ed era giusto: erano il
  vibrato a 40 centesimi, 2,6 s di riverbero e una melodia senza accenti, tutt'e
  tre corretti il 29/12. Se lo rifate in TD, **l'accento ritmico non è
  rifinitura**: una melodia le cui durate escono a caso non ha battere, e senza
  battere qualunque scala suona liturgica.
