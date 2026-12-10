"""Fusion d'une lecture DATAtourisme avec la saison déjà en base (src/data/marches.json).

L'export DATAtourisme retire les événements passés et les périodes passées des fiches en cours : une lecture seule
ne donne que l'avenir. La saison se garde donc par fusion, jamais par remplacement :
  - fiche lue et déjà en base : la lecture, plus les jours passés de l'ancienne fiche (avant la lecture et avant
    la première période de la nouvelle) ;
  - fiche en base absente de la lecture : gardée si elle est terminée, retirée sinon (dépubliée ou annulée) ;
  - seules les fiches de la saison restent (fin entre la première lecture, le 13 novembre 2026, et le 10 janvier 2027) : après janvier, la saison 2026
    reste figée et ne se mêle pas à la saison 2027 ;
  - une fiche annulée, complète ou qui n'est pas un marché est retirée, même si elle était en base.
"""
import re
from datetime import date, timedelta

DEBUT_SAISON, FIN_SAISON = '2026-11-13', '2027-01-10'
# Sur tout le nom : « ANNULE Marché de Noël », « Marché de Noël (annulé) », « Voyage … COMPLET ».
ANNULE = re.compile(r"annul[ée]|\bcomplet\b", re.I)
# Ce qui se passe AU marché sans être le marché : concert, feu d'artifice, inauguration, sortie organisée…
PAS_UN_MARCHE = re.compile(r"^\W*(concert|feu d|inauguration|spectacle|sortie|offre|jeu de piste|courses|les mascottes|illumination|activit|conte|atelier|un apr[eè]s-midi|chorale|visite|balade|parade|exposition|go[uû]ter|d[ée]fil[ée] de saint|voyage|excursion|animation|la fanfare|fanfare|programme)", re.I)


def ecarte(nom):
    return bool(ANNULE.search(nom) or PAS_UN_MARCHE.search(nom))


def _passe(regles, avant):
    """Périodes d'une ancienne fiche ramenées aux jours antérieurs à `avant`."""
    fin = (date.fromisoformat(avant) - timedelta(days=1)).isoformat()
    return {tuple([r[0], min(r[1], fin)] + list(r[2:])) for r in regles if r[0] < avant}


def fusion(ancien, nouveau, jour):
    """ancien, nouveau : listes de fiches DATAtourisme ; jour : date de la lecture (AAAA-MM-JJ)."""
    par_id = {m['id']: m for m in ancien}
    out = []
    for m in nouveau:
        a = par_id.get(m['id'])
        if a:
            avant = min([jour] + [r[0] for r in m['o']])
            m = dict(m, o=[list(r) for r in sorted({tuple(r) for r in m['o']} | _passe(a['o'], avant))],
                     h=[list(r) for r in sorted({tuple(r) for r in m['h']} | _passe(a['h'], avant))])
            m['s'], m['e'] = min(r[0] for r in m['o']), max(r[1] for r in m['o'])
        out.append(m)
    lus = {m['id'] for m in nouveau}
    out += [a for a in ancien if a['id'] not in lus and a['e'] < jour]
    return [m for m in out if DEBUT_SAISON <= m['e'] <= FIN_SAISON and not ecarte(m['n'])]


if __name__ == '__main__':  # contrôle : python3 scripts/fusion_marches.py
    A = {'id': 'k', 'n': 'Marché de Noël', 's': '2026-11-27', 'e': '2026-12-20', 'o': [['2026-11-27', '2026-12-20', 112, '10:00', '20:00']], 'h': []}
    N = {'id': 'k', 'n': 'Marché de Noël', 's': '2026-12-11', 'e': '2026-12-20', 'o': [['2026-12-11', '2026-12-20', 112, '10:00', '20:00']], 'h': []}
    r = fusion([A, dict(A, id='fini', e='2026-11-29'), dict(A, id='retire'), dict(A, id='x', n='ANNULE Marché de Noël', e='2026-11-29')], [N], '2026-12-10')
    assert [m['id'] for m in r] == ['k', 'fini'], r
    assert r[0]['s'] == '2026-11-27' and r[0]['o'][0] == ['2026-11-27', '2026-12-09', 112, '10:00', '20:00'], r[0]
    assert fusion([], [dict(N, e='2027-11-30'), dict(N, e='2023-12-09')], '2027-02-01') == []
    assert ecarte('Voyage au marché de Noël de Colmar COMPLET') and ecarte('Animations du marché de Noël de Lure') and not ecarte('Marché de Noël de Lure')
    print('ok')
