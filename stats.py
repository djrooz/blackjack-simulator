import sys


def _supports_unicode():
    enc = getattr(sys.stdout, 'encoding', '') or ''
    return enc.lower().replace('-', '') in ('utf8', 'utf-8')


class StatTracker:
    def __init__(self, starting_bankroll: float = 1000.0):
        self.starting_bankroll = starting_bankroll
        self.bankroll = starting_bankroll
        self.total_hands = 0
        self.wins = 0
        self.losses = 0
        self.pushes = 0
        self.blackjacks = 0
        self.surrenders = 0
        self.total_wagered = 0.0
        self.total_net = 0.0
        self.max_win_streak = 0
        self.max_loss_streak = 0
        self._win_streak = 0
        self._loss_streak = 0
        self.bankroll_history = [starting_bankroll]

    def record(self, results, bet: float):
        for r in results:
            self.total_hands += 1
            self.total_wagered += r.hand.bet
            self.total_net += r.net
            self.bankroll += r.net

            if r.outcome == 'blackjack':
                self.blackjacks += 1
                self.wins += 1
                self._win_streak += 1
                self._loss_streak = 0
            elif r.outcome == 'win':
                self.wins += 1
                self._win_streak += 1
                self._loss_streak = 0
            elif r.outcome == 'loss':
                self.losses += 1
                self._loss_streak += 1
                self._win_streak = 0
            elif r.outcome == 'push':
                self.pushes += 1
            elif r.outcome == 'surrender':
                self.surrenders += 1
                self._loss_streak += 1
                self._win_streak = 0

            self.max_win_streak = max(self.max_win_streak, self._win_streak)
            self.max_loss_streak = max(self.max_loss_streak, self._loss_streak)

        self.bankroll_history.append(self.bankroll)

    def summary(self) -> dict:
        edge = -(self.total_net / self.total_wagered) * 100 if self.total_wagered else 0
        win_rate = self.wins / self.total_hands * 100 if self.total_hands else 0
        push_rate = self.pushes / self.total_hands * 100 if self.total_hands else 0
        return {
            'hands': self.total_hands,
            'wins': self.wins,
            'losses': self.losses,
            'pushes': self.pushes,
            'blackjacks': self.blackjacks,
            'surrenders': self.surrenders,
            'win_rate': win_rate,
            'push_rate': push_rate,
            'house_edge': edge,
            'total_wagered': self.total_wagered,
            'total_net': self.total_net,
            'bankroll': self.bankroll,
            'bankroll_delta': self.bankroll - self.starting_bankroll,
            'max_win_streak': self.max_win_streak,
            'max_loss_streak': self.max_loss_streak,
        }

    def print_report(self):
        s = self.summary()
        print(f"\n{'='*45}")
        print(f"  SIMULATION RESULTS ({s['hands']:,} hands)")
        print(f"{'='*45}")
        print(f"  Win rate:       {s['win_rate']:.2f}%")
        print(f"  Push rate:      {s['push_rate']:.2f}%")
        print(f"  House edge:     {s['house_edge']:.3f}%")
        print(f"  Blackjacks:     {s['blackjacks']:,}")
        print(f"  Surrenders:     {s['surrenders']:,}")
        print(f"  Total wagered:  ${s['total_wagered']:,.2f}")
        print(f"  Net result:     ${s['total_net']:+,.2f}")
        print(f"  Bankroll:       ${s['bankroll']:,.2f}")
        print(f"  Max win streak: {s['max_win_streak']}")
        print(f"  Max loss streak:{s['max_loss_streak']}")
        print(f"{'='*45}\n")

    def plot_bankroll(self):
        try:
            import matplotlib.pyplot as plt
            plt.figure(figsize=(12, 5))
            plt.plot(self.bankroll_history)
            plt.title('Bankroll Over Time')
            plt.xlabel('Round')
            plt.ylabel('Bankroll ($)')
            plt.grid(True, alpha=0.3)
            plt.tight_layout()
            plt.show()
        except ImportError:
            self._ascii_sparkline()

    def _ascii_sparkline(self):
        h = self.bankroll_history
        if len(h) < 2:
            return
        mn, mx = min(h), max(h)
        rng = mx - mn or 1
        if _supports_unicode():
            chars = ' ▁▂▃▄▅▆▇█'
        else:
            chars = ' ._-=+*#@'
        width = min(80, len(h))
        step = max(1, len(h) // width)
        sampled = h[::step][:width]
        line = ''.join(chars[min(int((v - mn) / rng * (len(chars) - 1)), len(chars) - 1)] for v in sampled)
        print(f"\nBankroll trend:\n{line}\n${mn:.0f} ... ${mx:.0f}")
