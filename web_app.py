import uuid
from flask import Flask, session, jsonify, request, render_template
from cards import Shoe, Hand, Card, SUIT_SYMBOLS
from strategy import get_action
import rules as _rules

app = Flask(__name__)
import os
app.secret_key = os.environ.get('SECRET_KEY', 'bj-demo-2024')

_sessions: dict = {}

_HILO = {'2':1,'3':1,'4':1,'5':1,'6':1,'7':0,'8':0,'9':0,
         'T':-1,'J':-1,'Q':-1,'K':-1,'A':-1}
_NAMES = {'H':'HIT','S':'STAND','D':'DOUBLE','P':'SPLIT','R':'SURRENDER'}
SHUFFLE_AT = 75


def _dr(rank: str) -> str:
    return '10' if rank in ('T','J','Q','K') else rank


def _card_json(card: Card, hidden=False) -> dict:
    if hidden:
        return {'hidden': True}
    return {
        'hidden': False,
        'rank': _dr(card.rank),
        'symbol': SUIT_SYMBOLS[card.suit],
        'red': card.suit in ('H','D'),
    }


def _hand_json(hand: Hand, hide_hole=False) -> dict:
    cards = [_card_json(c, hidden=(hide_hole and i == 1))
             for i, c in enumerate(hand.cards)]
    return {
        'cards': cards,
        'total_str': f'{hand.cards[0].value} + ?' if hide_hole else str(hand.total),
        'total': hand.total,
        'bet': hand.bet,
        'doubled': hand.doubled,
        'surrendered': hand.surrendered,
        'is_bust': hand.is_bust,
        'is_blackjack': hand.is_blackjack,
    }


def _tc(g: dict) -> float:
    return g['rc'] / max(g['shoe'].remaining / 52.0, 0.5)


def _hilo(g: dict, card: Card):
    g['rc'] += _HILO.get(card.rank, 0)


def _surr_ok(g: dict) -> bool:
    ph, dh = g['player_hands'], g['dealer_hand']
    if not ph or dh is None:
        return False
    hand = ph[g['active_idx']]
    return dh.cards[0].bj_rank != 'A' and hand.can_surrender


def _correct(g: dict) -> str:
    hand = g['player_hands'][g['active_idx']]
    upcard = g['dealer_hand'].cards[0]
    n = len(g['player_hands'])
    can_sp = hand.is_pair and n < 4 and not hand.split_from_aces
    return get_action(hand, upcard.bj_rank, can_sp, hand.can_double, _surr_ok(g))


def _state(g: dict) -> dict:
    st = g['state']
    hide = (st == 'player')

    hands_json = []
    for i, h in enumerate(g['player_hands']):
        hj = _hand_json(h)
        hj['active'] = (i == g['active_idx'] and st == 'player')
        hj['result'] = next((r for r in g['results'] if r['idx'] == i), None)
        hands_json.append(hj)

    acts = {}
    if st == 'player' and g['player_hands']:
        h = g['player_hands'][g['active_idx']]
        n = len(g['player_hands'])
        acts = {
            'H': bool(h.can_hit),
            'S': bool(not h.stood and not h.is_bust),
            'D': bool(h.can_double and h.bet <= g['bankroll']),
            'P': bool(h.is_pair and n < 4 and not h.split_from_aces and h.bet <= g['bankroll']),
            'R': bool(_surr_ok(g)),
        }

    edge = -(g['net'] / g['wagered'] * 100) if g['wagered'] > 0 else None
    acc  = (g['correct'] / g['decisions'] * 100) if g['decisions'] > 0 else None

    return {
        'state': st,
        'bankroll': g['bankroll'],
        'bet': g['bet'],
        'dealer': _hand_json(g['dealer_hand'], hide_hole=hide) if g['dealer_hand'] else None,
        'hands': hands_json,
        'active_idx': g['active_idx'],
        'msg': g['msg'],
        'fb': g['fb'],
        'fb_ok': g['fb_ok'],
        'actions': acts,
        'rc': g['rc'],
        'tc': round(_tc(g), 1),
        'cards_left': g['shoe'].remaining,
        'decks_left': round(g['shoe'].remaining / 52.0, 1),
        'hands_played': g['hands_played'],
        'edge': round(edge, 3) if edge is not None else None,
        'accuracy': round(acc, 1) if acc is not None else None,
        'decisions': g['decisions'],
        'correct_count': g['correct'],
        'history': g['history'][-50:],
    }


def _new_game(bankroll: float = 1000.0) -> dict:
    sid = str(uuid.uuid4())
    session['sid'] = sid
    g = {
        'shoe': Shoe(), 'rc': 0,
        'bankroll': bankroll, 'bet': 10,
        'player_hands': [], 'dealer_hand': None,
        'active_idx': 0, 'state': 'idle',
        'results': [], 'hole_counted': False,
        'hands_played': 0, 'wagered': 0.0, 'net': 0.0,
        'decisions': 0, 'correct': 0,
        'msg': 'Welcome! Place a bet and deal.',
        'fb': '', 'fb_ok': True, 'history': [],
    }
    _sessions[sid] = g
    return g


def _get_game() -> dict:
    sid = session.get('sid')
    return _sessions[sid] if (sid and sid in _sessions) else _new_game()


def _advance(g: dict):
    g['active_idx'] += 1
    if g['active_idx'] >= len(g['player_hands']):
        _dealer_play(g)
    else:
        h = g['player_hands'][g['active_idx']]
        if h.split_from_aces and len(h.cards) >= 2:
            h.stood = True
            _advance(g)


def _dealer_play(g: dict):
    g['state'] = 'result'
    if not g['hole_counted']:
        _hilo(g, g['dealer_hand'].cards[1])
        g['hole_counted'] = True

    if any(not h.is_bust and not h.surrendered for h in g['player_hands']):
        while g['dealer_hand'].total < 17:
            c = g['shoe'].deal()
            g['dealer_hand'].add_card(c)
            _hilo(g, c)

    dt, dbust = g['dealer_hand'].total, g['dealer_hand'].is_bust
    g['results'] = []
    total_net = 0.0
    for i, h in enumerate(g['player_hands']):
        if h.surrendered:        out, net = 'surrender', -h.bet / 2
        elif h.is_bust:          out, net = 'loss',      -h.bet
        elif dbust or h.total>dt: out, net = 'win',      h.bet
        elif h.total == dt:      out, net = 'push',      0.0
        else:                    out, net = 'loss',      -h.bet
        g['results'].append({'idx': i, 'outcome': out, 'net': net})
        total_net += net

    g['bankroll'] += sum(h.bet for h in g['player_hands']) + total_net
    _finish(g)


def _finish(g: dict):
    if not g['hole_counted'] and g['dealer_hand']:
        _hilo(g, g['dealer_hand'].cards[1])
        g['hole_counted'] = True

    g['wagered'] += sum(g['player_hands'][r['idx']].bet for r in g['results'])
    g['net']     += sum(r['net'] for r in g['results'])
    g['hands_played'] += 1

    _M = {'blackjack':'BLACKJACK! Pays 3:2','win':'You win!',
          'push':'Push — tie!','loss':'Dealer wins.','surrender':'Surrendered.'}
    outcomes = [r['outcome'] for r in g['results']]
    g['msg'] = (_M.get(outcomes[0], '') if len(outcomes) == 1
                else ' | '.join(f'H{i+1}: {_M.get(o,"")}' for i, o in enumerate(outcomes)))
    g['state'] = 'idle'


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/state')
def api_state():
    return jsonify(_state(_get_game()))


@app.route('/api/new', methods=['POST'])
def api_new():
    data = request.get_json(silent=True) or {}
    return jsonify(_state(_new_game(float(data.get('bankroll', 1000.0)))))


@app.route('/api/deal', methods=['POST'])
def api_deal():
    g = _get_game()
    if g['state'] != 'idle':
        return jsonify({'error': 'busy'}), 400

    data = request.get_json(silent=True) or {}
    bet = max(1.0, min(float(data.get('bet', g['bet'])), g['bankroll']))
    g['bet'] = bet
    g['fb'] = ''
    g['results'] = []
    g['hole_counted'] = False

    if g['shoe'].needs_reshuffle or g['shoe'].remaining < SHUFFLE_AT:
        g['shoe'].reshuffle()
        g['rc'] = 0

    ph = Hand(bet=bet)
    dh = Hand()
    g['dealer_hand'] = dh
    g['player_hands'] = [ph]
    g['active_idx'] = 0
    g['bankroll'] -= bet

    c = g['shoe'].deal(); ph.add_card(c); _hilo(g, c)
    c = g['shoe'].deal(); dh.add_card(c); _hilo(g, c)
    c = g['shoe'].deal(); ph.add_card(c); _hilo(g, c)
    c = g['shoe'].deal(); dh.add_card(c)  # hole card — counted later

    upcard = dh.cards[0]

    # Dealer peek
    if upcard.bj_rank in ('T','A') and dh.is_blackjack:
        _hilo(g, dh.cards[1])
        g['hole_counted'] = True
        g['state'] = 'result'
        if ph.is_blackjack:
            g['results'] = [{'idx':0,'outcome':'push','net':0.0}]
            g['bankroll'] += bet
        else:
            g['results'] = [{'idx':0,'outcome':'loss','net':-bet}]
        _finish(g)
        return jsonify(_state(g))

    if ph.is_blackjack:
        net = bet * _rules.BLACKJACK_PAYS
        g['results'] = [{'idx':0,'outcome':'blackjack','net':net}]
        g['bankroll'] += bet + net
        g['state'] = 'result'
        _finish(g)
        return jsonify(_state(g))

    g['state'] = 'player'
    g['msg'] = 'Your turn.'
    return jsonify(_state(g))


@app.route('/api/action', methods=['POST'])
def api_action():
    g = _get_game()
    if g['state'] != 'player':
        return jsonify({'error': 'not player turn'}), 400

    data = request.get_json(silent=True) or {}
    code = data.get('action','').upper()
    if code not in ('H','S','D','P','R'):
        return jsonify({'error': 'invalid action'}), 400

    hand = g['player_hands'][g['active_idx']]
    cor  = _correct(g)
    ok   = (code == cor)

    # Log decision
    cards_s = ' '.join(_dr(c.rank) for c in hand.cards)
    up_s    = _dr(g['dealer_hand'].cards[0].rank)
    g['decisions'] += 1
    if ok: g['correct'] += 1
    g['history'].append({'ok':ok,'cards':cards_s,'up':up_s,
                         'chosen':_NAMES.get(code,code),'correct':_NAMES.get(cor,cor)})
    g['fb']    = (f'✓  Correct — {_NAMES[code]}' if ok
                  else f'✗  Wrong!   Correct: {_NAMES[cor]}')
    g['fb_ok'] = ok

    if code == 'H':
        c = g['shoe'].deal(); hand.add_card(c); _hilo(g, c)
        if hand.is_bust or not hand.can_hit:
            _advance(g)

    elif code == 'S':
        hand.stood = True
        _advance(g)

    elif code == 'D':
        if not hand.can_double or hand.bet > g['bankroll']:
            return jsonify({'error':'cannot double'}), 400
        g['bankroll'] -= hand.bet
        hand.bet *= 2
        hand.doubled = True
        c = g['shoe'].deal(); hand.add_card(c); _hilo(g, c)
        _advance(g)

    elif code == 'R':
        if not _surr_ok(g):
            return jsonify({'error':'cannot surrender'}), 400
        hand.surrendered = True
        _advance(g)

    elif code == 'P':
        if not hand.is_pair or len(g['player_hands']) >= 4:
            return jsonify({'error':'cannot split'}), 400
        sc = hand.cards.pop()
        is_aces = (hand.cards[0].rank == 'A')
        nh = Hand(bet=hand.bet, from_split=True, split_from_aces=is_aces)
        nh.add_card(sc)
        hand.from_split = True
        hand.split_from_aces = is_aces
        c = g['shoe'].deal(); hand.add_card(c); _hilo(g, c)
        c = g['shoe'].deal(); nh.add_card(c);   _hilo(g, c)
        g['bankroll'] -= nh.bet
        g['player_hands'].insert(g['active_idx'] + 1, nh)
        if is_aces:
            hand.stood = True
            _advance(g)

    return jsonify(_state(g))


if __name__ == '__main__':
    import os
    app.secret_key = os.environ.get('SECRET_KEY', app.secret_key)
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
