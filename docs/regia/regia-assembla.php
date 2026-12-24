<?php
/* ============================================================
   regia-assembla.php — monta la Regia da consegnare.

   ---------- 1. PERCHE' I GENERATORI VANNO DENTRO LA PAGINA ----------

   La Regia apre i generatori di pagina (tessuto, corde, creste) in un
   iframe fuori vista e **ne copia la tela nel canale a ogni frame**:

       const d = pg.f.contentDocument;      // regia.html, funzione pgCanvas
       for (const c of d.querySelectorAll('canvas')) ...

   Leggere il documento dentro l'iframe e' un'operazione fra origini.
   Servita da un server va bene: stessa origine. Ma Regia nasce per
   girare anche come CARTELLA LOCALE, senza nessun server installato —
   e' il senso dell'applicazione, ed e' quello che il browser produce con
   "Salva pagina con nome". Li' Chrome assegna a ogni file un'origine
   opaca diversa: contentDocument torna **null**, senza nemmeno sollevare
   un'eccezione. Il try/catch attorno se lo inghiotte, il canale resta
   nero e non compare nessun messaggio da nessuna parte.
   (Misurato il 23/12/2026: stessa pagina, stesso Chrome. Da cartella
   contentDocument null; da http tela 640x360 e copia riuscita.)

   Un iframe riempito con `srcdoc` invece che con `src` eredita l'origine
   del genitore: anche da cartella diventa stessa origine, e la tela si
   legge. Quindi i generatori vengono incorporati in regia.html, e la
   Regia li rilegge da li' per riempire l'iframe.

   ---------- 2. PERCHE' IN BASE64, SPEZZATO IN RIGHE CORTE ----------

   Questo e' il pezzo che e' costato mezza giornata, e la causa era piu'
   in basso di dove la cercavo.

   L'hosting fa passare le risposte PHP attraverso un filtro che riscrive
   l'HTML — lo stesso che infila <script src='/google_analytics_auto.js'>
   dentro le nostre pagine. Quel filtro ha un buffer di **1 MiB per
   singola riga**. Misurato con una sonda, il 23/12/2026:

       3.000.000 byte spezzati in righe, text/html  -> arrivano tutti
       1.048.576 caratteri su UNA riga, text/html   -> arrivano tutti
       1.049.000 caratteri su UNA riga, text/html   -> HTTP 200 con
                                                       dentro 149 byte:
                                                       un documento mozzato
       5.000.000 byte spezzati in righe, text/html  -> arrivano tutti

   Non e' la dimensione totale: e' la riga. E `creste.html` ha una riga
   sola da 2.549.860 caratteri, la tavola in base64. Ecco perche' creste
   non partiva dal sito mentre tessuto e corde si', pur essendo i file
   sul server identici ai locali (verificato byte per byte): la risposta
   veniva mozzata dal filtro, non dall'upload e non dal browser.

   Percio' il testo del generatore si incorpora **codificato in base64 e
   spezzato in righe da 120 caratteri**: nessuna riga lunga, nessun
   `</script` da mascherare (il base64 non puo' contenerlo), e il testo
   si ricostruisce identico byte per byte con atob + TextDecoder.

   (Il 24/12/2026 creste e' stato sostituito dal generatore autonomo
   "Tessuto Creste", 64 KB, e quella riga da 2,5 milioni di caratteri non
   c'e' piu'. Il base64 resta lo stesso: serve comunque per srcdoc, e la
   prossima pagina con una tavola incorporata dentro troverebbe la strada
   gia' fatta. Oggi la riga piu' lunga di regia.html e' 1.298 byte.)

   ---------- 3. DOVE VANNO I BLOCCHI ----------

   Subito dopo <body>, non in fondo. Lo script della Regia sta verso la
   fine del body e l'ultima cosa che fa e' avviare il ciclo di disegno:
   con i blocchi dopo, i primi fotogrammi girano mentre il browser sta
   ancora leggendo il testo, pgSorgente non trova niente e pgEnsure
   tiene in cache un iframe sbagliato per sempre. Misurato: con i
   blocchi in fondo, tessuto e corde partivano solo ricaricando la
   pagina. In <head> non si possono mettere: tessuto e corde contengono
   un </head> per conto loro, e l'iniezione della filigrana in index.php
   cerca il PRIMO </head> del file.

   ---------- 4. COSA RESTA INTATTO ----------

   I file in private/gen/ non si toccano: sono le pagine dell'utente.
   Questo script le legge e basta. Per aggiungerne una: il file in
   private/gen/<chiave>.html, la chiave in $GEN qui sotto, e in
   regia-sorgente.html una voce in GENS (l'etichetta), una in PAGEGEN e una
   in GEN. Il resto del programma chiede a PAGEGEN e non va toccato. Anche la sorgente della Regia resta
   intatta, in private/regia-sorgente.html.

       private/regia-sorgente.html   <- la pagina come arriva (si sostituisce)
       private/gen/*.html            <- i generatori come arrivano (si sostituiscono)
       private/regia.html            <- QUESTO SCRIPT LA SCRIVE (non a mano)

   Il fallback a `src` resta: se un domani regia.html gira da un server
   con gen/ al suo posto e senza i blocchi, funziona come prima.

   Si lancia dal Terminale:
       php /Users/Shared/WWWROOT/tools/regia-assembla.php
   ============================================================ */

if (PHP_SAPI !== 'cli') { http_response_code(403); exit("Si lancia dal Terminale.\n"); }

$base   = dirname(__DIR__) . '/avtools/regia';
$sorg   = $base . '/private/regia-sorgente.html';
$uscita = $base . '/private/regia.html';
$gendir = $base . '/private/gen';
$GEN    = ['tessuto', 'corde', 'creste', 'lava',
           'cellule', 'linee', 'rilievo', 'testi', 'veli'];
const RIGA = 120;                    /* caratteri di base64 per riga */
const LIMITE_RIGA = 1048576;         /* il buffer del filtro dell'hosting */

function muori(string $m): never { fwrite(STDERR, "regia-assembla: $m\n"); exit(1); }
function kb(int $n): string { return number_format($n, 0, ',', '.') . ' byte'; }

/* ---------- la sorgente ---------- */

if (!is_readable($sorg)) {
    muori("non trovo la sorgente:\n  $sorg\n"
        . "La prima volta si crea cosi', dalla Regia installata:\n"
        . "  mv \"$uscita\" \"$sorg\"");
}
$html = file_get_contents($sorg);
if ($html === false || $html === '') muori("la sorgente e' vuota o illeggibile.");

if (str_contains($html, 'pgSorgente') || str_contains($html, 'id="gen-creste"')) {
    muori("la sorgente sembra GIA' assemblata (contiene pgSorgente o i blocchi gen-*).\n"
        . "Probabilmente e' una copia di regia.html montata, non la pagina originale.");
}

/* L'ancora non si scrive a mano: la riga PAGEGEN cresce ogni volta che si
   aggiunge un generatore, e un'ancora fissa qui dentro vorrebbe dire
   ricordarsi di aggiornare anche questo file. Si cerca la dichiarazione. */
if (!preg_match('/const PAGEGEN=\{[^;]*\};/', $html, $m)) {
    muori("in regia-sorgente.html non trovo la dichiarazione di PAGEGEN.");
}
$ancoraPagegen = $m[0];
$ancoraSrc     = 'f.src=PAGEGEN[key];';
$ancoraCache   = 'r.pgKey=key;return r.pg}';
foreach ([$ancoraPagegen => 'la riga PAGEGEN',
          $ancoraSrc     => "l'assegnazione f.src=PAGEGEN[key]",
          $ancoraCache   => 'la riga che mette in cache il generatore'] as $a => $nome) {
    $n = substr_count($html, $a);
    if ($n !== 1) muori("in regia-sorgente.html $nome compare $n volte invece di 1.\n"
                      . "La pagina e' cambiata: va riletto pgEnsure prima di montare.");
}

/* ---------- i generatori, in base64 a righe corte ---------- */

$blocchi = '';
$conti   = [];

foreach ($GEN as $k) {
    $f = "$gendir/$k.html";
    if (!is_readable($f)) muori("manca il generatore: $f");
    $g = file_get_contents($f);
    $originale = strlen($g);

    /* corde carica mp4-muxer con un <script src> costruito a mano. Dentro
       un iframe srcdoc quel percorso relativo non ha piu' una base, quindi
       la libreria va messa dentro la pagina. La riga che la carica resta,
       ma prima guarda se la libreria c'e' gia': cosi' la pagina continua a
       funzionare anche aperta da sola accanto al suo .js. */
    if (str_contains($g, 'mp4-muxer.js')) {
        $lib = "$gendir/mp4-muxer.js";
        if (!is_readable($lib)) muori("$k.html chiama mp4-muxer.js ma il file non c'e': $lib");

        $vecchio = 'const loadLib=()=>lib??=new Promise((ok,ko)=>{';
        $nuovo   = 'const loadLib=()=>lib??=window.Mp4Muxer?Promise.resolve(window.Mp4Muxer):new Promise((ok,ko)=>{';
        if (substr_count($g, $vecchio) !== 1) {
            muori("$k.html: loadLib non e' come me l'aspetto, non lo tocco.\n  cercavo: $vecchio");
        }
        $g = str_replace($vecchio, $nuovo, $g);

        $primo = stripos($g, '<script');
        if ($primo === false) muori("$k.html non ha nemmeno un blocco <script>: non so dove mettere la libreria.");
        $tag = "<script>/* mp4-muxer incorporato da tools/regia-assembla.php: in una\n"
             . "   cartella locale un <script src> relativo non si carica. */\n"
             . file_get_contents($lib) . "\n</" . "script>\n";
        $g = substr($g, 0, $primo) . $tag . substr($g, $primo);
    }

    $b64 = chunk_split(base64_encode($g), RIGA, "\n");
    if (!preg_match('#^[A-Za-z0-9+/=\n]+$#', $b64)) muori("$k.html: il base64 non e' pulito.");

    $blocchi .= '<script type="text/plain" id="gen-' . $k . '">' . "\n" . $b64 . '</' . "script>\n";
    $conti[$k] = [$originale, strlen($b64)];
}

/* ---------- la Regia impara a leggerli ---------- */

$letore = <<<'JS'

/* I generatori stanno incorporati all'inizio di questa pagina, nei blocchi
   <script type="text/plain" id="gen-*">, codificati in base64 e spezzati in
   righe corte. Due motivi: da una cartella locale ogni file ha un'origine
   diversa e la Regia non potrebbe leggere la tela dentro un iframe caricato
   con src (con srcdoc l'iframe eredita l'origine della Regia); e il filtro
   HTML dell'hosting tronca qualsiasi riga oltre 1 MiB, mentre creste ha una
   riga da 2,5 milioni di caratteri. Montato da tools/regia-assembla.php. */
function pgSorgente(k){
  const e=document.getElementById('gen-'+k);
  if(!e)return null;
  try{
    const b=atob(e.textContent.replace(/\s+/g,''));
    const u=new Uint8Array(b.length);
    for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);
    return new TextDecoder('utf-8').decode(u);
  }catch(err){ return null }
}
JS;

$srcdoc = 'const inc=pgSorgente(key);if(inc){f.srcdoc=inc}else{f.src=PAGEGEN[key]}';

/* Se il testo non c'era (pagina ancora in lettura, o regia.html servita senza
   i blocchi), non si tiene in cache l'iframe di ripiego: pgKey resta nullo e
   il fotogramma dopo ci riprova. Appena il documento e' letto si smette. */
$html = str_replace($ancoraCache,
    "r.pgKey=(inc||document.readyState!=='loading')?key:null;return r.pg}", $html);
$html = str_replace($ancoraPagegen, $ancoraPagegen . $letore, $html);
$html = str_replace($ancoraSrc, $srcdoc, $html);

$apre = stripos($html, '<body');
if ($apre === false) muori("regia-sorgente.html non ha un tag <body>.");
$apre = strpos($html, '>', $apre) + 1;
$html = substr($html, 0, $apre)
      . "\n<!-- generatori di pagina incorporati — vedi tools/regia-assembla.php -->\n"
      . $blocchi
      . substr($html, $apre);

/* ---------- controllo finale: nessuna riga oltre il limite ---------- */

$max = 0; $dove = 0;
foreach (explode("\n", $html) as $i => $riga) {
    if (strlen($riga) > $max) { $max = strlen($riga); $dove = $i + 1; }
}
if ($max > LIMITE_RIGA) {
    muori("la pagina montata ha una riga di $max byte (riga $dove), oltre il limite\n"
        . "di " . LIMITE_RIGA . " byte del filtro HTML dell'hosting. Dal sito arriverebbe mozzata.");
}

/* ---------- si scrive ---------- */

$tmp = $uscita . '.nuovo';
if (file_put_contents($tmp, $html) === false) muori("non riesco a scrivere $tmp");
if (!rename($tmp, $uscita)) { @unlink($tmp); muori("non riesco a rinominare $tmp in $uscita"); }

echo "regia-assembla: fatto.\n";
echo "  sorgente      " . kb(filesize($sorg)) . "\n";
foreach ($conti as $k => [$a, $b]) {
    printf("  gen/%-9s %14s  ->  %s in base64\n", $k, kb($a), kb($b));
}
echo "  regia.html    " . kb(filesize($uscita)) . "\n";
echo "  riga piu' lunga: " . number_format($max, 0, ',', '.') . " byte (limite " . number_format(LIMITE_RIGA, 0, ',', '.') . ")\n";
echo "\nControlla aprendo private/regia.html DA CARTELLA e, dal sito, con un\n";
echo "ricaricamento forzato: deve funzionare in tutti e due i modi.\n";
