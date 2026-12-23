"""
prova.py — collaudo del motore del volto. Da lanciare PRIMA di toccare la rete TD.

    python3 docs/avatar/prova.py /percorso/di/gnm-head.bin

Verifica i numeri misurati sul modello vero (vedi docs/AVATAR-VOLTO.md §9), fa
girare qualche secondo di vita del volto di Gaia e controlla l'emersione dalla
sfera dell'anima. Se tutte le righe dicono ok, il motore e' a posto e puoi
passare a costruire gli operatori.
"""

import sys
import time

import numpy as np

sys.path.insert(0, __file__.rsplit('/', 1)[0])
from gnm_head import GNMHead                     # noqa: E402
from gaia_volto import VoltoDiGaia, Emersione, VISEMI, UMORI  # noqa: E402

ATTESI = {
    'vertex_count': 17821,
    'render_vertex_count': 18437,
    'id_count': 40,
    'espressioni': 68,
    'triangoli': 35324,
    'duplicati': 616,
    'bbox': (0.2554, 0.3415, 0.2387),
    'jaw_mossi': 6278,
    'jaw_max_mm': 13.0,
    'uv_min': 0.0078,
    'uv_max': 0.9986,
}

buoni = 0
cattivi = 0


def verifica(nome, condizione, dettaglio=''):
    global buoni, cattivi
    if condizione:
        buoni += 1
        print(f'  ok    {nome}' + (f'   {dettaglio}' if dettaglio else ''))
    else:
        cattivi += 1
        print(f'  SBAGLIATO  {nome}   {dettaglio}')


def main(percorso):
    print(f'Collaudo del volto — {percorso}\n')

    t0 = time.perf_counter()
    head = GNMHead(percorso)
    print('--- il file ---')
    print(f'  caricato in {(time.perf_counter()-t0)*1000:.0f} ms, versione header {head.header.get("version")}\n')

    print('--- struttura ---')
    verifica('vertici', head.vertex_count == ATTESI['vertex_count'], str(head.vertex_count))
    verifica('vertici di rendering', head.render_vertex_count == ATTESI['render_vertex_count'],
             str(head.render_vertex_count))
    verifica('dimensioni di identita', head.id_count == ATTESI['id_count'], str(head.id_count))
    verifica('blendshape', len(head.expression_names) == ATTESI['espressioni'],
             str(len(head.expression_names)))
    verifica('triangoli', len(head.triangles) == ATTESI['triangoli'], str(len(head.triangles)))
    verifica('duplicati di cucitura', len(head.dup) == ATTESI['duplicati'], str(len(head.dup)))
    verifica('joint', list(head.joint_names) == ['neck', 'head', 'left_eye', 'right_eye'],
             str(list(head.joint_names)))

    print('\n--- il layout (qui si sbaglia) ---')
    bbox = head.template.max(0) - head.template.min(0)
    ok_bbox = np.allclose(bbox, ATTESI['bbox'], atol=2e-4)
    verifica('bounding box del volto medio', ok_bbox,
             f'{np.round(bbox,4)} m, attesi {ATTESI["bbox"]}')
    if not ok_bbox and np.allclose(bbox, [0.5, 0.53, 0.49], atol=0.02):
        print('        ^ hai letto template come planare: e interleaved, template[v*3+asse]')
    verifica('sinistra del soggetto = +X',
             head.joint_template[2][0] > 0 > head.joint_template[3][0],
             f'left_eye x={head.joint_template[2][0]:+.4f}, right_eye x={head.joint_template[3][0]:+.4f}')
    verifica('pesi di skinning a somma 1',
             np.allclose(head.skin.sum(axis=1), 1.0, atol=1e-6),
             f'min {head.skin.sum(axis=1).min():.6f}, max {head.skin.sum(axis=1).max():.6f}')

    print('\n--- le basi ---')
    ident0 = head.build_identity(np.zeros(head.id_count))
    verifica('identita nulla = volto medio',
             np.abs(ident0['base'] - head.template).max() < 1e-12)
    e = head.index['jaw_drop']
    vert, asse, val = head._sparse[e]
    delta = np.zeros((head.vertex_count, 3))
    np.add.at(delta, (vert, asse), 0.4 * val)
    mag = np.linalg.norm(delta, axis=1)
    verifica('jaw_drop 0.4: vertici mossi', int((mag > 1e-5).sum()) == ATTESI['jaw_mossi'],
             f'{int((mag > 1e-5).sum())}, attesi {ATTESI["jaw_mossi"]}')
    verifica('jaw_drop 0.4: spostamento massimo',
             abs(mag.max() * 1000 - ATTESI['jaw_max_mm']) < 0.1,
             f'{mag.max()*1000:.1f} mm, attesi {ATTESI["jaw_max_mm"]}')
    tocchi = [len(np.unique(head._sparse[i][0])) for i in range(len(head.expression_names))]
    print(f'        vertici toccati per blendshape: min {min(tocchi)}, '
          f'mediana {int(np.median(tocchi))}, max {max(tocchi)}')

    print('\n--- UV e duplicati ---')
    verifica('duplicati risolvono a vertici validi',
             head.dup.max() < head.vertex_count,
             f'da {head.dup.min()} a {head.dup.max()}')
    verifica('intervallo UV',
             abs(head.uv.min() - ATTESI['uv_min']) < 1e-3 and abs(head.uv.max() - ATTESI['uv_max']) < 1e-3,
             f'{head.uv.min():.4f} - {head.uv.max():.4f}')
    verifica('indici dei triangoli', head.triangles.max() == head.vertex_count - 1,
             str(head.triangles.max()))
    verifica('indici UV dei triangoli', head.tri_uv.max() == head.render_vertex_count - 1,
             str(head.tri_uv.max()))

    print('\n--- le mappe di Gaia ---')
    noti = set(head.expression_names)
    ignoti = set()
    for d in list(VISEMI.values()) + list(UMORI.values()):
        ignoti |= set(d) - noti
    verifica('tutti i nomi usati esistono nel modello', not ignoti, str(ignoti) if ignoti else '')

    print('\n--- quanto costa ---')
    coef = head.random_identity(7, 1.0)
    ident = head.build_identity(coef)
    espr = {k: 0.3 for k in list(head.expression_names)[:13]}
    posa = {'neck': (0.01, 0.03, 0.0), 'head': (-0.02, 0.05, 0.01)}
    for _ in range(3):
        head.update(ident, espr, posa)
    t0 = time.perf_counter()
    for _ in range(30):
        head.update(ident, espr, posa)
    per_frame = (time.perf_counter() - t0) / 30 * 1000
    t0 = time.perf_counter()
    for _ in range(10):
        head.build_identity(coef)
    per_identita = (time.perf_counter() - t0) / 10 * 1000
    print(f'  build_identity (solo quando cambia): {per_identita:.2f} ms')
    print(f'  update con 13 shape e posa:          {per_frame:.2f} ms  '
          f'-> {1000/per_frame:.0f} fps teorici')
    verifica('sta nel frame a 60 fps', per_frame < 16.0, f'{per_frame:.2f} ms')

    print('\n--- il volto di Gaia, dieci secondi ---')
    g = VoltoDiGaia(head, seme=7)
    anima = {'stress': 0.2, 'calm': 0.6, 'social': 0.4, 'curiosity': 0.3, 'energy': 0.45}
    dt = 1 / 60
    blink = 0
    prec = 0.0
    for _ in range(600):
        p = g.pesi(dt, anima)
        oc = p.get('eyes_closed_l', 0.0)
        if oc > 0.5 >= prec:
            blink += 1
        prec = oc
    verifica('ammicca', 1 <= blink <= 8, f'{blink} volte in 10 s')
    verifica('i pesi restano in 0..1', all(0.0 <= v <= 1.0 for v in p.values()),
             f'massimo {max(p.values()):.2f}')
    durata = g.parla_testo('Buonasera, la casa sta sognando')
    mascella = []
    for _ in range(int(durata / dt) + 30):
        mascella.append(g.pesi(dt, anima).get('jaw_drop', 0.0))
    verifica('parla e poi richiude la bocca',
             max(mascella) > 0.3 and mascella[-1] < 0.05,
             f'massimo {max(mascella):.2f}, a fine frase {mascella[-1]:.3f}')

    print('\n--- il volto emerge dalla sfera dell\'anima ---')
    n = 8000
    em = Emersione(head, n, seme=99,
                   skip=('cornea', 'socket', 'gums', 'teeth', 'tongue'),
                   ordine='dal centro')
    centro_sfera = np.array([0.0, 0.24, 0.02])
    rng = np.random.RandomState(4)
    d = rng.normal(size=(n, 3))
    sfera = centro_sfera + 0.30 * d / np.linalg.norm(d, axis=1)[:, None]
    P, _ = g.frame(dt, anima)
    casa = head.gather(em.campioni, P)

    verifica('a k=0 sono esattamente la sfera',
             np.allclose(em.posizioni(sfera, casa, 0.0), sfera, atol=1e-12))
    verifica('a k=1 sono esattamente il volto',
             np.allclose(em.posizioni(sfera, casa, 1.0), casa, atol=1e-12))

    dist = [float(np.linalg.norm(em.posizioni(sfera, casa, k / 100) - casa, axis=1).mean())
            for k in range(101)]
    verifica('la distanza dal volto cala sempre, senza andirivieni',
             all(dist[i + 1] <= dist[i] + 1e-12 for i in range(100)),
             f'da {dist[0]*100:.1f} cm a {dist[-1]*1e6:.0f} nm')

    r = np.linalg.norm(em.casa - em.casa.mean(0), axis=1)
    dentro = r < np.percentile(r, 20)
    bordo = r > np.percentile(r, 80)
    meta = em.posizioni(sfera, casa, 0.25)
    d_dentro = float(np.linalg.norm(meta[dentro] - casa[dentro], axis=1).mean())
    d_bordo = float(np.linalg.norm(meta[bordo] - casa[bordo], axis=1).mean())
    verifica('si forma dal centro verso fuori', d_dentro < d_bordo * 0.85,
             f'a meta strada: centro {d_dentro*100:.1f} cm, bordi {d_bordo*100:.1f} cm')

    t0 = time.perf_counter()
    for i in range(30):
        Pi, _ = g.frame(dt, anima)
        em.posizioni(sfera, head.gather(em.campioni, Pi), 0.5)
    per_em = (time.perf_counter() - t0) / 30 * 1000
    print(f'  frame intero (volto + {n} particelle): {per_em:.2f} ms')
    verifica('l\'emersione sta nel frame a 60 fps', per_em < 16.0, f'{per_em:.2f} ms')

    print(f'\n{buoni} controlli passati, {cattivi} falliti.')
    if cattivi:
        print('\nNON costruire operatori finche non sono tutti a posto.')
        return 1
    print('\nTutto a posto. Resta una domanda sola (AVATAR-VOLTO.md §9):')
    print('  il TTS di Gaia espone fonemi e durate (Piper) oppure no?')
    print('Dove appendere il volto non e\' piu\' in dubbio: emerge dalla sfera')
    print('dell\'anima, quindi vive dentro Visuals/soul_geo.')
    return 0


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
