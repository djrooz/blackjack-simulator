import random
from dataclasses import dataclass, field
from typing import List
import rules

SUITS = ['S', 'H', 'D', 'C']
RANKS = ['A', '2', '3', '4', '5', '6', '7', '8', '9', 'T', 'J', 'Q', 'K']
SUIT_SYMBOLS = {'S': '♠', 'H': '♥', 'D': '♦', 'C': '♣'}

@dataclass(frozen=True)
class Card:
    rank: str
    suit: str

    @property
    def value(self) -> int:
        if self.rank == 'A':
            return 11
        if self.rank in ('T', 'J', 'Q', 'K'):
            return 10
        return int(self.rank)

    @property
    def bj_rank(self) -> str:
        if self.rank in ('J', 'Q', 'K'):
            return 'T'
        return self.rank

    @property
    def display(self) -> str:
        return self.rank + SUIT_SYMBOLS[self.suit]

    def __str__(self):
        return self.display


class Hand:
    def __init__(self, bet: float = 1.0, from_split: bool = False, split_from_aces: bool = False):
        self.cards: List[Card] = []
        self.bet = bet
        self.doubled = False
        self.surrendered = False
        self.stood = False
        self.from_split = from_split
        self.split_from_aces = split_from_aces

    def add_card(self, card: Card):
        self.cards.append(card)

    @property
    def total(self) -> int:
        total = sum(c.value for c in self.cards)
        aces = sum(1 for c in self.cards if c.rank == 'A')
        # Reduce aces from 11 to 1 as needed to avoid bust
        while total > 21 and aces > 0:
            total -= 10
            aces -= 1
        return total

    @property
    def is_soft(self) -> bool:
        total = sum(c.value for c in self.cards)
        aces = sum(1 for c in self.cards if c.rank == 'A')
        while total > 21 and aces > 0:
            total -= 10
            aces -= 1
        # Soft if at least one ace is still counted as 11
        return total <= 21 and aces > 0

    @property
    def is_pair(self) -> bool:
        return len(self.cards) == 2 and self.cards[0].bj_rank == self.cards[1].bj_rank

    @property
    def is_blackjack(self) -> bool:
        return len(self.cards) == 2 and not self.from_split and self.total == 21

    @property
    def is_bust(self) -> bool:
        return self.total > 21

    @property
    def can_hit(self) -> bool:
        if self.stood or self.doubled or self.surrendered or self.is_bust:
            return False
        if self.split_from_aces and rules.ONE_CARD_ON_SPLIT_ACES and len(self.cards) >= 2:
            return False
        return True

    @property
    def can_double(self) -> bool:
        if self.from_split and self.split_from_aces:
            return False
        return len(self.cards) == 2 and not self.stood and not self.doubled and not self.surrendered

    @property
    def can_surrender(self) -> bool:
        return (rules.LATE_SURRENDER and len(self.cards) == 2
                and not self.from_split and not self.doubled and not self.surrendered)

    def strategy_key(self):
        if self.is_pair:
            return ('pair', self.cards[0].bj_rank)
        if self.is_soft:
            return ('soft', self.total)
        return ('hard', self.total)

    def __str__(self):
        return ' '.join(str(c) for c in self.cards) + f'  [{self.total}]'


class Shoe:
    def __init__(self):
        self._cards: List[Card] = []
        self.needs_reshuffle = False
        self._build_and_shuffle()

    def _build_and_shuffle(self):
        self._cards = [Card(r, s) for _ in range(rules.NUM_DECKS) for s in SUITS for r in RANKS]
        random.shuffle(self._cards)
        self.needs_reshuffle = False

    def deal(self) -> Card:
        if not self._cards:
            self._build_and_shuffle()
        card = self._cards.pop()
        if len(self._cards) < rules.NUM_DECKS * 52 * (1 - rules.PENETRATION):
            self.needs_reshuffle = True
        return card

    @property
    def remaining(self) -> int:
        return len(self._cards)

    def reshuffle(self):
        self._build_and_shuffle()
