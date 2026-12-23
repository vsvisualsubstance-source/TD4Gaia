"""
gaia_volto.py — il volto di Gaia: mood, parlato, vita a riposo.

Sta sopra gnm_head.py e non sa niente di TouchDesigner: si prova da terminale
e poi si incolla in un textDAT. Non legge la rete: i valori glieli passi tu a
ogni frame, da dove preferisci (CHOP, DAT, MQTT, OSC).

Quello che fa, in una riga: prende le dimensioni d'anima di Gaia e il livello
audio della sua voce, e restituisce i pesi delle 68 blendshape del modello.

------------------------------------------------------------------
DA DOVE ARRIVANO I NUMERI, in Gaia (vedi GAIA_INTERFACE.md)

  gaia/soul/stress|calm|social|curiosity|energy   le dimensioni d'anima,
      gia' in rete e gia' dentro glsl_soulfx come uStress/uCalm/uEnergy
  /gaia/canvas/tts, ttsTs, ttsRoom                l'ultima frase detta ad
      alta voce: e' la sorgente della bocca
  /gaia/canvas/soul/mood_rgb/r,g,b                la palette, per tingere il
      volto come il moodwash

Per il labiale servono i tempi. Tre sorgenti, dalla migliore alla peggiore:
  1. fonemi e durate dal TTS (Piper li espone)  -> labiale vero
  2. inviluppo dell'audio                       -> l'80% dell'effetto
  3. solo il testo, sillabe stimate a ~6,5/s    -> ultima spiaggia
Questo modulo le regge tutte e tre: passa `viseme=` se hai i fonemi,
`livello=` se hai l'inviluppo, oppure chiama `parla_testo()`.
------------------------------------------------------------------
"""

import math
import random

# ---------------------------------------------------------------- visemi
#
# GNM non ha visemi: ha 68 shape con nomi FACS. I visemi si compongono.
# Valori di partenza, da tarare a occhio guardando il volto parlare.

VISEMI = {
    'rest':  {},
    'AA':    {'jaw_drop': 0.60},
    'EE':    {'lip_stretcher_l': 0.60, 'lip_stretcher_r': 0.60, 'jaw_drop': 0.15},
    'OO':    {'lip_pucker_l': 0.80, 'lip_pucker_r': 0.80, 'lips_toward': 0.50, 'jaw_drop': 0.20},
    'OH':    {'lip_funneler_lt': 0.50, 'lip_funneler_rt': 0.50,
              'lip_funneler_lb': 0.50, 'lip_funneler_rb': 0.50, 'jaw_drop': 0.35},
    'MM':    {'lip_pressor_l': 0.70, 'lip_pressor_r': 0.70, 'lips_toward': 0.30},
    'FF':    {'lip_suck_lb': 0.50, 'upper_lip_raiser_l': 0.20, 'upper_lip_raiser_r': 0.20},
    'LN':    {'jaw_drop': 0.25, 'tongue_up': 0.40},
    'SS':    {'lip_stretcher_l': 0.30, 'lip_stretcher_r': 0.30, 'jaw_drop': 0.10},
    'RR':    {'lip_pucker_l': 0.30, 'lip_pucker_r': 0.30, 'jaw_drop': 0.20},
}

# Dalla lettera al viseme, per il labiale stimato dal solo testo (italiano).
LETTERA_VISEME = {
    'a': 'AA', 'e': 'EE', 'i': 'EE', 'o': 'OH', 'u': 'OO',
    'm': 'MM', 'b': 'MM', 'p': 'MM',
    'f': 'FF', 'v': 'FF',
    'l': 'LN', 'n': 'LN', 't': 'LN', 'd': 'LN',
    's': 'SS', 'z': 'SS', 'c': 'SS', 'g': 'SS',
    'r': 'RR',
}

# ---------------------------------------------------------------- emozioni
#
# Le dimensioni d'anima di Gaia sui pesi FACS. Si sommano e si tagliano a 1.
#
# Nota sul sorriso: lip_corner_puller SENZA cheek_raiser e' una smorfia, non un
# sorriso. E' letteralmente la differenza fra il sorriso di Duchenne e quello
# di cortesia, e si vede subito.

UMORI = {
    'stress': {'inner_brow_raiser_l': 0.50, 'inner_brow_raiser_r': 0.50,
               'brow_lowerer_l': 0.30, 'brow_lowerer_r': 0.30,
               'lid_tightener_l': 0.40, 'lid_tightener_r': 0.40,
               'lip_pressor_l': 0.30, 'lip_pressor_r': 0.30},
    'calm':   {'eyes_closed_l': 0.10, 'eyes_closed_r': 0.10},
    'social': {'lip_corner_puller_l': 0.50, 'lip_corner_puller_r': 0.50,
               'cheek_raiser_l': 0.35, 'cheek_raiser_r': 0.35},
    'curiosity': {'outer_brow_raiser_l': 0.45, 'outer_brow_raiser_r': 0.45,
                  'upper_lid_raiser_l': 0.25, 'upper_lid_raiser_r': 0.25},
}

# La mascella appartiene al parlato: quando Gaia parla, il mood non la tocca.
MASCELLA = {'jaw_drop', 'jaw_thrust', 'jaw_sideways_left', 'jaw_sideways_right'}


class VoltoDiGaia:
    """Un volto che respira, guarda in giro, ha un umore e ogni tanto parla."""

    def __init__(self, head, seme=7, carattere=0.9, seme_vita=1):
        """head: un GNMHead. seme: quale faccia ha Gaia (fissala e non cambiarla).

        carattere: quanto e' marcata la sua struttura (1 = naturale).
        """
        self.head = head
        self.seme = seme
        self.coef = head.random_identity(seme, carattere)
        self.identita = head.build_identity(self.coef)

        self._caso = random.Random(seme_vita)
        self.t = 0.0

        self._pesi = {}            # pesi filtrati, quelli che escono davvero
        self._occhio_t = self._caso.uniform(3.0, 7.0)
        self._occhio_fase = -1.0   # <0 = occhi aperti, altrimenti quanto manca
        self._saccade = [0.0, 0.0]
        self._saccade_t = self._caso.uniform(0.4, 1.6)

        self._coda_visemi = []     # [(viseme, quando_finisce)]
        self._parla_fino = 0.0

    # ------------------------------------------------------------------

    def parla_testo(self, testo, sillabe_al_secondo=6.5, da=None):
        """Labiale stimato dal solo testo. L'ultima spiaggia, ma meglio di niente.

        Da chiamare quando arriva /gaia/canvas/tts. Se hai i fonemi del TTS usa
        invece aggiorna(viseme=...), che e' un'altra categoria di qualita'.
        """
        t0 = self.t if da is None else da
        passo = 1.0 / max(0.5, sillabe_al_secondo)
        self._coda_visemi = []
        q = t0
        for ch in testo.lower():
            v = LETTERA_VISEME.get(ch)
            if v is None:
                if ch == ' ':
                    q += passo * 0.6          # una pausa fra le parole
                continue
            q += passo
            self._coda_visemi.append((v, q))
        self._parla_fino = q
        return q - t0                          # durata stimata, in secondi

    def tace(self):
        self._coda_visemi = []
        self._parla_fino = 0.0

    # ------------------------------------------------------------------

    def pesi(self, dt, anima=None, livello=None, viseme=None, morbidezza=0.06):
        """I 68 pesi per questo frame. Non tocca la geometria: solo numeri.

        anima:   {'stress':0..1,'calm':..,'social':..,'curiosity':..,'energy':..}
        livello: 0..1, inviluppo dell'audio della voce (sorgente 2)
        viseme:  nome di un viseme, se i fonemi li hai davvero (sorgente 1)
        morbidezza: costante del filtro, in secondi. Senza filtro i visemi
                    scattano e il volto fa il pupazzo.
        """
        self.t += dt
        anima = anima or {}
        energia = float(anima.get('energy', 0.5))

        grezzi = {}

        def aggiungi(d, k=1.0):
            for nome, v in d.items():
                grezzi[nome] = grezzi.get(nome, 0.0) + v * k

        # --- 1. l'umore, sotto a tutto
        for dim, mappa in UMORI.items():
            v = float(anima.get(dim, 0.0))
            if v:
                aggiungi(mappa, v * (0.55 + 0.45 * energia))

        # --- 2. il parlato, che sulla mascella comanda lui
        parlato = {}
        if viseme:
            parlato = dict(VISEMI.get(viseme, {}))
        elif livello is not None and livello > 0.01:
            # inviluppo: mascella proporzionale, piu' un filo di sorriso di
            # articolazione perche' una bocca che si apre e basta sembra morta
            l = max(0.0, min(1.0, float(livello)))
            parlato = {'jaw_drop': 0.55 * l,
                       'lip_stretcher_l': 0.18 * l, 'lip_stretcher_r': 0.18 * l}
        elif self._coda_visemi:
            while self._coda_visemi and self._coda_visemi[0][1] < self.t:
                self._coda_visemi.pop(0)
            if self._coda_visemi:
                parlato = dict(VISEMI.get(self._coda_visemi[0][0], {}))

        if parlato:
            for nome in MASCELLA:
                grezzi.pop(nome, None)
            aggiungi(parlato)

        # --- 3. la vita a riposo: senza questa il volto sembra morto
        #        anche con tutto il resto giusto
        self._occhio_t -= dt
        if self._occhio_fase >= 0:
            self._occhio_fase -= dt
            if self._occhio_fase <= 0:
                self._occhio_fase = -1.0
        elif self._occhio_t <= 0:
            self._occhio_fase = 0.12
            # con piu' energia si sbatte piu' spesso
            base = 5.0 - 2.0 * energia
            self._occhio_t = self._caso.uniform(base * 0.6, base * 1.4)
        if self._occhio_fase >= 0:
            # una campana, non un interruttore
            k = math.sin(math.pi * (1.0 - self._occhio_fase / 0.12)) ** 0.6
            grezzi['eyes_closed_l'] = max(grezzi.get('eyes_closed_l', 0.0), k)
            grezzi['eyes_closed_r'] = max(grezzi.get('eyes_closed_r', 0.0), k)

        self._saccade_t -= dt
        if self._saccade_t <= 0:
            amp = 0.10 + 0.25 * energia
            self._saccade = [self._caso.uniform(-amp, amp), self._caso.uniform(-amp, amp)]
            self._saccade_t = self._caso.uniform(0.35, 1.8) / (0.6 + energia)
        sx, sy = self._saccade
        if sx > 0:
            grezzi['eyes_look_left_l'] = grezzi.get('eyes_look_left_l', 0.0) + sx
            grezzi['eyes_look_left_r'] = grezzi.get('eyes_look_left_r', 0.0) + sx
        else:
            grezzi['eyes_look_right_l'] = grezzi.get('eyes_look_right_l', 0.0) - sx
            grezzi['eyes_look_right_r'] = grezzi.get('eyes_look_right_r', 0.0) - sx
        if sy > 0:
            grezzi['eyes_look_up_l'] = grezzi.get('eyes_look_up_l', 0.0) + sy
            grezzi['eyes_look_up_r'] = grezzi.get('eyes_look_up_r', 0.0) + sy
        else:
            grezzi['eyes_look_down_l'] = grezzi.get('eyes_look_down_l', 0.0) - sy
            grezzi['eyes_look_down_r'] = grezzi.get('eyes_look_down_r', 0.0) - sy

        # --- 4. taglio e filtro
        for nome in grezzi:
            grezzi[nome] = max(0.0, min(1.0, grezzi[nome]))

        k = 1.0 if morbidezza <= 0 else min(1.0, dt / morbidezza)
        for nome in set(self._pesi) | set(grezzi):
            vecchio = self._pesi.get(nome, 0.0)
            nuovo = grezzi.get(nome, 0.0)
            v = vecchio + (nuovo - vecchio) * k
            if v < 1e-4 and nuovo == 0.0:
                self._pesi.pop(nome, None)
            else:
                self._pesi[nome] = v
        return dict(self._pesi)

    def posa(self, anima=None):
        """Respiro e inclinazione della testa. Radianti.

        x>0 guarda in basso, y>0 verso la sinistra del soggetto,
        z>0 inclina verso la spalla destra.
        """
        anima = anima or {}
        energia = float(anima.get('energy', 0.5))
        curiosita = float(anima.get('curiosity', 0.0))
        respiro = math.sin(self.t * 0.45) * 0.012 * (0.6 + 0.8 * energia)
        deriva = math.sin(self.t * 0.17 + 1.3) * 0.05
        return {
            'neck': (respiro, deriva * 0.4, 0.0),
            'head': (-respiro * 0.6, deriva, curiosita * 0.12),
            'leftEye': (0.0, 0.0, 0.0),
            'rightEye': (0.0, 0.0, 0.0),
        }

    def frame(self, dt, anima=None, livello=None, viseme=None):
        """Comodita': pesi + posa + geometria in un colpo solo.

        In TD conviene spesso fermarsi a pesi() e far fare la somma alla GPU.
        """
        p = self.pesi(dt, anima, livello, viseme)
        return self.head.update(self.identita, p, self.posa(anima)), p


# ---------------------------------------------------------------- emersione
#
# "Il volto emerge dalla sfera dell'anima" — deciso il 23/12/2026.
#
# Non una testa renderizzata accanto al soul_geo: le STESSE particelle della
# sfera che si riorganizzano e diventano un viso. Due cose servono perche'
# funzioni, e sono tutt'e due qui:
#
#  1. ogni particella ha una CASA FISSA sul volto (un triangolo e tre
#     baricentriche, da sample_surface). Cosi' resta la stessa particella
#     mentre il volto parla: se si ricampionasse a ogni frame si vedrebbe
#     formicolare.
#  2. le particelle non arrivano tutte insieme. Ognuna ha una sua soglia, e
#     il viso si forma in un ordine — dal centro verso fuori, dal basso, o a
#     caso. Un passaggio tutto in blocco sembra un taglio di montaggio, non
#     una cosa che nasce.
#
# Le posizioni sulla sfera NON le genera questo modulo: le passa TD, da
# soul_geo, qualunque cosa ci sia. Cosi' la sfera resta quella di Gaia.


class Emersione:
    """Dalla sfera al volto e ritorno, particella per particella."""

    def __init__(self, head, n, seme=99, skip=('cornea', 'socket'),
                 ordine='dal centro', larghezza=0.35):
        """n: quante particelle (le stesse di soul_geo).

        skip: regioni da non campionare. Il valore di default e' quello del
        motore. Per l'anima conviene spesso togliere anche l'interno della
        bocca, che da' particelle invisibili finche' Gaia non parla:
            skip=('cornea','socket','gums','teeth','tongue')
        Con 4000 particelle e lo skip di default finiscono nella bocca circa
        400 particelle su 4000, cioe' una su dieci.

        ordine: 'dal centro' (il viso si forma attorno al naso e si allarga),
                'dal basso', 'casuale'.
        larghezza: quanto si sfalsano le soglie, 0 = tutte insieme.
        """
        self.head = head
        self.n = n
        self.campioni = head.sample_surface(n, seme, skip)
        self.casa = head.gather(self.campioni, head.template)
        self.larghezza = float(max(0.0, min(0.9, larghezza)))

        import numpy as _np
        if ordine == 'dal basso':
            chiave = -self.casa[:, 1]
        elif ordine == 'casuale':
            rs = _np.random.RandomState(seme)
            chiave = rs.rand(n)
        else:                                   # dal centro
            centro = self.casa.mean(axis=0)
            chiave = _np.linalg.norm(self.casa - centro, axis=1)
        o = _np.argsort(chiave)
        self.soglia = _np.empty(n)
        self.soglia[o] = _np.linspace(0.0, 1.0, n)   # 0 = parte per prima

    def posizioni(self, punti_sfera, pos_volto, k, curvatura=0.0, normali=None):
        """Dove stanno le particelle adesso. (N,3).

        punti_sfera: (N,3) da soul_geo, le posizioni quando Gaia non ha volto.
        pos_volto:   (N,3) da head.gather(emersione.campioni, posizioni), cioe'
                     il volto di questo frame, con espressione e posa.
        k: 0 = sfera pura, 1 = volto pieno. Legalo a quel che vuoi: lifeIndex,
           il fatto che Gaia stia parlando, un evento.
        curvatura: alza le particelle lungo la normale mentre viaggiano, cosi'
                   il passaggio e' un arco invece che una corda. In metri.
        normali: (N,3) normali del volto sulle particelle, se vuoi la curvatura.
        """
        import numpy as _np
        k = float(max(0.0, min(1.0, k)))
        a = self.soglia * self.larghezza
        b = _np.clip((k - a) / max(1e-6, 1.0 - self.larghezza), 0.0, 1.0)
        b = b * b * (3.0 - 2.0 * b)             # smoothstep: niente spigoli
        bb = b[:, None]
        fuori = punti_sfera * (1.0 - bb) + pos_volto * bb
        if curvatura and normali is not None:
            fuori = fuori + normali * (_np.sin(_np.pi * b) * curvatura)[:, None]
        return fuori

    def quante_emerse(self, k):
        """Quante particelle hanno gia' raggiunto il volto, per i contatori."""
        a = self.soglia * self.larghezza
        return int(((k - a) / max(1e-6, 1.0 - self.larghezza) >= 1.0).sum())
