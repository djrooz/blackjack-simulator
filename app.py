import tkinter as tk
import sys, os

sys.path.insert(0, os.path.dirname(__file__))

from cards import Shoe, Hand, SUIT_SYMBOLS
from engine import HandResult
from strategy import get_action
import rules as _rules

# ── Palette ──────────────────────────────────────────────────────────
FELT     = '#1e7a42'
FELT_DK  = '#145732'
FELT_BD  = '#0b3d1f'
GOLD     = '#d4af37'
GOLD_DK  = '#8a6b10'
CARD_CR  = '#fafaf2'
CARD_DN  = '#c0d4ee'
SHADOW_C = '#093318'
RED_C    = '#c41a1a'
BLK_C    = '#0d0d0d'
DIM_C    = '#b8ccb8'
DIM_TXT  = '#778877'

# ── Fonts ────────────────────────────────────────────────────────────
F_RANK   = ('Arial', 20, 'bold')
F_RANK10 = ('Arial', 15, 'bold')
F_SL     = ('Arial', 26)
F_SUIT   = ('Arial', 13)
F_TINY   = ('Arial',  9)
F_SMALL  = ('Arial', 10)
F_LABEL  = ('Arial', 11, 'bold')
F_STATUS = ('Arial', 12, 'bold')
F_BET    = ('Arial', 11)
F_COUNT  = ('Arial', 18, 'bold')
F_CNT_SM = ('Arial',  9)
F_LOG    = ('Courier', 10)
F_ACC    = ('Arial', 10, 'bold')

CARD_W, CARD_H, CARD_R = 80, 112, 9
SHUFFLE_THRESHOLD = 100
_HILO = {'2':1,'3':1,'4':1,'5':1,'6':1,'7':0,'8':0,'9':0,
          'T':-1,'J':-1,'Q':-1,'K':-1,'A':-1}
_ACTION_EN = {'H':'HIT','S':'STAND','D':'DOUBLE','P':'SPLIT','R':'SURRENDER'}
STATE_IDLE, STATE_PLAYER, STATE_RESULT = 'idle','player','result'
_CHIP_COL = {10:'#cc2222', 50:'#1a4ecc'}

# ── Drawing helpers ───────────────────────────────────────────────────

def rrect(cv, x, y, w, h, r=8, **kw):
    pts = (x+r,y, x+w-r,y, x+w,y, x+w,y+r,
           x+w,y+h-r, x+w,y+h, x+w-r,y+h, x+r,y+h,
           x,y+h, x,y+h-r, x,y+r, x,y, x+r,y)
    return cv.create_polygon(pts, smooth=True, **kw)

def _dr(rank):
    return '10' if rank == 'T' else rank

def _suit_col(card, dim=False):
    if dim: return DIM_TXT
    return RED_C if card.suit in ('H','D') else BLK_C

def draw_card(cv, x, y, card=None, face_down=False, highlight=False, dim=False):
    rrect(cv, x+4, y+4, CARD_W, CARD_H, CARD_R, fill=SHADOW_C, outline='')
    face_fill = CARD_DN if face_down else (DIM_C if dim else CARD_CR)
    out_col   = GOLD if highlight else ('#888888' if dim else '#aaaaaa')
    rrect(cv, x, y, CARD_W, CARD_H, CARD_R,
          fill=face_fill, outline=out_col, width=3 if highlight else 1)
    if face_down:
        for row in range(3):
            for col in range(2):
                bx, by = x+16+col*28, y+22+row*26
                pts = (bx,by-8, bx+8,by, bx,by+8, bx-8,by)
                cv.create_polygon(pts, fill='#3366aa', outline='#224488', width=1)
        return
    if card is None: return
    col   = _suit_col(card, dim)
    dr    = _dr(card.rank)
    frank = F_RANK10 if dr == '10' else F_RANK
    cv.create_text(x+6,        y+4,           anchor='nw', text=dr,                     font=frank, fill=col)
    cv.create_text(x+6,        y+26,          anchor='nw', text=SUIT_SYMBOLS[card.suit], font=F_SUIT, fill=col)
    cv.create_text(x+CARD_W//2, y+CARD_H//2+4, anchor='center',
                   text=SUIT_SYMBOLS[card.suit], font=F_SL, fill=col)
    cv.create_text(x+CARD_W-5, y+CARD_H-4,   anchor='se', text=dr, font=F_TINY, fill=col)

def draw_hand(cv, cards, x, y, hide_hole=False, highlight=False, dim=False):
    if not cards: return
    n   = len(cards)
    gap = min(30, max(18, (580-x-CARD_W) // max(n-1,1)))
    for i, c in enumerate(cards):
        draw_card(cv, x+i*gap, y, c,
                  face_down=(i==1 and hide_hole),
                  highlight=(highlight and not dim), dim=dim)

def draw_chip(cv, x, y, bet):
    r  = 16
    bg = _CHIP_COL.get(int(bet), '#886622')
    cv.create_oval(x-r,y-r,x+r,y+r, fill=bg, outline='#eeeeee', width=2)
    cv.create_oval(x-r+4,y-r+4,x+r-4,y+r-4, fill='', outline='#ffffff', width=1)
    cv.create_text(x, y, text=f'${int(bet)}', font=('Arial',8,'bold'), fill='white')

# ── Login dialog ──────────────────────────────────────────────────────

def ask_name(root) -> str:
    dlg = tk.Toplevel(root)
    dlg.title('Blackjack'); dlg.resizable(False,False)
    dlg.grab_set(); dlg.configure(bg=FELT_BD)
    dlg.protocol('WM_DELETE_WINDOW', lambda: None)
    hdr = tk.Canvas(dlg, width=360, height=70, bg=FELT_BD, highlightthickness=0)
    hdr.pack()
    hdr.create_text(180, 35, text='♠  BLACKJACK  ♥', font=('Georgia',20,'bold'), fill=GOLD)
    tk.Label(dlg, text='Enter your name:', font=('Arial',12), bg=FELT_BD, fg='#cccccc').pack(padx=40, pady=(16,6))
    nv = tk.StringVar()
    e  = tk.Entry(dlg, textvariable=nv, font=('Arial',14), justify='center', width=22,
                  bg='#0d3d22', fg='white', insertbackground='white', relief='flat', bd=4)
    e.pack(padx=40, pady=6); e.focus_set()
    res = {'v':''}
    def ok(evt=None):
        n = nv.get().strip()
        if n: res['v']=n; dlg.destroy()
    tk.Button(dlg, text='START GAME', font=('Arial',12,'bold'),
              bg=GOLD, fg='#0d0d0d', relief='flat', padx=20, pady=8, cursor='hand2',
              activebackground=GOLD_DK, command=ok).pack(pady=(10,24))
    e.bind('<Return>', ok)
    root.wait_window(dlg)
    return res['v'] or 'Player'

# ── App ───────────────────────────────────────────────────────────────

class BlackjackApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.withdraw()
        self.configure(bg=FELT_BD)
        self.resizable(False, False)

        self.player_name = ask_name(self)
        self.title(f'Blackjack  —  {self.player_name}')
        self.deiconify()

        self.shoe = Shoe()
        self.running_count = 0
        self._hole_counted = False

        self.state         = STATE_IDLE
        self.player_hands: list[Hand] = []
        self.dealer_hand:  Hand | None = None
        self.active_idx    = 0
        self.round_results: list[HandResult] = []

        self.decisions_total   = 0
        self.decisions_correct = 0

        self.bankroll     = tk.DoubleVar(value=1000.0)
        self.bet_amount   = tk.IntVar(value=10)
        self.status_var   = tk.StringVar(value=f'Welcome, {self.player_name}!  Place a bet and deal.')
        self.feedback_var = tk.StringVar(value='')

        self.total_wagered = 0.0
        self.total_net     = 0.0
        self.hands_played  = 0

        self._build_ui()

    # ── UI ───────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Two-column main container ──
        main = tk.Frame(self, bg=FELT_BD)
        main.pack(fill='both', expand=True)

        # ════════════════════════════
        # LEFT: game canvas + controls
        # ════════════════════════════
        left = tk.Frame(main, bg=FELT_BD)
        left.pack(side='left', fill='both')

        self.cv = tk.Canvas(left, width=640, height=415,
                            bg=FELT, highlightthickness=0)
        self.cv.pack(padx=(8,4), pady=(8,0))

        # Status row
        sf = tk.Frame(left, bg=FELT_BD); sf.pack(fill='x', padx=8, pady=(3,0))
        tk.Label(sf, textvariable=self.status_var, font=F_STATUS,
                 bg=FELT_BD, fg='white').pack(side='left')
        self.stats_lbl = tk.Label(sf, text='', font=F_SMALL, bg=FELT_BD, fg='#aaffaa')
        self.stats_lbl.pack(side='right')

        # Feedback row
        self.fb_lbl = tk.Label(left, textvariable=self.feedback_var,
                               font=('Arial',11,'bold'), bg=FELT_BD, fg='white',
                               padx=8, anchor='w')
        self.fb_lbl.pack(fill='x')

        # Bet row
        bf = tk.Frame(left, bg=FELT_BD); bf.pack(padx=8, pady=3, anchor='w')
        tk.Label(bf, text='BET:', font=F_BET, bg=FELT_BD, fg='#aaaaaa').pack(side='left', padx=(0,4))
        for amt, bg in ((10,'#cc2222'),(50,'#1a4ecc')):
            tk.Button(bf, text=f'${amt}', font=('Arial',12,'bold'), width=5,
                      bg=bg, fg='white', relief='flat', cursor='hand2',
                      activebackground='#333333',
                      command=lambda a=amt: self.bet_amount.set(a)).pack(side='left', padx=3)
        tk.Label(bf, textvariable=self.bet_amount, font=('Arial',12,'bold'),
                 bg=FELT_BD, fg=GOLD, width=4).pack(side='left', padx=(6,2))
        tk.Label(bf, text='selected', font=('Arial',9), bg=FELT_BD, fg='#666666').pack(side='left')
        tk.Label(bf, textvariable=self.bankroll, font=('Arial',13,'bold'),
                 bg=FELT_BD, fg=GOLD).pack(side='right', padx=(0,4))
        tk.Label(bf, text='BANKROLL: $', font=F_BET, bg=FELT_BD, fg='#aaaaaa').pack(side='right')

        # Action buttons
        af = tk.Frame(left, bg=FELT_BD); af.pack(pady=(4,8), padx=8, anchor='w')
        self.deal_btn   = self._mkbtn(af,'DEAL',      self._deal,          bg=GOLD,    fg='#0d0d0d', w=10)
        self.hit_btn    = self._mkbtn(af,'HIT',       lambda:self._action('H'))
        self.stand_btn  = self._mkbtn(af,'STAND',     lambda:self._action('S'))
        self.double_btn = self._mkbtn(af,'DOUBLE',    lambda:self._action('D'))
        self.split_btn  = self._mkbtn(af,'SPLIT',     lambda:self._action('P'))
        self.surr_btn   = self._mkbtn(af,'SURRENDER', lambda:self._action('R'), w=11)
        self._update_buttons()

        # ════════════════════════════
        # RIGHT: count panel + history
        # ════════════════════════════
        right = tk.Frame(main, bg=FELT_BD, width=300)
        right.pack(side='right', fill='both', expand=True, padx=(0,8), pady=8)
        right.pack_propagate(False)

        self._build_count_panel(right)

        tk.Frame(right, bg=GOLD, height=1).pack(fill='x', pady=4)

        self._build_history_panel(right)

    def _mkbtn(self, p, label, cmd, bg='#1b5e20', fg='white', w=9):
        b = tk.Button(p, text=label, width=w, font=F_LABEL,
                      bg=bg, fg=fg, relief='flat', cursor='hand2',
                      activebackground='#2e7d32' if bg!= GOLD else GOLD_DK,
                      activeforeground=fg, command=cmd)
        b.pack(side='left', padx=3)
        return b

    def _build_count_panel(self, parent):
        pf = tk.Frame(parent, bg=FELT_BD)
        pf.pack(fill='x', padx=4)

        # Title
        tk.Label(pf, text='HI-LO COUNT', font=('Arial',10,'bold'),
                 bg=FELT_BD, fg=GOLD).pack(pady=(6,4))
        tk.Frame(pf, bg='#224422', height=1).pack(fill='x', padx=6, pady=0)

        # Running count
        rf = tk.Frame(pf, bg=FELT_BD); rf.pack(fill='x', padx=10, pady=(6,0))
        tk.Label(rf, text='Running:', font=F_CNT_SM, bg=FELT_BD, fg='#aaaaaa').pack(side='left')
        self.rc_lbl = tk.Label(rf, text='+0', font=F_COUNT, bg=FELT_BD, fg='white', width=5)
        self.rc_lbl.pack(side='right')

        # True count
        tf = tk.Frame(pf, bg=FELT_BD); tf.pack(fill='x', padx=10, pady=(2,0))
        tk.Label(tf, text='True:', font=F_CNT_SM, bg=FELT_BD, fg='#aaaaaa').pack(side='left')
        self.tc_lbl = tk.Label(tf, text='+0.0', font=F_COUNT, bg=FELT_BD, fg='white', width=5)
        self.tc_lbl.pack(side='right')

        tk.Frame(pf, bg='#224422', height=1).pack(fill='x', padx=6, pady=6)

        # Decks left
        df = tk.Frame(pf, bg=FELT_BD); df.pack(fill='x', padx=10)
        tk.Label(df, text='Decks left:', font=F_CNT_SM, bg=FELT_BD, fg='#777777').pack(side='left')
        self.decks_lbl = tk.Label(df, text='6.0', font=F_CNT_SM, bg=FELT_BD, fg='#cccccc')
        self.decks_lbl.pack(side='right')

        # Progress bar
        bar_frame = tk.Frame(pf, bg='#1a4422', height=10)
        bar_frame.pack(fill='x', padx=10, pady=4)
        bar_frame.pack_propagate(False)
        self.bar_fill = tk.Frame(bar_frame, bg='#22cc44', height=10)
        self.bar_fill.place(x=0, y=0, relheight=1.0, relwidth=1.0)

        # Cards left
        cf = tk.Frame(pf, bg=FELT_BD); cf.pack(fill='x', padx=10, pady=(0,4))
        tk.Label(cf, text='Cards left:', font=F_CNT_SM, bg=FELT_BD, fg='#555555').pack(side='left')
        self.cards_lbl = tk.Label(cf, text='312', font=F_CNT_SM, bg=FELT_BD, fg='#aaaaaa')
        self.cards_lbl.pack(side='right')

        # Shuffle warning
        self.shuffle_lbl = tk.Label(pf, text='', font=('Arial',9,'bold'),
                                    bg=FELT_BD, fg='#ff4444')
        self.shuffle_lbl.pack(pady=(0,6))

        # Player name
        tk.Label(pf, text=self.player_name, font=('Arial',9,'italic'),
                 bg=FELT_BD, fg='#446644').pack(pady=(0,4))

    def _build_history_panel(self, parent):
        hf = tk.Frame(parent, bg=FELT_BD)
        hf.pack(fill='both', expand=True, padx=4)

        # Header
        hdr = tk.Frame(hf, bg=FELT_BD); hdr.pack(fill='x')
        tk.Label(hdr, text='DECISIONS', font=F_LABEL, bg=FELT_BD, fg=GOLD).pack(side='left')
        self.acc_lbl = tk.Label(hdr, text='Accuracy: —', font=F_ACC, bg=FELT_BD, fg=GOLD)
        self.acc_lbl.pack(side='right')

        # Text widget
        tf = tk.Frame(hf, bg='#071a0e'); tf.pack(fill='both', expand=True, pady=(3,0))
        sb = tk.Scrollbar(tf, orient='vertical', bg=FELT_BD)
        self.log_txt = tk.Text(tf, font=F_LOG, bg='#071a0e', fg='#aabbaa',
                               relief='flat', state='disabled', yscrollcommand=sb.set,
                               padx=5, pady=4, wrap='none',
                               selectbackground='#1a5c2a')
        sb.config(command=self.log_txt.yview)
        sb.pack(side='right', fill='y')
        self.log_txt.pack(fill='both', expand=True)
        self.log_txt.tag_config('ok',    foreground='#22dd77')
        self.log_txt.tag_config('wrong', foreground='#ff5555')

    def _update_count_display(self):
        rc  = self.running_count
        tc  = self._true_count()
        rem = self.shoe.remaining / 52.0
        col = self._count_color()

        self.rc_lbl.config(text=f'{rc:+d}',   fg=col)
        self.tc_lbl.config(text=f'{tc:+.1f}', fg=col)
        self.decks_lbl.config(text=f'{rem:.1f}')
        self.cards_lbl.config(text=str(self.shoe.remaining))

        pct     = self.shoe.remaining / (52*6)
        bar_col = '#22cc44' if pct>0.4 else ('#ffaa22' if pct>0.2 else '#ff4444')
        self.bar_fill.place(relwidth=max(pct,0.0))
        self.bar_fill.config(bg=bar_col)

        if self.shoe.remaining < SHUFFLE_THRESHOLD:
            self.shuffle_lbl.config(text='SHUFFLE NOW!', fg='#ff4444')
        elif self.shoe.remaining < SHUFFLE_THRESHOLD+30:
            self.shuffle_lbl.config(text='SHUFFLE SOON', fg='#ffaa33')
        else:
            self.shuffle_lbl.config(text='')

    # ── Hi-Lo ────────────────────────────────────────────────────────

    def _count(self, card):
        self.running_count += _HILO.get(card.rank, 0)

    def _true_count(self) -> float:
        return self.running_count / max(self.shoe.remaining/52.0, 0.5)

    def _count_color(self) -> str:
        tc = self._true_count()
        if tc >= 3: return '#22ff88'
        if tc >= 2: return '#88ff44'
        if tc >= 1: return '#ddff44'
        if tc <=-3: return '#ff3333'
        if tc <=-2: return '#ff6633'
        if tc <=-1: return '#ffaa33'
        return '#ffffff'

    # ── Decision log ─────────────────────────────────────────────────

    def _surr_allowed(self) -> bool:
        if self.dealer_hand is None: return False
        upcard = self.dealer_hand.cards[0]
        hand   = self._active_hand()
        return upcard.bj_rank != 'A' and hand is not None and hand.can_surrender

    def _get_correct(self) -> str:
        hand   = self._active_hand()
        upcard = self.dealer_hand.cards[0]
        n      = len(self.player_hands)
        can_sp = hand.is_pair and n<4 and not hand.split_from_aces
        return get_action(hand, upcard.bj_rank, can_sp, hand.can_double, self._surr_allowed())

    def _record(self, chosen: str, correct: str):
        hand   = self._active_hand()
        upcard = self.dealer_hand.cards[0]
        cards_str = ' '.join(_dr(c.rank) for c in hand.cards)
        ok    = (chosen == correct)
        self.decisions_total   += 1
        self.decisions_correct += int(ok)

        cn = _ACTION_EN.get(chosen,  chosen)
        rn = _ACTION_EN.get(correct, correct)

        if ok:
            line = f'✓  {cards_str:12s} vs {_dr(upcard.rank)}  →  {cn}\n'
            tag  = 'ok'
            self.feedback_var.set(f'✓  Correct  ({cn})')
            self.fb_lbl.config(fg='#22dd77')
        else:
            line = f'✗  {cards_str:12s} vs {_dr(upcard.rank)}  →  {cn}  ({rn})\n'
            tag  = 'wrong'
            self.feedback_var.set(f'✗  Wrong!   Correct: {rn}')
            self.fb_lbl.config(fg='#ff5555')

        self.log_txt.config(state='normal')
        self.log_txt.insert('end', line, tag)
        self.log_txt.see('end')
        self.log_txt.config(state='disabled')

        acc = self.decisions_correct / self.decisions_total * 100
        acc_col = '#22dd77' if acc>=80 else ('#ffaa33' if acc>=60 else '#ff5555')
        self.acc_lbl.config(
            text=f'{acc:.0f}%  ({self.decisions_correct}/{self.decisions_total})',
            fg=acc_col)

    # ── Game flow ─────────────────────────────────────────────────────

    def _deal(self):
        if self.state != STATE_IDLE: return
        bet = self.bet_amount.get()
        if bet <= 0:
            self.status_var.set('Select a bet ($10 or $50)!'); return
        if bet > self.bankroll.get():
            self.status_var.set('Not enough bankroll!'); return

        if self.shoe.remaining < SHUFFLE_THRESHOLD:
            self.shoe.reshuffle(); self.running_count = 0
            self.status_var.set('SHUFFLE TIME — count reset.')

        self.feedback_var.set('')
        self.dealer_hand = Hand()
        ph               = Hand(bet=bet)

        c=self.shoe.deal(); ph.add_card(c);            self._count(c)
        c=self.shoe.deal(); self.dealer_hand.add_card(c); self._count(c)
        c=self.shoe.deal(); ph.add_card(c);            self._count(c)
        c=self.shoe.deal(); self.dealer_hand.add_card(c)
        self._hole_counted = False

        self.player_hands=[ph]; self.active_idx=0; self.round_results=[]
        self.bankroll.set(round(self.bankroll.get()-bet,2))

        upcard = self.dealer_hand.cards[0]
        if upcard.bj_rank in ('T','A') and self.dealer_hand.is_blackjack:
            self._count(self.dealer_hand.cards[1]); self._hole_counted=True
            self.state=STATE_RESULT
            if ph.is_blackjack:
                self.round_results=[HandResult(ph,'push',0.0)]
                self.bankroll.set(round(self.bankroll.get()+bet,2))
            else:
                self.round_results=[HandResult(ph,'loss',-bet)]
            self._finish(); return

        if ph.is_blackjack:
            net=bet*_rules.BLACKJACK_PAYS
            self.round_results=[HandResult(ph,'blackjack',net)]
            self.bankroll.set(round(self.bankroll.get()+bet+net,2))
            self.state=STATE_RESULT; self._finish(); return

        self.state=STATE_PLAYER; self._refresh()

    def _active_hand(self):
        if 0<=self.active_idx<len(self.player_hands):
            return self.player_hands[self.active_idx]
        return None

    def _action(self, code):
        if self.state != STATE_PLAYER: return
        hand = self._active_hand()
        if hand is None: return
        correct = self._get_correct()
        self._record(code, correct)

        if code=='H':
            c=self.shoe.deal(); hand.add_card(c); self._count(c)
            if hand.is_bust or not hand.can_hit: self._advance()
        elif code=='S':
            hand.stood=True; self._advance()
        elif code=='D':
            self.bankroll.set(round(self.bankroll.get()-hand.bet,2))
            hand.bet*=2; hand.doubled=True
            c=self.shoe.deal(); hand.add_card(c); self._count(c)
            self._advance()
        elif code=='R':
            if not self._surr_allowed(): return
            hand.surrendered=True; self._advance()
        elif code=='P':
            if not hand.is_pair: return
            sc=hand.cards.pop(); is_aces=(hand.cards[0].rank=='A')
            nh=Hand(bet=hand.bet,from_split=True,split_from_aces=is_aces)
            nh.add_card(sc); hand.from_split=True; hand.split_from_aces=is_aces
            c=self.shoe.deal(); hand.add_card(c); self._count(c)
            c=self.shoe.deal(); nh.add_card(c);   self._count(c)
            self.bankroll.set(round(self.bankroll.get()-nh.bet,2))
            self.player_hands.insert(self.active_idx+1,nh)
            if is_aces: hand.stood=True; self._advance(); return
        self._refresh()

    def _advance(self):
        self.active_idx+=1
        if self.active_idx>=len(self.player_hands):
            self._dealer_play()
        else:
            h=self._active_hand()
            if h and h.split_from_aces and len(h.cards)>=2:
                h.stood=True; self._advance()
            else:
                self._refresh()

    def _dealer_play(self):
        self.state=STATE_RESULT
        if not self._hole_counted:
            self._count(self.dealer_hand.cards[1]); self._hole_counted=True
        any_alive = any(not h.is_bust and not h.surrendered for h in self.player_hands)
        if any_alive:
            while self.dealer_hand.total<17:
                c=self.shoe.deal(); self.dealer_hand.add_card(c); self._count(c)

        dt=self.dealer_hand.total; dbst=self.dealer_hand.is_bust; net=0.0
        for h in self.player_hands:
            if   h.surrendered:          r=HandResult(h,'surrender',-h.bet/2)
            elif h.is_bust:              r=HandResult(h,'loss',-h.bet)
            elif dbst or h.total>dt:     r=HandResult(h,'win',h.bet)
            elif h.total==dt:            r=HandResult(h,'push',0.0)
            else:                        r=HandResult(h,'loss',-h.bet)
            self.round_results.append(r); net+=r.net

        tb=sum(h.bet for h in self.player_hands)
        self.bankroll.set(round(self.bankroll.get()+tb+net,2))
        self._finish()

    def _finish(self):
        if not self._hole_counted and self.dealer_hand:
            self._count(self.dealer_hand.cards[1]); self._hole_counted=True

        self.total_wagered+=sum(r.hand.bet for r in self.round_results)
        self.total_net    +=sum(r.net       for r in self.round_results)
        self.hands_played +=1

        msgs={'blackjack':'BLACKJACK!  Pays 3:2','win':'You win!',
              'push':'Push — tie!','loss':'Dealer wins.','surrender':'Surrendered.'}
        outcomes=[r.outcome for r in self.round_results]
        if len(outcomes)==1:
            self.status_var.set(msgs.get(outcomes[0],''))
        else:
            self.status_var.set('  |  '.join(
                f'Hand {i+1}: {msgs.get(o,"")}' for i,o in enumerate(outcomes)))

        self._update_stats_lbl()
        self._refresh()
        self.state=STATE_IDLE; self._update_buttons()

    # ── Rendering ─────────────────────────────────────────────────────

    def _refresh(self):
        self.cv.delete('all')
        self._draw_bg()
        self._draw_dealer_section()
        self._draw_player_section()
        self._update_count_display()
        self._update_buttons()

    def _draw_bg(self):
        W, H = 640, 415
        for x in range(0, W, 60):
            self.cv.create_line(x,0,x,H, fill='#1c7040', width=1)
        for y in range(0, H, 60):
            self.cv.create_line(0,y,W,y, fill='#1c7040', width=1)
        rrect(self.cv, 6, 6, W-12, H-12, 12, fill='', outline=GOLD, width=2)
        self.cv.create_text(320, 20, anchor='n',
                            text='♠  B L A C K J A C K  ♥',
                            font=('Georgia',16,'bold'), fill=GOLD)
        self.cv.create_line(14, 168, 626, 168, fill=GOLD, width=1, dash=(6,4))

    def _draw_dealer_section(self):
        if self.dealer_hand is None: return
        hide = (self.state == STATE_PLAYER)
        ttxt = (f'[{self.dealer_hand.cards[0].value}] + ?' if hide
                else f'[{self.dealer_hand.total}]')
        self.cv.create_text(18, 44, anchor='nw', text='DEALER', font=F_LABEL, fill='#aaffaa')
        self.cv.create_text(82, 44, anchor='nw', text=ttxt,     font=F_SMALL, fill=GOLD)
        draw_hand(self.cv, self.dealer_hand.cards, 18, 60, hide_hole=hide)

    def _draw_player_section(self):
        if not self.player_hands: return
        self.cv.create_text(18, 178, anchor='nw', text='PLAYER', font=F_LABEL, fill='#aaffaa')

        n = len(self.player_hands); panel_w = 600//n
        olbl = {'blackjack':'BLACKJACK','win':'WIN','push':'PUSH',
                'loss':'LOSS','surrender':'SURRENDER'}
        ocol = {'WIN':'#22dd77','BLACKJACK':GOLD,'PUSH':'#ffffff',
                'LOSS':'#ff5555','SURRENDER':'#ffaa44'}

        for i, hand in enumerate(self.player_hands):
            x0     = 18 + i*panel_w
            active = (i==self.active_idx and self.state==STATE_PLAYER)
            dim    = (self.state==STATE_PLAYER and i!=self.active_idx)
            bust   = hand.is_bust
            col    = '#ff5555' if bust else (GOLD if active else '#ccffcc')

            draw_chip(self.cv, x0+14, 203, hand.bet)
            bet_txt = f'${hand.bet:.0f}' + (' ×2' if hand.doubled else '')
            info    = f'{bet_txt}  [{hand.total}]' + ('  BUST' if bust else '')
            self.cv.create_text(x0+36, 203, anchor='w', text=info, font=F_SMALL, fill=col)

            draw_hand(self.cv, hand.cards, x0, 218, highlight=active, dim=dim)

            rtxt = ''
            if self.state==STATE_RESULT:
                for r in self.round_results:
                    if r.hand is hand: rtxt=olbl.get(r.outcome,''); break
            if rtxt:
                rc = ocol.get(rtxt,'#ffffff')
                bx,by = x0+4, 336
                rrect(self.cv, bx, by, len(rtxt)*8+12, 22, 6, fill=FELT_BD, outline=rc, width=2)
                self.cv.create_text(bx+6+len(rtxt)*4, by+11, anchor='center',
                                    text=rtxt, font=('Arial',10,'bold'), fill=rc)

    def _update_buttons(self):
        idle   = self.state==STATE_IDLE
        player = self.state==STATE_PLAYER
        hand   = self._active_hand() if player else None

        def st(on): return 'normal' if on else 'disabled'
        self.deal_btn.config(state=st(idle))

        n      = len(self.player_hands)
        can_h  = bool(hand and hand.can_hit)
        can_s  = bool(hand and not hand.stood and not hand.is_bust)
        can_sp = bool(hand and hand.is_pair and n<4
                      and not hand.split_from_aces and hand.bet<=self.bankroll.get())
        can_d  = bool(hand and hand.can_double and hand.bet<=self.bankroll.get())
        can_r  = self._surr_allowed() if player else False

        for btn, flag in ((self.hit_btn,can_h),(self.stand_btn,can_s),
                          (self.double_btn,can_d),(self.split_btn,can_sp),(self.surr_btn,can_r)):
            btn.config(state=st(flag),
                       bg=('#1b5e20' if flag else '#2a2a2a'),
                       fg=('white' if flag else '#555555'))

    def _update_stats_lbl(self):
        if self.total_wagered>0:
            edge=-(self.total_net/self.total_wagered)*100
            self.stats_lbl.config(text=f'Hands: {self.hands_played}  |  Edge: {edge:+.2f}%')


def main():
    app = BlackjackApp()
    app.mainloop()

if __name__=='__main__':
    main()
