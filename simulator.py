from cards import Shoe
from engine import GameEngine
from stats import StatTracker
from strategy import get_action


def _action_fn(hand, upcard_rank, can_split, can_double, can_surrender):
    return get_action(hand, upcard_rank, can_split, can_double, can_surrender)


def run_simulation(num_hands: int, bet: float = 1.0, bankroll: float = 1000.0, show_progress: bool = True) -> StatTracker:
    shoe = Shoe()
    engine = GameEngine(shoe)
    tracker = StatTracker(bankroll)

    for i in range(1, num_hands + 1):
        if shoe.needs_reshuffle:
            shoe.reshuffle()
        result = engine.play_round(bet, _action_fn)
        tracker.record(result.player_hands, bet)

        if show_progress and i % 10000 == 0:
            s = tracker.summary()
            print(f"  Hand {i:>8,} | Edge: {s['house_edge']:+.3f}% | Bankroll: ${s['bankroll']:,.2f}")

    return tracker
