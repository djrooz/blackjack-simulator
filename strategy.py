# Upcard index order: 2 3 4 5 6 7 8 9 T A
_UPCARD_IDX = {'2':0,'3':1,'4':2,'5':3,'6':4,'7':5,'8':6,'9':7,'T':8,'A':9}

# Action codes:
#  H=Hit, S=Stand, D=Double(else Hit), Ds=Double(else Stand)
#  Rh=Surrender(else Hit), Rs=Surrender(else Stand), Rp=Surrender(else Split/Hit)

_HARD = {
    5:  list('HHHHHHHHHH'),
    6:  list('HHHHHHHHHH'),
    7:  list('HHHHHHHHHH'),
    8:  list('HHHHHHHHHH'),
    9:  ['H','D','D','D','D','H','H','H','H','H'],
    10: ['D','D','D','D','D','D','D','D','H','H'],
    11: ['D','D','D','D','D','D','D','D','D','D'],
    12: ['H','H','S','S','S','H','H','H','H','H'],
    13: ['S','S','S','S','S','H','H','H','H','H'],
    14: ['S','S','S','S','S','H','H','H','H','H'],
    15: ['S','S','S','S','S','H','H','H','Rh','H'],
    16: ['S','S','S','S','S','H','H','Rh','Rh','Rh'],
    17: ['S','S','S','S','S','S','S','S','S','S'],
}

_SOFT = {
    13: ['H','H','H','D','D','H','H','H','H','H'],
    14: ['H','H','H','D','D','H','H','H','H','H'],
    15: ['H','H','D','D','D','H','H','H','H','H'],
    16: ['H','H','D','D','D','H','H','H','H','H'],
    17: ['H','D','D','D','D','H','H','H','H','H'],
    18: ['Ds','Ds','Ds','Ds','Ds','S','S','H','H','H'],
    19: ['S','S','S','S','Ds','S','S','S','S','S'],
    20: ['S','S','S','S','S','S','S','S','S','S'],
}

_PAIRS = {
    'A': ['P','P','P','P','P','P','P','P','P','P'],
    'T': ['S','S','S','S','S','S','S','S','S','S'],
    '9': ['P','P','P','P','P','S','P','P','S','S'],
    '8': ['P','P','P','P','P','P','P','P','P','P'],
    '7': ['P','P','P','P','P','P','H','H','H','H'],
    '6': ['P','P','P','P','P','H','H','H','H','H'],
    '5': ['D','D','D','D','D','D','D','D','H','H'],
    '4': ['H','H','H','P','P','H','H','H','H','H'],
    '3': ['P','P','P','P','P','P','H','H','H','H'],
    '2': ['P','P','P','P','P','P','H','H','H','H'],
}

ACTION_NAMES = {
    'H': 'HIT',
    'S': 'STAND',
    'D': 'DOUBLE DOWN',
    'P': 'SPLIT',
    'R': 'SURRENDER',
}

def _resolve(code: str, can_split: bool, can_double: bool, can_surrender: bool) -> str:
    if code == 'H':
        return 'H'
    if code == 'S':
        return 'S'
    if code == 'D':
        return 'D' if can_double else 'H'
    if code == 'Ds':
        return 'D' if can_double else 'S'
    if code == 'Rh':
        return 'R' if can_surrender else 'H'
    if code == 'Rs':
        return 'R' if can_surrender else 'S'
    if code == 'Rp':
        if can_surrender:
            return 'R'
        return 'P' if can_split else 'H'
    if code == 'P':
        return 'P' if can_split else _fallback_no_split(code)
    return code


def _fallback_no_split(code: str) -> str:
    return 'H'


def get_action(hand, dealer_upcard_rank: str, can_split: bool, can_double: bool, can_surrender: bool) -> str:
    up = dealer_upcard_rank
    if up not in _UPCARD_IDX:
        up = 'T'
    idx = _UPCARD_IDX[up]

    kind, val = hand.strategy_key()

    if kind == 'pair':
        rank = val
        row = _PAIRS.get(rank)
        if row:
            code = row[idx]
            if code == 'P' and not can_split:
                # Treat pair as hard/soft hand
                if hand.is_soft:
                    return _get_hard_soft_action(hand, idx, can_double, can_surrender)
                return _get_hard_soft_action(hand, idx, can_double, can_surrender)
            return _resolve(code, can_split, can_double, can_surrender)

    return _get_hard_soft_action(hand, idx, can_double, can_surrender)


def _get_hard_soft_action(hand, idx: int, can_double: bool, can_surrender: bool) -> str:
    if hand.is_soft:
        total = hand.total
        total = max(13, min(total, 20))
        row = _SOFT.get(total, ['S'] * 10)
        code = row[idx]
        return _resolve(code, False, can_double, hand.can_surrender)
    else:
        total = hand.total
        if total <= 8:
            return 'H'
        if total >= 18:
            return 'S'
        row = _HARD.get(total, ['S'] * 10)
        code = row[idx]
        return _resolve(code, False, can_double, hand.can_surrender)
