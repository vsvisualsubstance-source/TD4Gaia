"""
gnm_head.py — il motore del volto GNM in Python puro (numpy).

Porting di gnm-head.js, che gira in produzione su visualsubstance.xyz/volto/.
Nessuna dipendenza da TouchDesigner: si prova da terminale e poi si incolla
in un textDAT.

Modello: Google Neural Morphable Head v4, Apache 2.0 (vedi LICENSE-GNM.txt).
Export .bin versione 2 fatto da export_gnm.py.

------------------------------------------------------------------
LA TRAPPOLA, detta subito: nel file ci sono DUE layout diversi.

  interleaved   template, le posizioni, jointTemplate, skin
                template[v*3 + asse], skin[v*4 + joint]
  planare       idBasis, exBasis — per asse, dentro ogni componente
                idBasis[(k*3 + asse)*V + v]
                exBasis[e*3*V + asse*V + v]

Se li leggi tutti allo stesso modo esce un volto esploso, e il bounding box
diventa ~0,50 m su tutti e tre gli assi invece di 0,2554 x 0,3415 x 0,2387.
------------------------------------------------------------------

Provato il 23/12/2026 contro gnm-head.js nello stesso identico caso: le
posizioni coincidono a meno dell'errore di float32.
"""

import gzip
import json
import struct

import numpy as np


class GNMHead:
    """Il volto: si carica una volta, poi si deforma a ogni frame."""

    def __init__(self, percorso):
        dati = gzip.open(percorso, 'rb').read()
        n = struct.unpack('<I', dati[:4])[0]
        h = json.loads(dati[4:4 + n])
        carico = dati[4 + n:]

        self.header = h
        self.vertex_count = h['vertexCount']
        self.render_vertex_count = h['renderVertexCount']
        self.id_count = h['idCount']
        self.expression_names = h['expressionNames']
        self.joint_names = h['jointNames']
        self.regions = h['regions']
        self.index = {k: i for i, k in enumerate(h['expressionNames'])}

        a = {}
        for nome, m in h['arrays'].items():
            a[nome] = np.frombuffer(
                carico,
                dtype=np.dtype(m['type']).newbyteorder('<'),
                count=m['length'],
                offset=m['offset'],
            )
        self.a = a

        V = self.vertex_count
        self.template = a['template'].reshape(V, 3).astype(np.float64)       # interleaved
        self.id_basis = a['idBasis'].reshape(self.id_count, 3, V)            # planare
        self.id_scale = a['idScale'].astype(np.float64)
        self.ex_scale = a['exScale'].astype(np.float64)
        self.joint_template = a['jointTemplate'].reshape(4, 3).astype(np.float64)
        self.joint_basis = a['jointBasis'].reshape(self.id_count, 4, 3).astype(np.float64)
        self.skin = a['skin'].reshape(V, 4).astype(np.float64)
        self.triangles = a['triangles'].reshape(-1, 3)
        self.region = a['region']
        self.uv = a['uv'].reshape(self.render_vertex_count, 2).astype(np.float64) / 65535.0
        self.dup = a['dup']
        self.tri_uv = a['triUv'].reshape(-1, 3)

        # Le espressioni sono locali: si tiene solo quel che non e' zero.
        # Misurato: minimo 289 vertici toccati, mediana 1.115, massimo 6.278.
        ex = a['exBasis']
        self._sparse = []
        for e in range(len(self.expression_names)):
            b = ex[e * 3 * V:(e + 1) * 3 * V].reshape(3, V)
            asse, vert = np.nonzero(b)
            self._sparse.append((
                vert.astype(np.int32),
                asse.astype(np.int32),
                b[asse, vert].astype(np.float64) * float(self.ex_scale[e]),
            ))

    # ------------------------------------------------------------------

    def random_identity(self, seed, amount=1.0):
        """Coefficienti plausibili. 0 = volto medio, 1 = naturale, oltre 1,5 = caricatura.

        Stesso generatore di gnm-head.js (mulberry32), quindi uno stesso seme
        da' lo stesso volto nel browser e qui. In JS gira su interi a 32 bit:
        qui si usano interi Python mascherati a 32 bit, che danno gli stessi
        bit identici (con numpy uint32 si rischiava di divergere).
        """
        s = int(seed) & 0xFFFFFFFF
        out = np.zeros(self.id_count)

        def prossimo():
            nonlocal s
            s = (s + 0x6D2B79F5) & 0xFFFFFFFF
            t = _imul(s ^ (s >> 15), 1 | s)
            t = ((t + _imul(t ^ (t >> 7), 61 | t)) & 0xFFFFFFFF) ^ t
            t &= 0xFFFFFFFF
            return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0

        for i in range(self.id_count):
            r = prossimo()
            g = np.sqrt(-2 * np.log(1 - r)) * np.cos(2 * np.pi * prossimo())
            out[i] = max(-2.5, min(2.5, g)) * amount
        return out

    def build_identity(self, coef):
        """Precalcola un'identita'. Da rifare solo quando cambia, non a ogni frame."""
        coef = np.asarray(coef, dtype=np.float64)
        peso = coef * self.id_scale                       # (K,)
        attivi = np.nonzero(peso)[0]
        base = self.template.copy()
        if len(attivi):
            # (K,3,V) -> contributo (V,3)
            contrib = np.tensordot(peso[attivi], self.id_basis[attivi].astype(np.float64), axes=(0, 0))
            base += contrib.T
        joints = self.joint_template + np.tensordot(coef, self.joint_basis, axes=(0, 0))
        return {'base': base, 'joints': joints}

    def update(self, identity, expression=None, pose=None):
        """Posizioni finali (V,3): identita' + espressioni + collo/testa/occhi."""
        P = identity['base'].copy()

        if expression:
            for nome, w in expression.items():
                if not w:
                    continue
                i = self.index.get(nome)
                if i is None:
                    continue
                vert, asse, val = self._sparse[i]
                np.add.at(P, (vert, asse), w * val)

        if not pose:
            return P

        locali = [pose.get('neck'), pose.get('head'), pose.get('leftEye'), pose.get('rightEye')]
        if not any(r is not None and any(r) for r in locali):
            return P

        J = identity['joints']
        padre = [-1, 0, 1, 1]          # neck radice, head figlio, i due occhi figli di head
        M = []
        for j in range(4):
            R = _euler(locali[j] if locali[j] is not None else (0.0, 0.0, 0.0))
            p = J[j]
            m = np.zeros((3, 4))
            m[:, :3] = R
            m[:, 3] = p - R @ p        # ruota attorno al proprio joint, non all'origine
            M.append(m if padre[j] < 0 else _mul(M[padre[j]], m))
        M = np.stack(M)                # (4,3,4)

        B = np.tensordot(self.skin, M, axes=(1, 0))        # (V,3,4)
        return np.einsum('vij,vj->vi', B[:, :, :3], P) + B[:, :, 3]


    # ------------------------------------------------------------------
    # Campionamento della superficie: serve a far emergere il volto dalla
    # sfera dell'anima. Ogni particella riceve una CASA fissa sul volto —
    # un triangolo e tre coordinate baricentriche — cosi' resta la stessa
    # particella mentre il volto parla e cambia espressione. Senza questo,
    # a ogni frame le particelle si ridistribuirebbero e si vedrebbe
    # formicolare.
    #
    # Stesso generatore con seme di gnm-head.js: uno stesso seme da' lo
    # stesso campionamento nel browser e qui (verificato, identico).

    def sample_surface(self, count, seed=1, skip=('cornea', 'socket')):
        """count particelle distribuite sulla superficie in proporzione all'area.

        skip: regioni da non campionare. Di default cornea e socket, che sono
        gusci trasparenti e cavita': campionarle metterebbe punti dove l'occhio
        non se li aspetta.
        """
        T = self.triangles
        no = {self.regions.index(s) for s in skip if s in self.regions}
        P = self.template

        a, b, c = T[:, 0], T[:, 1], T[:, 2]
        dentro = ~(np.isin(self.region[a], list(no)) |
                   np.isin(self.region[b], list(no)) |
                   np.isin(self.region[c], list(no)))
        area = np.zeros(len(T))
        u = P[b] - P[a]
        v = P[c] - P[a]
        area[dentro] = np.linalg.norm(np.cross(u[dentro], v[dentro]), axis=1)
        cum = np.cumsum(area)
        tot = float(cum[-1])

        s = int(seed) & 0xFFFFFFFF

        def prossimo():
            nonlocal s
            s = (s + 0x6D2B79F5) & 0xFFFFFFFF
            q = _imul(s ^ (s >> 15), 1 | s)
            q = (((q + _imul(q ^ (q >> 7), 61 | q)) & 0xFFFFFFFF) ^ q) & 0xFFFFFFFF
            return ((q ^ (q >> 14)) & 0xFFFFFFFF) / 4294967296.0

        idx = np.zeros((count, 3), dtype=np.int32)
        bary = np.zeros((count, 3))
        reg = np.zeros(count, dtype=np.uint8)
        for i in range(count):
            x = prossimo() * tot
            lo, hi = 0, len(cum) - 1
            while lo < hi:                      # la stessa ricerca binaria del JS
                m = (lo + hi) >> 1
                if cum[m] > x:
                    hi = m
                else:
                    lo = m + 1
            r1 = np.sqrt(prossimo())
            r2 = prossimo()
            idx[i] = T[lo]
            bary[i] = (1 - r1, r1 * (1 - r2), r1 * r2)
            reg[i] = self.region[T[lo][0]]
        return {'count': count, 'idx': idx, 'bary': bary, 'region': reg}

    def gather(self, samples, src):
        """Porta posizioni o normali dei vertici sulle particelle. (N,3)."""
        idx, bary = samples['idx'], samples['bary']
        return (src[idx[:, 0]] * bary[:, 0:1] +
                src[idx[:, 1]] * bary[:, 1:2] +
                src[idx[:, 2]] * bary[:, 2:3])

    def compute_normals(self, P):
        """Normali per vertice, mediate sui triangoli."""
        N = np.zeros_like(P)
        a, b, c = P[self.triangles[:, 0]], P[self.triangles[:, 1]], P[self.triangles[:, 2]]
        f = np.cross(b - a, c - a)
        for k in range(3):
            np.add.at(N, self.triangles[:, k], f)
        n = np.linalg.norm(N, axis=1, keepdims=True)
        return N / np.where(n == 0, 1, n)

    def render_positions(self, P):
        """(18437,3): aggiunge i 616 duplicati delle cuciture UV, per il rendering."""
        return np.concatenate([P, P[self.dup]], axis=0)


def _imul(a, b):
    """Math.imul di JavaScript: moltiplicazione a 32 bit."""
    return ((a & 0xFFFFFFFF) * (b & 0xFFFFFFFF)) & 0xFFFFFFFF


def _euler(r):
    """Ry * Rx * Rz, come in gnm-head.js.

    x>0 guarda in basso, y>0 verso la sinistra del soggetto,
    z>0 inclina verso la spalla destra del soggetto.
    """
    x, y, z = float(r[0]), float(r[1]), float(r[2])
    cx, sx = np.cos(x), np.sin(x)
    cy, sy = np.cos(y), np.sin(y)
    cz, sz = np.cos(z), np.sin(z)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Ry @ Rx @ Rz


def _mul(A, B):
    """Composizione di due matrici 3x4 (rotazione + traslazione)."""
    out = np.zeros((3, 4))
    out[:, :3] = A[:, :3] @ B[:, :3]
    out[:, 3] = A[:, :3] @ B[:, 3] + A[:, 3]
    return out
